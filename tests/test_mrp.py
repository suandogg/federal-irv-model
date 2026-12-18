import numpy as np
import pandas as pd
import pytest
from SRC import loaders
from SRC.constants import PARTIES
from SRC.irv import calibration_weights, apply_statewide_primary_adjustment
from SRC.forecast_params import validate, load_forecast_params, parameter_table
from SRC.forecast_engine import run_forecast
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.mrp import load_release, endpoint
from tools.mrp_release import remap

PATH = loaders.RAW_DIR/"MRP_REDBRIDGE_2026-12-16.csv"


@pytest.fixture(scope="module")
def seats():
    return loaders.load_seat_metadata()


def test_settings_and_backwards_compatibility(tmp_path):
    path = tmp_path/"params.csv"
    data = parameter_table()
    data[~data.Parameter.str.startswith("MRP_")].to_csv(path, index=False)
    assert load_forecast_params(path)[0]["MRP_WEIGHT"] == 0
    for k,v in [("MRP_WEIGHT", -1), ("MRP_WEIGHT", 25), ("MRP_WEIGHT", "nan"),
                ("MRP_SOURCE_FILE","../x.csv"), ("MRP_PARTIES","ON,LNP"),
                ("MRP_PARTIES","GRN,GRN"), ("MRP_PARTIES","IND,GRN")]:
        with pytest.raises(ValueError):
            validate({k:v})


@pytest.mark.parametrize("error", ["missing","extra","duplicate","shares","negative","unknown",
                                   "blank","date","sample","boundary","mixed","missing_on"])
def test_release_rejects_errors(tmp_path, seats, error):
    frame = pd.read_csv(PATH).astype(object)
    if error == "missing":
        frame = frame.iloc[:-1]
    elif error == "duplicate":
        frame.loc[1,"division"] = frame.loc[0,"division"]
    else:
        col, value = {"extra":("division","Old seat"),"shares":("ALP",90),
                      "unknown":("categories","unmapped"),"blank":("vendor",""),
                      "date":("fieldwork_end","2027-01-01"),"sample":("sample_size",0),
                      "boundary":("boundaries","2022"),"mixed":("vendor","another"),
                      "missing_on":("ON",""),"negative":("IND",-1)}[error]
        if col in ("categories","fieldwork_end","sample_size","boundaries"):
            frame[col] = value
        else:
            frame.loc[0,col] = value
    file = tmp_path/"in.csv"
    frame.to_csv(file,index=False)
    with pytest.raises(ValueError):
        load_release(file,seats)


def test_newer_replaces_older_and_pooled_mapping(tmp_path, seats):
    old = pd.read_csv(PATH)
    new = old.copy()
    new["release_date"] = "2026-12-17"
    new["categories"] = "no_on_pooled"
    new["OTH"] += new.IND + new.ON
    new[["IND","ON"]] = ""
    file = tmp_path/"in.csv"
    pd.concat([new,old]).to_csv(file,index=False)
    h,info = load_release(file,seats)
    assert info["release_date"] == "2026-12-17" and h.ON.isna().all()
    pool = new.set_index("division").loc[seats.division,"OTH"].values
    prior = loaders.load_baseline_results_by_seat().set_index("division_key").loc[seats.division_key]
    frac = (prior.IND_primary/(prior.IND_primary+prior.OTH_primary)).fillna(0)
    np.testing.assert_allclose(h.IND, frac.values*pool)
    np.testing.assert_allclose(h.IND+h.OTH, pool)


def test_crosswalk(tmp_path):
    old = pd.DataFrame({"ALP":[20,40]}, index=["A","B"])
    path = tmp_path/"bridge.csv"
    path.write_text("old,new,weight\nA,C,.6\nB,C,.4\nB,D,1\n")
    assert remap(old,path,["C","D"]).ALP.to_dict() == {"C":28,"D":40}
    path.write_text("old,new,weight\nA,C,.7\nB,C,.4\nB,D,1\n")
    with pytest.raises(ValueError):
        remap(old,path,["C","D"])


