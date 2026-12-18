"""OTM-033 pre-run diagnostic and optional recalibration at frozen release inputs."""
import argparse, json, sys
from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.federal_runs import RELEASE_DATE, targets_at
from SRC.loaders import *
from SRC.constants import PARTIES
from SRC.forecast_params import load_forecast_params
from SRC.irv import apply_statewide_primary_adjustment, calibration_weights
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.origin_decomposition import central_with_decomposition, ALL_PAIRS
from SRC.seat_pair_shifts import calibrate, SHIFT_PATH
from SRC.mrp import load_release
def run(snapshot,out,refit=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    targets,*_=targets_at(RELEASE_DATE,snapshot)
    seats=load_seat_metadata();weights=calibration_weights(seats)
    m,p,e=load_preference_matrices(),load_params(),load_candidate_irv_evidence()
    pvi=load_partisan_vote_index(p);base=load_baseline_results_by_seat();state=load_baseline_primary_by_state()
    settings=load_forecast_params()[0]
    assert settings['MRP_WEIGHT']==.25 and settings['MRP_PARTIES']=='ALP,LNP,GRN'
    rb='MRP_REDBRIDGE_2026-12-16.csv';demo='MRP_DEMOSAU_2026-12-18.csv'
    raw=[]
    for file in (rb,demo):
        h,_=load_release(RAW_DIR/file,seats);h['RES']=h.IND+h.OTH;raw.append(h)
    cols=['ALP','LNP','GRN','ON','RES']
    compare=pd.DataFrame({'division':seats.division})
    for party in cols:
        a,b=[x[party].to_numpy() for x in raw]
        compare[f'RB_{party}']=a;compare[f'DemosAU_{party}']=b;compare[f'delta_{party}']=b-a
    compare.to_csv(out/'vendor_seat_comparison.csv',index=False)
    pd.DataFrame([dict(party=k,rb_weighted=weights@raw[0][k],demosau_weighted=weights@raw[1][k],mean_abs_gap=np.mean(abs(compare[f'delta_{k}'])),max_abs_gap=max(abs(compare[f'delta_{k}']))) for k in cols]).to_csv(out/'vendor_party_comparison.csv',index=False)
    results=[];by_seat=compare[['division']].copy();x_by={}
    for label,file in [('redbridge',rb),('demosau',demo),('blend','MRP_SEAT_PRIMARIES.csv')]:
        q=dict(p,mrp_settings=dict(settings,MRP_SOURCE_FILE=file))
        x=apply_statewide_primary_adjustment(seats,targets,pvi,q,base,state);x_by[label]=x
        r,t,s=central_with_decomposition(x,m,q,e,pairs=ALL_PAIRS)
        results.append(dict(arm=label,**r.winner.value_counts().reindex(PARTIES,fill_value=0).to_dict(),alp_lnp=s['ALP','LNP']['ALP'],alp_on=s['ALP','ON']['ALP']))
        by_seat[label+'_winner']=r.winner
        for k in PARTIES:by_seat[label+'_'+k]=100*x[k]
    pd.DataFrame(results).to_csv(out/'central_diagnostic.csv',index=False);by_seat.to_csv(out/'central_seats.csv',index=False)
    assert np.allclose(x_by['blend'][PARTIES].to_numpy(),(x_by['redbridge'][PARTIES].to_numpy()+x_by['demosau'][PARTIES].to_numpy())/2,atol=1e-8)
    print(pd.DataFrame(results).to_string(index=False),flush=True)
    if refit:
        old=pd.read_csv(SHIFT_PATH)
        anchor={k:[(r.origin,r.a,r.b,r.anchor,r.anchor_source) for r in g.itertuples()] for k,g in old.groupby('division_key')}
        q=dict(p,origin_pair_shifts={},mrp_settings=settings)
        x=x_by['blend']
        fitted,rows=calibrate(x,m,q,e,anchor,{('GRN','ALP','ON'):.895,('ON','LNP','ALP'):.7735})
        rows=pd.DataFrame(rows);rows['residual_pp']=100*(rows.after-rows.target)
        assert len(rows)==len(old) and rows.residual_pp.abs().max()<=.25
        rows.to_csv(out/'recalibrated_shifts.csv',index=False,float_format='%.10f')
        r,t,s=central_with_decomposition(x,m,fitted,e,pairs=ALL_PAIRS)
        summary=dict(**r.winner.value_counts().reindex(PARTIES,fill_value=0).to_dict(),alp_lnp=s['ALP','LNP']['ALP'],alp_on=s['ALP','ON']['ALP'],grn_alp_lnp=s['ALP','LNP']['flows']['GRN'],grn_alp_on=s['ALP','ON']['flows']['GRN'],on_lnp_alp=100-s['ALP','LNP']['flows']['ON'],max_residual_pp=rows.residual_pp.abs().max())
        (out/'central-release.json').write_text(json.dumps(summary,default=float,indent=2))
        r.to_csv(out/'central-release-seats.csv',index=False)
        print(summary,flush=True)
        # Write the release-approved fixed shifts only after successful checks.
        rows.to_csv(SHIFT_PATH,index=False,float_format='%.10f')
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('snapshot');parser.add_argument('out');parser.add_argument('--refit',action='store_true')
    a=parser.parse_args();run(a.snapshot,a.out,a.refit)
