import sys,time; sys.argv=['x']; exec(open(sys.path[0]+'/taper_trial.py').read().split('scen={')[0])
from SRC.forecast_engine import count
from SRC.loaders import load_preference_matrices
from SRC.candidate_irv import load_candidate_irv_evidence
M=load_preference_matrices(); E=load_candidate_irv_evidence()
for name,t in {'ALP27 ON28 LNP21':[27,21,13,28,6,5],'ALP29 ON28 LNP20':[29,20,13,28,5.5,4.5]}.items():
    tg=dict(zip(PARTIES,t)); out={}
    for taper in (False,True):
        r=count(build(tg,taper),M,params,E,True).set_index('division_key'); out[taper]=r
    a,b=out[False],out[True]
    print('\n==',name,'seats off:',a.winner.value_counts().to_dict(),'on:',b.winner.value_counts().to_dict())
    ch=a.index[a.winner!=b.winner]
    for k in ch: print('  ',k,a.at[k,'winner'],'->',b.at[k,'winner'], f"margin off {(a.at[k,'winner_pct']-.5)*100:.2f} on {(b.at[k,'winner_pct']-.5)*100:.2f}")
    low=['INDI','CALARE','MACKELLAR','COWPER','KOOYONG','WANNON']
    for k in low: print('  ',k, a.at[k,'winner'],f"{(a.at[k,'winner_pct'])*100:.1f}",'->',b.at[k,'winner'],f"{(b.at[k,'winner_pct'])*100:.1f}")
