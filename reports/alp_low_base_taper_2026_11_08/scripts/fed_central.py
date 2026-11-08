import sys; sys.path.insert(0,'.')
import pandas as pd, numpy as np
from SRC.loaders import (load_seat_metadata,load_params,load_partisan_vote_index,load_baseline_results_by_seat,load_baseline_primary_by_state)
from SRC.irv import apply_statewide_primary_adjustment
from SRC.constants import PARTIES
seats=load_seat_metadata();params=load_params();pvi=load_partisan_vote_index(params)
br=load_baseline_results_by_seat();bp=load_baseline_primary_by_state()
print('a',params.get('primary_model'))
print('national baseline',bp.get('National'))
scen={'default 2025':[34.56,31.82,12.2,6.4,7.27,7.75],
 'ALP30 ON15':[30,28,12,15,7.5,7.5],
 'ALP27 ON20':[27,27,12,20,7,7],
 'ALP24 ON24':[24,27,12,24,6.5,6.5]}
pv=pvi.set_index('division_key')
for name,t in scen.items():
    adj=apply_statewide_primary_adjustment(seats,dict(zip(PARTIES,t)),pvi,params=params,baseline_results_by_seat=br,baseline_primary_by_state=bp)
    adj=adj.set_index('division_key')
    raw=t[0]/sum(t)+pv.loc[adj.index,'ALP']
    a=adj['ALP']*100
    print(f'\n== {name}: ALP mean {a.mean():.2f} min {a.min():.2f}; seats raw<=0: {(raw<=0).sum()}; ALP<5: {(a<5).sum()} <10: {(a<10).sum()}')
    low=a.sort_values().head(8)
    print(pd.DataFrame({'ALP':low.round(2),'rawALP':(raw[low.index]*100).round(2),'IND':(adj.loc[low.index,'IND']*100).round(1),'ON':(adj.loc[low.index,'ON']*100).round(1)}).to_string())
