import sys; sys.path.insert(0,'.')
import numpy as np, pandas as pd
from SRC.loaders import (load_seat_metadata,load_params,load_partisan_vote_index,load_baseline_results_by_seat,load_baseline_primary_by_state)
from SRC.irv import apply_statewide_primary_adjustment
from SRC.forecast_engine import draw_targets, perturb_local_primaries
from SRC.forecast_params import load_forecast_params
from SRC.constants import PARTIES
seats=load_seat_metadata();params=load_params();pvi=load_partisan_vote_index(params)
br=load_baseline_results_by_seat();bp=load_baseline_primary_by_state();settings,_=load_forecast_params()
TAPER=len(sys.argv)>1
pv=pvi.set_index('division_key')['ALP']
def build(t):
    adj=apply_statewide_primary_adjustment(seats,t,pvi,params=params,baseline_results_by_seat=br,baseline_primary_by_state=bp)
    return adj
for name,t in {'default 2025':[34.56,31.82,12.2,6.4,7.27,7.75],'ALP30 ON15':[30,28,12,15,7.5,7.5],'ALP27 ON20':[27,27,12,20,7,7]}.items():
    tg=dict(zip(PARTIES,t)); rng=np.random.default_rng(20261014); N=1000
    any1=0; indi=[]; mins=[]
    for _ in range(N):
        nat=draw_targets(tg,settings,rng); adj=build(nat)
        adj=perturb_local_primaries(adj,settings,rng)
        a=adj.set_index('division_key')['ALP']*100
        any1+= (a<1).any(); indi.append(a['INDI']); mins.append(a.min())
    c=build(tg).set_index('division_key')['ALP']*100
    indi=np.array(indi)
    print(f"{name}: central Indi {c['INDI']:.1f}; draws Indi mean {indi.mean():.1f}, P(<1%) {np.mean(indi<1)*100:.1f}%, P(<2%) {np.mean(indi<2)*100:.1f}%; draws with any seat <1% ALP {any1/N*100:.1f}%; median min {np.median(mins):.2f}")
