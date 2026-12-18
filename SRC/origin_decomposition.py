"""Forced end-to-end origin decomposition, with audit-only pairs and no global hooks."""
from collections import defaultdict
from itertools import combinations
PAIRS = (("ALP","LNP"),("ALP","ON"))
ALL_PAIRS = tuple(combinations(("ALP","LNP","ON","GRN"),2))

def seat_flows(piles, pair):
    from .candidate_irv import _entity_category as cat
    total, first = defaultdict(float), defaultdict(float)
    for holder,pile in piles.items():
        for origin,votes in pile.items():
            total[cat(origin)] += votes
            if cat(holder)==pair[0]:
                first[cat(origin)] += votes
    return {o:(first[o]/v,v) for o,v in total.items() if v>0}

def central_with_decomposition(adjusted, matrices, params, evidence, apply_calibration=True, *, pairs=PAIRS, local=False):
    from .candidate_irv import run_candidate_irv_all
    from .irv import calibration_weights
    results,trace=run_candidate_irv_all(adjusted,matrices,dict(params,_audit_pairs=tuple(pairs)),evidence,apply_calibration)
    weights=calibration_weights(adjusted)
    summary={}
    records={}
    for pair in pairs:
        total,first=defaultdict(float),defaultdict(float)
        for key,piles,w in zip(adjusted.division_key,results['_origin_pairs'],weights/weights.sum()):
            flows=seat_flows(piles[pair],pair)
            records[(key,pair)]=flows
            for o,(s,m) in flows.items():
                total[o]+=w*m
                first[o]+=w*m*s
        summary[pair]={pair[0]:100*sum(first.values()),'flows':{o:100*first[o]/v for o,v in total.items() if v},
                       'origin_share':{o:100*v for o,v in total.items()}}
    results=results.drop(columns=['_origin_pairs'])
    rows=trace[(trace.eliminated=="ALP") & (trace.alive_after=="LNP+ON")] if len(trace) else trace
    if len(rows):
        mass=(rows.transfer*(rows.LNP_flow+rows.ON_flow)).sum()
        summary['ALP_to']={'LNP':100*(rows.transfer*rows.LNP_flow).sum()/mass,'seats':rows.division.nunique()}
    if local:summary['_local']=records
    return results,trace,summary
