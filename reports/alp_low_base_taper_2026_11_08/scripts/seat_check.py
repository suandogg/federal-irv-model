exec(open('/private/tmp/claude-501/-Users-callumrees--claude-spares-spare-3EsN5a/c6e8e263-1d44-4b5c-9aa8-924f255d61e1/scratchpad/taper_trial.py').read().split('scen={')[0])
from SRC.forecast_engine import count
from SRC.loaders import load_preference_matrices
from SRC.candidate_irv import load_candidate_irv_evidence
M=load_preference_matrices(); E=load_candidate_irv_evidence()
tg=dict(zip(PARTIES,[27,21,13,28,6,5]))
for taper in (False,True):
    adj=build(tg,taper); r=count(adj,M,params,E,True).set_index('division_key'); adj=adj.set_index('division_key')
    if not taper: print('seats off', r.winner.value_counts().to_dict())
    else: print('seats on', r.winner.value_counts().to_dict())
    for k in ['GROOM','GREY','RYAN']:
        print(' taper' if taper else ' off', k, (adj.loc[k,PARTIES]*100).round(1).to_dict(), r.loc[k,'winner'], r.loc[k,'runner_up'], [c for c in r.columns if 'elim' in c.lower() or 'trace' in c.lower() or 'order' in c.lower()][:3])
    print('  cols', list(r.columns)[:25]) if not taper else None
