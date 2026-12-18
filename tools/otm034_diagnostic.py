"""OTM-034: frozen-release joint calibration and paired simulation diagnostic."""
import argparse, json, sys
from pathlib import Path
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.federal_runs import RELEASE_DATE, inputs_at, SEED_BASE
from SRC.loaders import (load_seat_metadata,load_params,load_preference_matrices, load_partisan_vote_index,
                         load_baseline_results_by_seat, load_baseline_primary_by_state,division_key)
from SRC.forecast_params import load_forecast_params
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.irv import apply_statewide_primary_adjustment, calibration_weights
from SRC.origin_decomposition import central_with_decomposition, ALL_PAIRS
from SRC.seat_pair_shifts import calibrate, SHIFT_PATH, load_shifts
from SRC.constants import PARTIES
TRIPLES={('LNP','ALP','ON'):('L','A','N',.352),('ALP','LNP','ON'):('A','L','N',.834),('GRN','LNP','ON'):('G','L','N',.812)}
NATIONAL={('GRN','ALP','ON'):.895,('ON','LNP','ALP'):.7735,**{k:v[3] for k,v in TRIPLES.items()}}

def senate_anchors(seats, matrices, source):
    meta=seats[['division_key','classification']].copy()
    meta['state']=meta.division_key.map(lambda k:matrices[k]['state'])
    raw=pd.read_csv(source)
    raw['division_key']=raw.division.map(division_key).replace({"O'DONOGHUE":"GREY"})
    raw=raw.merge(meta,on=['division_key','state'],how='inner',validate='many_to_one')
    result=[]; gradient=[]
    for (o,a,b),(so,sa,sb,_) in TRIPLES.items():
        r=raw[(raw.origin==so)&(raw.a==sa)&(raw.b==sb)]
        for year, y in r.groupby('year'):
            for cl,g in y.groupby('classification'):
                gradient.append(dict(year=year,origin=o,a=a,b=b,classification=cl,n=g.n.sum(),share=g.a_n.sum()/g.n.sum()))
        for t in meta.itertuples():
            d=r[r.division_key==t.division_key]; n=d.n.sum(); v=d.a_n.sum()
            for label,g in [('state/class',r[(r.state==t.state)&(r.classification==t.classification)]),('class',r[r.classification==t.classification]),('state',r[r.state==t.state]),('national',r)]:
                # Exclude the target division from its shrinkage prior.
                g=g[g.division_key!=t.division_key]
                if g.n.sum()>=300 or label=='national':break
            prior=g.a_n.sum()/g.n.sum()
            rate=(v+max(0,300-n)*prior)/max(n,300)
            result.append(dict(division_key=t.division_key,origin=o,a=a,b=b,anchor=rate,
                               anchor_source=f'Senate 2025+2022 pooled n={n}; min 300 {label}',n=n,n2022=d.loc[d.year==2022,'n'].sum(),n2025=d.loc[d.year==2025,'n'].sum(),prior=prior,classification=t.classification,state=t.state))
    return pd.DataFrame(result),pd.DataFrame(gradient)