def test_pattern_ignores_party_levels_and_structural_zeros():
    w = np.array([.3,.5,.2])
    p = np.array([[.2,.4,0.],[.4,.3,.1],[.3,.3,.2]])
    a = np.array([[22.,40.,8.],[42.,30.,12.],[24.,27.,20.]])
    x = endpoint(p,a,w)
    np.testing.assert_allclose(x,endpoint(p,a*[3,.25,2],w))
    np.testing.assert_allclose(w@x,w@p)
    np.testing.assert_allclose(x.sum(1),p.sum(1))
    assert x[0,2] == 0


def test_full_draw_and_central_targets(seats):
    params = loaders.load_params()
    settings = validate({"MRP_WEIGHT":.25,"SIMULATIONS":2})
    target = dict(zip(PARTIES,[25.77,23.05,13.65,25.95,5.5,6.08]))
    pvi = loaders.load_partisan_vote_index(params)
    results = loaders.load_baseline_results_by_seat()
    state = loaders.load_baseline_primary_by_state()
    w = calibration_weights(seats)
    central = apply_statewide_primary_adjustment(seats,target,pvi,dict(params,mrp_settings=settings),results,state)
    np.testing.assert_allclose(w@central[PARTIES].values*100,list(target.values()),atol=1e-6)
    inputs = (seats,loaders.load_preference_matrices(),params,pvi,results,state,load_candidate_irv_evidence(),target)
    def collect(k):
        data = []
        out = run_forecast(*inputs,dict(settings,MRP_WEIGHT=k),restore_turnout=True,
                           observe_count=lambda r:data.append(r[[p+"_primary" for p in PARTIES]].values))
        array = np.stack(data)
        np.testing.assert_allclose(100*(w@array),out["primaries"],atol=1e-6)
        np.testing.assert_allclose(array.sum(axis=2),1)
        return array
    zero = collect(0)
    blend = collect(.25)
    np.testing.assert_array_equal(zero[:,:,3:],blend[:,:,3:])
    assert not np.allclose(zero[:,:,:3],blend[:,:,:3])


def test_otm033_midpoint_and_asof():
    from tools.federal_runs import BACKCAST_DATES, mrp_for, MRP_SCHEDULE, RELEASE_DATE
    from SRC.mrp import contemporaneous
    from datetime import date
    # OTM-027 historical as-of selection remains unchanged through Dec 1.
    for d in BACKCAST_DATES:
        eligible=[r for r in MRP_SCHEDULE if r[0]<=d]
        assert mrp_for(d)==((.25,eligible[-1][1]) if eligible else (0.,None))
    assert mrp_for(date(2026,12,17))==(.25,'MRP_REDBRIDGE_2026-12-16.csv')
    assert mrp_for(RELEASE_DATE)==(.25,'MRP_SEAT_PRIMARIES.csv')
    rows=[('2026-01-01','2026-01-01'),('2026-01-02','2026-01-02'),('2026-02-01','2026-02-01')]
    assert contemporaneous(rows,lambda x:x)==rows[1:]


def test_otm033_fits_each_individually(seats):
    from SRC.mrp import prepare, apply_pattern
    settings=validate({'MRP_WEIGHT':.25})
    both,info=prepare(settings,seats)
    rb,_=prepare(dict(settings,MRP_SOURCE_FILE='MRP_REDBRIDGE_2026-12-16.csv'),seats)
    dm,_=prepare(dict(settings,MRP_SOURCE_FILE='MRP_DEMOSAU_2026-12-18.csv'),seats)
    assert len(info['components'])==2
    w=calibration_weights(seats)
    rng=np.random.default_rng(123)
    centre=pd.DataFrame(rng.dirichlet([5,5,3,5,1,2],size=len(seats)),columns=PARTIES)
    a,b,c=[apply_pattern(centre,x,w) for x in (rb,dm,both)]
    np.testing.assert_allclose(c,(a+b)/2,atol=1e-10)
    np.testing.assert_allclose(w@c,w@centre,atol=1e-9)
    np.testing.assert_array_equal(c[PARTIES[3:]],centre[PARTIES[3:]])
