"""Seat-local log-odds corrections on origin parcels, after ordinary routing and shocks."""
import csv
import math
import hashlib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SHIFT_PATH = ROOT/'data/derived/ORIGIN_PAIR_SHIFTS.csv'
DETOUR_PATH = ROOT/'data/derived/ORIGIN_DETOUR_ROUTES.csv'

def logit(s):
    s = min(1-1e-7, max(1e-7, s))
    return math.log(s/(1-s))

def logistic(x):
    return 1/(1+math.exp(-max(-40, min(40,x))))

def shift(weights, categories, origin, rows):
    """Maintain each pair's combined mass; preserve candidate shares within each category."""
    for o,a,b,delta in rows:
        if o != origin or not delta:
            continue
        x = sum(w for w,c in zip(weights,categories) if c==a)
        y = sum(w for w,c in zip(weights,categories) if c==b)
        if x<=0 or y<=0:
            continue
        s = logistic(math.log(x/y)+delta)
        weights = [w*(x+y)*s/x if c==a else w*(x+y)*(1-s)/y if c==b else w
                   for w,c in zip(weights,categories)]
    return weights

def load_shifts(path=SHIFT_PATH):
    out={}
    if not path.exists():
        return out
    with path.open() as f:
        for r in csv.DictReader(f):
            row=(r['origin'],r['a'],r['b'],float(r['delta_step']))
            if not math.isfinite(row[-1]) or any(x[:3]==row[:3] for x in out.get(r['division_key'],[])):
                raise ValueError(f'Invalid or duplicate seat pair shift: {r}')
            out.setdefault(r['division_key'],[]).append(row)
    return out

def load_detours(path=DETOUR_PATH):
    if not path.exists():
        return {}
    with path.open() as f:
        return {r['state']:(float(r['share_alp']),int(r['n'])) for r in csv.DictReader(f)}

def input_signature():
    paths=list((ROOT/'data/raw').glob('*.csv'))+list((ROOT/'data/derived').glob('*.csv'))
    paths+=list((ROOT/'data').glob('*sync*'))
    return hashlib.sha256(b''.join(p.name.encode()+p.read_bytes() for p in sorted(paths) if p.is_file())).hexdigest()

def enabled(params):
    return 'origin_pair_splits' not in params and not params.get('legacy_primary_builder',False)

def canonical(a,b):
    order=('ALP','LNP','ON','GRN')
    return tuple(sorted((a,b),key=order.index))

def calibrate(adjusted, matrices, params, evidence, anchors, national_targets, *, iterations=36, target_keys=None):
    """Solve national anchor shifts, then fixed seat step shifts (not per draw).
    anchors: key -> [(origin,a,b,anchor proportion, source)].
    national_targets: (origin,a,b)->proportion; absent means no national shift.
    target_keys: optional triple -> division keys used to solve that offset (apply to all seats).
    Returns new params and one row per nonzero-origin seat/target, including residual.
    """
    from .candidate_irv import run_candidate_irv_for_seat
    from .origin_decomposition import central_with_decomposition, seat_flows
    from .irv import calibration_weights
    pairs=tuple(dict.fromkeys(canonical(a,b) for rows in anchors.values() for _,a,b,*_ in rows))
    _,_,s=central_with_decomposition(adjusted,matrices,params,evidence,pairs=pairs,local=True)
    local=s['_local']
    def measure(key,o,a,b):
        pair=canonical(a,b)
        v=local[key,pair].get(o)
        return (v[0] if a==pair[0] else 1-v[0],v[1]) if v else (None,0.)
    weights=dict(zip(adjusted.division_key,calibration_weights(adjusted)))
    national={}
    for triple,target in national_targets.items():
        scope=(target_keys or {}).get(triple)
        rows=[(x,weights[k]*measure(k,*triple)[1]) for k,rs in anchors.items() for o,a,b,x,_ in rs if (o,a,b)==triple and (scope is None or k in scope)]
        mass=sum(w for _,w in rows)
        if not mass:continue
        lo,hi=-30.,30.
        for _ in range(65):
            mid=(lo+hi)/2
            if sum(w*logistic(logit(x)+mid) for x,w in rows)/mass<target:lo=mid
            else:hi=mid
        national[triple]=(lo+hi)/2
    output={k:list(v) for k,v in params.get('origin_pair_shifts',{}).items()}
    records=[]
    for _,seat in adjusted.iterrows():
        key=seat.division_key
        rows=[]
        existing=output.get(key,[])
        for o,a,b,x,source in anchors.get(key,[]):
            before,mass=measure(key,o,a,b)
            if before is None:continue
            d=national.get((o,a,b),0.)
            target=logistic(logit(x)+d)
            initial=sum(v for oo,aa,bb,v in existing if (oo,aa,bb)==(o,a,b))
            rows.append(dict(division_key=key,origin=o,a=a,b=b,anchor=x,anchor_source=source,
                             delta_national=d,target=target,before=before,delta_step=initial+logit(target)-logit(before),origin_mass=mass))
        if not rows:continue
        keys={(r['origin'],r['a'],r['b']) for r in rows}
        fixed=[x for x in existing if x[:3] not in keys]
        def evaluate():
            shifts=fixed+[(r['origin'],r['a'],r['b'],r['delta_step']) for r in rows]
            p=dict(params,origin_pair_shifts={key:shifts},_audit_pairs=pairs,_origin_trace=False)
            result,_=run_candidate_irv_for_seat(seat,matrices.get(key),p,evidence)
            for r in rows:
                pair=canonical(r['a'],r['b'])
                v=seat_flows(result['_origin_pairs'][pair],pair)[r['origin']][0]
                r['after']=v if r['a']==pair[0] else 1-v
            return max(abs(r['after']-r['target']) for r in rows)
        best=None
        for i in range(iterations):
            error=evaluate()
            if best is None or error<best[0]:best=(error,[r.copy() for r in rows])
            if error<=.0025:break
            for r in rows:
                r['delta_step']=max(-12,min(12,r['delta_step']+.8*(logit(r['target'])-logit(r['after']))))
        rows=best[1]
        output[key]=fixed+[(r['origin'],r['a'],r['b'],r['delta_step']) for r in rows]
        records.extend(rows)
    return dict(params,origin_pair_shifts=output),records

def slider_calibration(adjusted,matrices,params,evidence,chosen):
    from .origin_decomposition import central_with_decomposition
    pairs=tuple(dict.fromkeys(canonical(a,b) for _,a,b,_ in chosen))
    _,_,s=central_with_decomposition(adjusted,matrices,params,evidence,pairs=pairs,local=True)
    anchors={}
    for (key,pair),flows in s['_local'].items():
        for o,a,b,target in chosen:
            if canonical(a,b)!=pair or o not in flows:continue
            x=flows[o][0] if a==pair[0] else 1-flows[o][0]
            anchors.setdefault(key,[]).append((o,a,b,x,'current seat model'))
    return calibrate(adjusted,matrices,params,evidence,anchors,{(o,a,b):v for o,a,b,v in chosen})
