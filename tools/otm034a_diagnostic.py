"""OTM-034a: non-inner-metro centring, at frozen 19 Dec primaries."""
import argparse, sys
from pathlib import Path
import pandas as pd
import numpy as np
from otm034_diagnostic import (ROOT, NATIONAL, senate_anchors, load_seat_metadata, load_preference_matrices,
    load_params, load_candidate_irv_evidence, load_forecast_params, load_partisan_vote_index,
    load_baseline_results_by_seat, load_baseline_primary_by_state, inputs_at, RELEASE_DATE, SEED_BASE,
    apply_statewide_primary_adjustment, central_with_decomposition, ALL_PAIRS, calibration_weights,
    calibrate, SHIFT_PATH, load_shifts, PARTIES)
from SRC.seat_pair_shifts import canonical
SCOPE_PAIRS=(('ALP','LNP','ON'),('GRN','LNP','ON'))
SCOPE_CLASSES={'Outer metro','Provincial','Rural'}

def run(snapshot,source,out,pre034,prior034,simulate=False,install=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    meta=inputs_at(RELEASE_DATE,snapshot); targets=meta['targets']
    seats=load_seat_metadata();m=load_preference_matrices();p=load_params();e=load_candidate_irv_evidence()
    settings=load_forecast_params()[0];settings.update(MRP_WEIGHT=meta['mrp_weight'],MRP_SOURCE_FILE=meta['mrp_source_file'],POLL_HORIZON_MONTHS=meta['horizon_months'],SIMULATIONS=500,SEED=SEED_BASE)
    pvi=load_partisan_vote_index(p);base=load_baseline_results_by_seat();state=load_baseline_primary_by_state()
    p=dict(p,mrp_settings=settings,origin_pair_shifts=load_shifts(Path(prior034)))
    p0=dict(p,origin_pair_shifts=load_shifts(Path(pre034)))
    x=apply_statewide_primary_adjustment(seats,targets,pvi,p,base,state)
    old=pd.read_csv(pre034);prior=pd.read_csv(prior034);assert len(old)==447 and len(prior)==897
    anchors,gradient=senate_anchors(seats,m,source)
    anchors.to_csv(out/'senate_anchors.csv',index=False);gradient.to_csv(out/'senate_gradient.csv',index=False)
    by={k:[(r.origin,r.a,r.b,r.anchor,r.anchor_source) for r in g.itertuples()] for k,g in pd.concat([old,anchors],ignore_index=True).groupby('division_key')}
    before,_,bs=central_with_decomposition(x,m,p0,e,pairs=ALL_PAIRS,local=True)
    prior_r,_,ps=central_with_decomposition(x,m,p,e,pairs=ALL_PAIRS,local=True)
    weights=dict(zip(seats.division_key,calibration_weights(seats)))
    scope=set(seats.loc[seats.classification.isin(SCOPE_CLASSES),'division_key'])
    assert len(scope)==107
    def val(s,key,o,a,b):
        pair=canonical(a,b);v=s['_local'][(key,pair)].get(o)
        return (v[0] if pair[0]==a else 1-v[0],v[1]) if v else (np.nan,0.)
    national=dict(NATIONAL);targets_scope=[]
    for triple in SCOPE_PAIRS:
        vv=[];ww=[]
        for k in scope:
            v,mass=val(bs,k,*triple)
            if mass:vv.append(v);ww.append(weights[k]*mass)
        national[triple]=np.average(vv,weights=ww)
        targets_scope.append(dict(origin=triple[0],a=triple[1],b=triple[2],scope_target=national[triple],divisions=len(scope)))
    fitted,rows=calibrate(x,m,dict(p,origin_pair_shifts={}),e,by,national,iterations=64,target_keys={k:scope for k in SCOPE_PAIRS})
    rows=pd.DataFrame(rows);rows['classification']=rows.division_key.map(seats.set_index('division_key').classification)
    rows['scope']=rows.division_key.isin(scope)
    after,_,ns=central_with_decomposition(x,m,fitted,e,pairs=ALL_PAIRS,local=True)
    for label,s in [('pre034',bs),('otm034',ps),('otm034a',ns)]:
        rows[label]=[val(s,r.division_key,r.origin,r.a,r.b)[0] for r in rows.itertuples()]
    rows['residual_pp']=100*(rows.otm034a-rows.target);rows['weight']=rows.origin_mass*rows.division_key.map(weights)
    rows.to_csv(out/'residuals.csv',index=False)
    assert len(rows)==897 and rows.residual_pp.abs().max()<=.25+1e-8
    def group_stats(g):
        return dict(seats=len(g),pre034=np.average(g.pre034,weights=g.weight),otm034=np.average(g.otm034,weights=g.weight),otm034a=np.average(g.otm034a,weights=g.weight),target=np.average(g.target,weights=g.weight),mae_pp=g.residual_pp.abs().mean(),max_pp=g.residual_pp.abs().max())
    fields=['origin','a','b']
    for col,name in [([], 'national'),(['classification'],'model_gradient'),(['scope'],'scope')]:
        groups=[dict(zip(fields+col,k),**group_stats(g)) for k,g in rows.groupby(fields+col)]
        pd.DataFrame(groups).to_csv(out/f'{name}.csv',index=False)
    for d in targets_scope:
        mask=rows.scope & (rows.origin==d['origin']) & (rows.a==d['a']) & (rows.b==d['b']); g=rows[mask]; stats=group_stats(g)
        assert abs(stats['target']-d['scope_target'])<1e-9 and abs(stats['otm034a']-d['scope_target'])<=.0025
        d.update(actual=stats['otm034a'],national=group_stats(rows[(rows.origin==d['origin'])&(rows.a==d['a'])&(rows.b==d['b'])])['otm034a'])
    pd.DataFrame(targets_scope).to_csv(out/'scope_targets.csv',index=False)
    # Keep Coalition-origin geographic anchor target identical to OTM-034.
    check=rows.merge(prior,on=['division_key','origin','a','b'],suffixes=('','_prior'));g=check[(check.origin=='LNP')&(check.a=='ALP')&(check.b=='ON')];assert np.allclose(g.target,g.target_prior,atol=1e-9,rtol=0)
    print(pd.DataFrame(targets_scope).to_string(index=False),flush=True)
    def summary(r,s):
        return dict(**r.winner.value_counts().reindex(PARTIES,fill_value=0).to_dict(),alp_lnp=s['ALP','LNP']['ALP'],alp_on=s['ALP','ON']['ALP'])
    central=pd.DataFrame([dict(arm=n,**summary(r,s)) for n,r,s in [('pre034',before,bs),('otm034',prior_r,ps),('otm034a',after,ns)]])
    central.to_csv(out/'central.csv',index=False);print(central.to_string(index=False),flush=True)
    changes=pd.DataFrame({'division':before.division})
    for label,r in [('pre034',before),('otm034',prior_r),('otm034a',after)]:
        for col in ('winner','final_two','winner_pct'):changes[f'{label}_{col}']=r[col]
    changes.to_csv(out/'central_seats.csv',index=False)
    if simulate:
        from SRC.forecast_engine import run_forecast
        results={}
        for label,params in [('otm034',p),('otm034a',fitted)]:
            print('500 draws',label,flush=True)
            results[label]=run_forecast(seats,m,params,pvi,base,state,e,targets,settings,workers=4)
        a,b=results.values();np.testing.assert_array_equal(a['primaries'].to_numpy(),b['primaries'].to_numpy())
        delta=b['counts']-a['counts'];pd.DataFrame(dict(otm034=a['counts'].mean(),otm034a=b['counts'].mean(),delta=delta.mean(),paired_se=delta.std(ddof=1)/np.sqrt(500))).to_csv(out/'paired_means.csv')
        probs=[]
        for label,r in results.items():
            w=r['winners']
            for k in w.columns:probs.append(dict(division=k,arm=label,**{party:(w[k]==party).mean() for party in PARTIES}))
        pd.DataFrame(probs).to_csv(out/'paired_seats.csv',index=False)
    if install:rows[old.columns].to_csv(SHIFT_PATH,index=False,float_format='%.10f')
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('snapshot');ap.add_argument('source');ap.add_argument('out');ap.add_argument('--pre034',required=True);ap.add_argument('--prior034',required=True);ap.add_argument('--simulate',action='store_true');ap.add_argument('--install',action='store_true');a=ap.parse_args();run(a.snapshot,a.source,a.out,a.pre034,a.prior034,a.simulate,a.install)
