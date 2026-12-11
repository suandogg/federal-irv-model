"""Build an unpublished CPython 3.13 candidate for the Chrome parity gate."""
import ast, importlib.util, json, marshal, random, sys, zipfile
from pathlib import Path

from SRC.federal_web import calculate, inputs
from SRC.constants import PARTIES
from SRC.irv import calibration_weights

ROOT = Path(__file__).resolve().parents[1]


def plain(x):
    if isinstance(x, dict):
        return {plain(k):plain(v) for k,v in x.items() if k not in
                ('notes','comment','source','review','decision','description','rationale')}
    if type(x) in (tuple, list, set, frozenset):
        return type(x)(plain(v) for v in x)
    if hasattr(x, 'item'):
        return x.item()
    return x


def tables():
    seats, matrices, params, pvi, baseline, state, evidence = inputs()
    columns = ['division','division_key','state','held_by','classification','formal_votes',
               'ind_candidate_status','ind_swing_responsiveness','on_contests',
               'second_coalition_status','national_fraction','second_coalition_party',*PARTIES]
    assert seats.on_contests.any() and not params.get('low_base_taper')
    return plain((seats[columns].to_dict('records'), matrices, params,
                  pvi[['division_key',*PARTIES]].to_dict('records'),
                  baseline[['division_key',*(p+'_primary' for p in PARTIES)]].to_dict('records'),
                  {'National':state['National']},evidence,calibration_weights(seats).tolist()))


def module(name):
    source = (ROOT/'SRC'/(name+'.py')).read_text()
    source = source.replace('import pandas as pd','from SRC import web_columns as pd')
    tree = ast.parse(source)
    drop = {'load_candidate_irv_evidence','run_candidate_irv_all','run_irv_all','inputs',
            'load_routes','calibration_weights'}
    tree.body = [n for n in tree.body if getattr(n,'name',None) not in drop
                 and not (isinstance(n,ast.ImportFrom) and n.module=='low_base_taper')]
    if name == 'irv':
        source = ast.unparse(tree)
        start = source.index("    if not legacy and 'on_contests' in adjusted:")
        source = source[:start]+"    for row in adjusted.rows:\n        if not row['on_contests']: row['ON'] = 0.0\n"+source[source.index('    if legacy:',start):]
        source += """
def calibration_weights(seats):
    from SRC.federal_web import weights
    return weights
"""
        tree = ast.parse(source)
    if name == 'origin_tracking':
        tree.body += ast.parse('def load_routes(): raise ValueError()').body
    if name == 'federal_web':
        tree.body += ast.parse("""
import marshal
from SRC.web_columns import DataFrame
with open('tables.bin','rb') as f:
    seats,m,p,v,b,n,e,weights = marshal.load(f)
def inputs():
    return DataFrame(seats),m,p,DataFrame(v),DataFrame(b),n,e
""").body
    return ast.unparse(tree)


def build(release, out):
    assert sys.version_info[:2] == (3,13)
    data = json.loads(release.read_bytes())
    assert data['model_commit'].startswith('09431e5')
    t = data['targets']
    rng = random.Random(20270313)
    cases = [{'targets':t}]
    for _ in range(20):
        a = [v*rng.uniform(.55,1.45) for v in t.values()]
        cases.append({'targets':dict(zip(t,[100*x/sum(a) for x in a]))})
    out.mkdir(exist_ok=True,parents=True)
    (out/'cases.json').write_text(json.dumps(cases))
    results = [calculate(c) for c in cases]
    saved = {s['division_id']:s for s in data['seats']}
    errors = []
    for row in results[0]['central']:
        seat = saved[row['division_key']]
        assert seat['exclusion_order'] == row['exclusion_order']
        for field, candidate in zip(('winner','runner_up'),seat['final'],strict=True):
            assert row[field] == candidate['category'] and row[field+'_candidate'] == candidate['name']
        errors.append(abs(row['winner_pct']*100-seat['final'][0]['share']))
        errors.extend(abs(row[p]*100-v) for p,v in seat['primary'].items())
        for a,b in zip(row['three']['candidates'],seat['three']['candidates'],strict=True):
            assert a['entity'] == b['entity']
            errors.append(abs(a['share']-b['share']))
    for k,pair in [('alp_lnp','ALP–LNP'),('alp_on','ALP–ON')]:
        errors.append(abs(results[0]['national'][k]*100-data['forced'][pair]))
    print('Saved maximum pp',max(errors))
    if len(saved)!=150 or max(errors)>1e-12:
        raise ValueError('Saved forecast mismatch')
    (out/'native.json').write_text(json.dumps(results,allow_nan=False))
    with zipfile.ZipFile(out/'model.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('tables.bin',marshal.dumps(tables()))
        for name in ('__init__','constants','candidate_irv','irv','portable_math','preference_engine',
                     'evidence','origin_tracking','forecast_preferences','reliability','web_columns','federal_web'):
            path = 'SRC/'+name+'.pyc'
            code = compile('' if name=='__init__' else module(name),path,'exec',optimize=2)
            z.writestr(path,importlib.util.MAGIC_NUMBER+bytes(12)+marshal.dumps(code))


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
