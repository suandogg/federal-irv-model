"""Historical probabilistic calibration with pre-election geography and poll fits."""
from collections import Counter
from pathlib import Path
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
import sys

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parent/"phase4"))
from history import OUT as PHASE4, ROOT, PARTIES, candidates, returns
from fit_geography import classes, geo_fit
from fit_national import fit as fit_poll
sys.path.insert(0,str(OUT.parent/"f9"))
from fit_routes import prepare, profiles_for, fit
from validate_routes import empirical, forecast
from SRC.forecast_engine import perturb_local_primaries, sample_preferences, sample_structure, simplex
from SRC.loaders import load_params
from SRC.forecast_params import defaults
from SRC.uncertainty import geography_shock, independent_wave, national_tail
from fit_ind_wave import CLASS_WEIGHT, donor_errors, wave_width


def forecast_targets(row):
    return np.asarray([row[p] for p in PARTIES],dtype=float)


def draw_national(centre, noise, national, old):
    if old:
        return simplex(centre+noise*np.array([2,2,1,3,1,1]))
    sd = np.array([national["widths"][p]["day_pp"] for p in PARTIES])
    z = np.linalg.cholesky(national["correlation"])@noise
    logarithms = np.log(np.maximum(centre,.01)) + z*sd/np.maximum(centre,3)
    level = np.exp(logarithms-logarithms.max())
    return 100*level/level.sum()


def historical_inputs(year, catalogs):
    previous = 2019 if year==2022 else 2022
    old = candidates(previous)
    observed = candidates(year)
    fields = observed.set_index("CandidateID")
    old_by_candidate = old.set_index(["StateAb","seat","party","candidate"]).TotalVotes
    votes = returns(previous)
    nationwide = votes.sum()/votes.to_numpy().sum()
    classes_by_seat = classes()
    detail, bases, splits = [], [], []
    for catalog in catalogs:
        ids = list(catalog["initial"])
        officials = fields.loc[ids]
        state,seat = officials.iloc[0][["StateAb","seat"]]
        pool = (votes.loc[(state,seat)] if (state,seat) in votes.index else votes.loc[state].sum())
        base = pool/pool.sum()
        last_winner = old[old.seat.eq(seat) & old.Elected.eq("Y")]
        winner = set(last_winner.candidate)
        returning = []
        weight = {}
        statuses = []
        for candidate in ids:
            record=officials.loc[candidate]
            party=catalog["origins"][candidate]
            old_key = state,seat,party,record.candidate
            old_votes = old_by_candidate.get(old_key,0)
            if old_votes > 0:
                returning.append(party)
            # New candidates take an equal fallback within their category.
            weight[candidate] = float(old_votes if old_votes > 0 else max(1,pool.get(party,0)*.15))
        for party in PARTIES:
            party_ids=[i for i in ids if catalog["origins"][i]==party]
            names=officials.loc[party_ids].candidate
            statuses.append("incumbent" if set(names)&winner else "returning" if party in returning else "change")
            if not party_ids:
                base[party]=0
                continue
            if not base[party]:
                base[party]=.01
            denominator=sum(weight[i] for i in party_ids)
            for i in party_ids:
                weight[i]/=denominator
        detail.append(dict(state=state,classification=classes_by_seat.get(seat,"Unknown"),
                           _uncertainty_status=tuple(statuses)))
        bases.append(base.to_numpy())
        splits.append(weight)
    return pd.DataFrame(detail), np.array(bases), splits, nationwide.to_numpy()


