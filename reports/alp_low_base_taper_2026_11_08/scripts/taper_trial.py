import sys; sys.path.insert(0,'.')
import numpy as np, pandas as pd
import SRC.irv as irv
from SRC.loaders import (load_seat_metadata,load_params,load_partisan_vote_index,load_baseline_results_by_seat,load_baseline_primary_by_state)
from SRC.forecast_engine import draw_targets
from SRC.forecast_params import load_forecast_params
from SRC.constants import PARTIES
seats=load_seat_metadata();params=load_params();pvi=load_partisan_vote_index(params)
br=load_baseline_results_by_seat();bp=load_baseline_primary_by_state();settings,_=load_forecast_params()
K=0.30; BASE=bp['National']['ALP']/100; AI=PARTIES.index('ALP')
def tapered_pvi(target_alp):
    # Equivalent ALP PVI so that target+pvi' = B + swing*min(1,B/K)  (a=1)
    p=pvi.copy(); B=BASE+p['ALP']; sw=target_alp-BASE
    p['ALP']=B+sw*np.minimum(1,B/K)-target_alp
    return p
def build(t,taper):
    tot=sum(t.values()); P=tapered_pvi(t['ALP']/tot) if taper else pvi
    return irv.apply_statewide_primary_adjustment(seats,t,P,params=params,baseline_results_by_seat=br,baseline_primary_by_state=bp)
def perturb(adj,rng,taper):
    base=adj[PARTIES].to_numpy(float); rows=base.sum(1); cols=base.sum(0)
    reg={r:rng.normal(0,settings['REGION_PRIMARY_SD_PP'],6)/100 for r in sorted(adj.state.unique())}
    shock=np.array([reg[r] for r in adj.state]); shock+=rng.normal(0,settings['SEAT_PRIMARY_SD_PP']/100,base.shape)
    if taper: shock[:,AI]*=np.minimum(1,base[:,AI]/K)
    x=np.where(base>0,np.maximum(base+shock,1e-12),0)
    for _ in range(2000):
        x*=np.divide(cols,x.sum(0),out=np.zeros_like(cols),where=cols>0); x*=(rows/x.sum(1))[:,None]
        if np.max(np.abs(x.sum(0)-cols))<1e-9: break
    o=adj.copy(); o[PARTIES]=x; return o
scen={'default 2025':[34.56,31.82,12.2,6.4,7.27,7.75],
      'Newspoll Oct 26-29 (ALP27 ON28 LNP21)':[27,21,13,28,6,5],
      'Newspoll Oct 5-8 (ALP29 ON28 LNP20)':[29,20,13,28,5.5,4.5]}
for name,t in scen.items():
    tg=dict(zip(PARTIES,t)); print('\n==',name)
    for taper in (False,True):
        c=build(tg,taper).set_index('division_key')['ALP']*100
        rng=np.random.default_rng(20261014); N=1000; any1=0; dm=[]
        for _ in range(N):
            nat=draw_targets(tg,settings,rng); a=perturb(build(nat,taper),rng,taper).set_index('division_key')['ALP']*100
            any1+=(a<1).any(); dm.append(a)
        dm=pd.concat(dm,axis=1); lows=c.sort_values().index[:6]
        p1={k:(dm.loc[k]<1).mean()*100 for k in lows}
        print(f" taper={'on ' if taper else 'off'} mean ALP {c.mean():.2f}; central<5: {(c<5).sum()}; any seat<1% in {any1/N*100:.1f}% of draws")
        print('   '+'; '.join(f"{k.title()} {c[k]:.1f} (draw {dm.loc[k].mean():.1f}, <1% {p1[k]:.0f}%)" for k in lows))
    hi=c[c>40]