def diagnostic(snapshot, source, out, simulate=False, install=False, baseline_shifts=SHIFT_PATH):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    meta=inputs_at(RELEASE_DATE,snapshot); targets=meta['targets']
    seats=load_seat_metadata();m=load_preference_matrices();p=load_params();e=load_candidate_irv_evidence()
    settings=load_forecast_params()[0];settings.update(MRP_WEIGHT=meta['mrp_weight'],MRP_SOURCE_FILE=meta['mrp_source_file'],POLL_HORIZON_MONTHS=meta['horizon_months'],SIMULATIONS=500,SEED=SEED_BASE)
    pvi=load_partisan_vote_index(p);base=load_baseline_results_by_seat();state=load_baseline_primary_by_state()
    p=dict(p,mrp_settings=settings,origin_pair_shifts=load_shifts(Path(baseline_shifts)))
    x=apply_statewide_primary_adjustment(seats,targets,pvi,p,base,state)
    old=pd.read_csv(baseline_shifts); assert len(old)==447, 'Use pre-OTM034 shifts for paired baseline'
    anchors,gradient=senate_anchors(seats,m,source)
    anchors.to_csv(out/'senate_anchors.csv',index=False);gradient.to_csv(out/'senate_gradient.csv',index=False)
    all_anchors=pd.concat([old,anchors],ignore_index=True)
    by={k:[(r.origin,r.a,r.b,r.anchor,r.anchor_source) for r in g.itertuples()] for k,g in all_anchors.groupby('division_key')}
    before,_,bs=central_with_decomposition(x,m,p,e,pairs=ALL_PAIRS,local=True)
    fitted,rows=calibrate(x,m,dict(p,origin_pair_shifts={}),e,by,NATIONAL,iterations=64)
    rows=pd.DataFrame(rows);rows['residual_pp']=100*(rows.after-rows.target)
    # Record true pre-change end-to-end rates separately from unshifted fitter start.
    from SRC.seat_pair_shifts import canonical
    def val(r, summary):
        pair=canonical(r.a,r.b); v=summary['_local'][(r.division_key,pair)].get(r.origin)
        return (v[0] if pair[0]==r.a else 1-v[0]) if v else np.nan
    rows['old_rate']=[val(r,bs) for r in rows.itertuples()]
    after,_,ns=central_with_decomposition(x,m,fitted,e,pairs=ALL_PAIRS,local=True)
    rows['verified_after']=[val(r,ns) for r in rows.itertuples()]
    rows['residual_pp']=100*(rows.verified_after-rows.target)
    rows.to_csv(out/'residuals.csv',index=False)
    print('residual',rows.groupby(['origin','a','b']).residual_pp.agg(['size','min','max']),flush=True)
    # Publish diagnostic, but never install a nonconvergent calibration.
    if rows.residual_pp.abs().max()>.25+1e-8: raise RuntimeError('Joint seat calibration did not reach 0.25pp')
    def summary(r,s):
        return dict(**r.winner.value_counts().reindex(PARTIES,fill_value=0).to_dict(),alp_lnp=s['ALP','LNP']['ALP'],alp_on=s['ALP','ON']['ALP'],**{f'{o}_{a}_v_{b}':(s[canonical(a,b)]['flows'][o] if canonical(a,b)[0]==a else 100-s[canonical(a,b)]['flows'][o]) for o,a,b in NATIONAL})
    central=pd.DataFrame([dict(arm='old',**summary(before,bs)),dict(arm='OTM034',**summary(after,ns))]);central.to_csv(out/'central.csv',index=False);print(central.to_string(index=False),flush=True)
    changes=before[['division','winner','final_two','winner_pct']].merge(after[['division','winner','final_two','winner_pct']],on='division',suffixes=('_old','_new'))
    changes.to_csv(out/'central_seats.csv',index=False)
    weights=dict(zip(seats.division_key,calibration_weights(seats))); rows['weight']=rows.origin_mass*rows.division_key.map(weights)
    grouped=[]
    for key,g in rows.groupby(['origin','a','b']):
        grouped.append(dict(origin=key[0],a=key[1],b=key[2],old=np.average(g.old_rate,weights=g.weight),new=np.average(g.verified_after,weights=g.weight),target=np.average(g.target,weights=g.weight),mae_pp=g.residual_pp.abs().mean(),max_pp=g.residual_pp.abs().max()))
    pd.DataFrame(grouped).to_csv(out/'national.csv',index=False)
    if simulate:
        from SRC.forecast_engine import run_forecast
        counts=[]; winners=[]; primaries=[]
        for name, params in [('old',p),('OTM034',fitted)]:
            print('500 draws',name,flush=True)
            r=run_forecast(seats,m,params,pvi,base,state,e,targets,settings,workers=4)
            counts.append(r['counts']);winners.append(r['winners']);primaries.append(r['primaries'])
        np.testing.assert_array_equal(primaries[0].to_numpy(),primaries[1].to_numpy())
        pd.DataFrame({'old':counts[0].mean(),'new':counts[1].mean(),'delta':(counts[1]-counts[0]).mean(),'paired_se':(counts[1]-counts[0]).std(ddof=1)/np.sqrt(500)}).to_csv(out/'paired_means.csv')
        probs=[]
        for name,w in zip(('old','new'),winners):
            for k in w.columns:
                probs.append(dict(division=k,arm=name,**{party:(w[k]==party).mean() for party in PARTIES}))
        pd.DataFrame(probs).to_csv(out/'paired_seats.csv',index=False)
    if install:
        # Install only after diagnostics/checks complete. Keep exact original columns.
        rows[old.columns].to_csv(SHIFT_PATH,index=False,float_format='%.10f')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('snapshot');ap.add_argument('source');ap.add_argument('out');ap.add_argument('--simulate',action='store_true');ap.add_argument('--install',action='store_true');ap.add_argument('--baseline-shifts',type=Path,default=SHIFT_PATH);a=ap.parse_args();diagnostic(a.snapshot,a.source,a.out,a.simulate,a.install,a.baseline_shifts)