def run_year(year,draws,stage,scale=1.0,correlated=1.0):
    poll_history=pd.read_csv(PHASE4/"national_poll_errors.csv")
    national=fit_poll(poll_history[poll_history.year.lt(year)])
    geo=pd.read_csv(PHASE4/"geography_residuals.csv").fillna("")
    geo=geo_fit(geo[geo.year.lt(year)])[0]
    targets=poll_history[poll_history.year.eq(year)&poll_history.months.eq(0)].set_index("party").poll
    raw=prepare()
    catalogs=[c for k,c in raw.items() if k[0]==year]
    training={k:profiles_for(c) for k,c in raw.items() if k[0]!=year}
    models=fit(training)
    seats,bases,splits,previous=historical_inputs(year,catalogs)
    contest=bases>0
    donors=donor_errors()
    ind_width=wave_width(donors[donors.year.lt(year)])
    ind_ranks=pd.Series(bases[:,PARTIES.index("IND")]).rank(pct=True).to_numpy()
    results=[]
    data=[]
    bands=[]
    national_result=[]
    n_seats=len(catalogs)
    actual=[empirical(c) for c in catalogs]
    parties=np.array([[sum(v for i,v in c["initial"].items() if c["origins"][i]==party)
                     for party in PARTIES] for c in catalogs])
    parties=100*parties/parties.sum(axis=1,keepdims=True)
    committed = load_params()
    for catalog,seat_row in zip(catalogs,seats.itertuples()):
        catalog["seat_class"] = seat_row.classification
    for old in (False,):
        rng=np.random.default_rng(20261014)
        auxiliary=np.random.default_rng(20261015)
        settings={**defaults(),"EMPIRICAL_SEAT_SPREAD_FACTOR":scale,"EMPIRICAL_CORRELATED_SPREAD_FACTOR":correlated}
        pref_rng=np.random.default_rng(np.random.SeedSequence([20261014,8]))
        wave_rng=np.random.default_rng(np.random.SeedSequence([20261014,10]))
        tail_rng=np.random.default_rng(np.random.SeedSequence([20261014,9]))
        structural_rng=np.random.default_rng(np.random.SeedSequence([20261014,7]))
        coalition_rng=np.random.default_rng(np.random.SeedSequence([20261014,4]))
        classes_in_draw=sorted(set(seats.classification))
        affiliates=candidates(year).set_index("CandidateID").PartyAb.to_dict()
        for catalog in catalogs:
            catalog["affiliations"]=affiliates
        votes=np.zeros((draws,n_seats,len(PARTIES)))
        margins=np.zeros((draws,n_seats))
        winners=np.zeros((draws,n_seats),dtype=int)
        counts=[]
        for d in range(draws):
            preferences=None
            if stage>=1:
                preferences = {"coalition_on_flows":committed["coalition_on_flows"],
                               "greens_on_final":committed["greens_on_final"],
                               "_greens_centre":committed["greens_on_final"],
                               "_coalition_on_z":coalition_rng.normal(),
                               "_forecast_shocks":sample_preferences(settings,pref_rng,classes_in_draw)}
                sample_structure(preferences,settings,structural_rng,{"default_junior_share":.26574145128})
            n=draw_national(forecast_targets(targets),national_tail(rng.normal(size=len(PARTIES)),
                             settings["NATIONAL_TAIL_DF"] if stage>=2 else 0,tail_rng),national,old)
            central=np.where(contest,bases*np.divide(n/100,np.maximum(previous,.008)),0)
            central/=central.sum(axis=1,keepdims=True)
            if old:
                adjusted=seats.assign(**dict(zip(PARTIES,central.T)))
                perturbed=perturb_local_primaries(adjusted,settings,rng)[PARTIES].to_numpy()
            else:
                regional={s:rng.normal(size=len(PARTIES)) for s in sorted(seats.state.unique())}
                shock=geography_shock(seats,settings,regional,rng.normal(size=central.shape),auxiliary,geo)
                if stage>=3:
                    shock+=independent_wave(central,seats.classification,ind_ranks,
                                            wave_rng.normal()*ind_width,CLASS_WEIGHT)
                perturbed=np.where(contest,np.maximum(central+shock,1e-12),0)
                cols=central.sum(axis=0)
                for _ in range(500):
                    perturbed*=np.divide(cols,perturbed.sum(axis=0),out=np.zeros_like(cols),where=cols>0)
                    perturbed/=perturbed.sum(axis=1,keepdims=True)
                    if np.max(abs(perturbed.sum(axis=0)-cols))<1e-8:
                        break
            votes[d]=perturbed*100
            seat_counts=Counter()
            for i,catalog in enumerate(catalogs):
                initial={candidate:max(1e-12,perturbed[i,PARTIES.index(catalog["origins"][candidate])]*fraction)
                         for candidate,fraction in splits[i].items()}
                if preferences and "_default_junior_share" in preferences:
                    pair = [candidate for candidate in initial if catalog["origins"][candidate]=="LNP"]
                    if len(pair)==2 and abs(splits[i][pair[0]]-splits[i][pair[1]])<1e-8:
                        # A historical field with no distinguishable prior split uses the default.
                        senior,junior=sorted(pair)
                        pair_total=initial[senior]+initial[junior]
                        if initial[junior]>1e-12:
                            initial[junior]=pair_total*preferences["_default_junior_share"]
                            initial[senior]=pair_total-initial[junior]
                winner,runner,margin=forecast({**catalog,"initial":initial},models,True,
                                               preference_params=preferences)
                margins[d,i]=margin if winner==actual[i][0] else -margin
                winners[d,i]=winner
                seat_counts[catalog["origins"][winner]]+=1
            counts.append([seat_counts[p] for p in PARTIES])
        tag="old" if old else "fitted"
        for coverage in (.8,.95):
            q=[(1-coverage)/2,(1+coverage)/2]
            lo,hi=np.quantile(votes,q,axis=0)
            mlo,mhi=np.quantile(margins,q,axis=0)
            actual_margin=np.array([x[2] for x in actual])
            for p, mask in zip(PARTIES,contest.T):
                i=PARTIES.index(p)
                inside=(lo[:,i]<=parties[:,i]) & (parties[:,i]<=hi[:,i])
                results.append([year,tag,coverage,p,int(mask.sum()),float(inside[mask].mean())])
            for label,mask in (("margin",np.ones(n_seats,dtype=bool)),("margin_close",actual_margin<2)):
                inside=(mlo<=actual_margin)&(actual_margin<=mhi)
                results.append([year,tag,coverage,label,int(mask.sum()),float(inside[mask].mean())])
            totals=Counter(c["origins"][a[0]] for c,a in zip(catalogs,actual))
            low,high=np.quantile(counts,q,axis=0)
            national_result.extend([year,tag,coverage,p,l,h,totals[p]] for p,l,h in zip(PARTIES,low,high))
        for i,(catalog,observed) in enumerate(zip(catalogs,actual)):
            probs=Counter(winners[:,i])
            brier=0
            for candidate in catalog["initial"]:
                prob=probs[candidate]/draws
                outcome=candidate==observed[0]
                brier+=(prob-outcome)**2
                bands.append([year,tag,min(int(prob*10),9),prob,int(outcome)])
            data.append([year,tag,catalog["seat"],observed[2],brier])
    return results,data,bands,national_result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",type=int)
    parser.add_argument("--scale",type=float,default=1)
    parser.add_argument("--held-out-factors",action="store_true")
    parser.add_argument("--draws",type=int,default=200)
    args=parser.parse_args()
    run_dir=OUT/f"stage{args.stage}"
    run_dir.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=2) as pool:
        factors = (json.loads((OUT/"widening_choice.json").read_text())["held_out_factor"]
                   if args.held_out_factors else {})
        jobs=[pool.submit(run_year,y,args.draws,args.stage,factors.get(str(y),args.scale))
              for y in (2022,2025)]
        results,data,bands,nation=[sum(part,[]) for part in zip(*(j.result() for j in jobs))]
    pd.DataFrame(results,columns=["year","model","interval","endpoint","n","coverage"]).to_csv(run_dir/"historical_coverage.csv",index=False)
    scores=pd.DataFrame(data,columns=["year","model","seat","actual_margin","brier"])
    scores.to_csv(run_dir/"historical_winner_brier.csv",index=False)
    prob=pd.DataFrame(bands,columns=["year","model","decile","probability","won"])
    prob.groupby(["year","model","decile"]).agg(n=("won","size"),mean_probability=("probability","mean"),
                                                frequency=("won","mean")).reset_index().to_csv(run_dir/"historical_calibration_bands.csv",index=False)
    pd.DataFrame(nation,columns=["year","model","interval","party","low","high","actual"]).to_csv(
        run_dir/"historical_seat_totals.csv",index=False)


if __name__=="__main__":
    main()
