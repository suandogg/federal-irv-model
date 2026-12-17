"""Combine federal_runs.py chunks into summaries and forecast-history style entries."""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'otm-site-restyle' / 'scripts'))
from government_view import classify, LABELS  # noqa: E402

P = ['ALP', 'LNP', 'GRN', 'ON', 'IND', 'OTH']


def load(day_dir):
    files = sorted(glob.glob(f'{day_dir}/chunk*.npz'), key=lambda f: int(Path(f).stem[5:]))
    zs = [np.load(f, allow_pickle=True) for f in files]
    w = np.concatenate([z['winners'] for z in zs])
    c = pd.DataFrame(np.concatenate([z['counts'] for z in zs]), columns=zs[0]['parties'])
    return w, c, zs[0]['divisions'], len(files), json.loads(Path(day_dir, 'meta.json').read_text())


def entry(day_dir, names, kind='backcast'):
    w, c, divs, n, meta = load(day_dir)
    gov = c.apply(lambda r: classify({p: int(r[p]) for p in P}, 76), axis=1).value_counts(normalize=True) * 100
    assert set(gov.index) <= LABELS.keys() and abs(gov.sum() - 100) < 1e-6
    day = Path(day_dir).name
    return {'id': f'federal-{kind}-{day}', 'kind': kind, 'label': 'Backcast' if kind == 'backcast' else 'Forecast',
            'published': f'{day}T00:00:00+11:00', 'poll_cutoff': day, 'poll_count': meta['poll_count'],
            'latest_fieldwork': meta['latest_fieldwork'], 'horizon_months': meta['horizon_months'],
            'mrp': {'weight': meta['mrp_weight'], 'source': meta['mrp_source_file'], 'sha256': meta.get('mrp_sha256')},
            'draws': len(w), 'seeds': [meta['seed_base'] + k for k in range(n)],
            'parties': {p: round(float(c[p].mean()), 3) for p in P},
            'intervals': {p: [int(np.quantile(c[p], .05)), int(np.median(c[p])), int(np.quantile(c[p], .95))] for p in P},
            'gov': {k: round(float(v), 3) for k, v in gov.items()},
            'primary': meta['targets'],
            'seats': {names.get(k, k): {p: round(100 * float((w[:, i] == p).mean()), 3) for p in P} for i, k in enumerate(divs)}}


if __name__ == '__main__':
    out_dir = Path(sys.argv[1])
    sys.path.insert(0, str(ROOT))
    from SRC.loaders import load_seat_metadata
    seats = load_seat_metadata()
    names = dict(zip(seats.division_key, seats.division))
    rows = []
    for d in sorted(glob.glob(str(out_dir / '20*'))):
        e = entry(d, names, 'forecast' if Path(d).name == sys.argv[2] else 'backcast')
        rows.append(e)
        hung = 100 - sum(e['gov'].get(k, 0) for k in ('labor_majority', 'coalition_majority', 'on_majority', 'other_majority'))
        print(Path(d).name, e['draws'], ' '.join(f"{p} {e['parties'][p]:5.1f}" for p in P),
              f"ALPmaj {e['gov'].get('labor_majority', 0):5.1f} hung {hung:5.1f}")
    Path(out_dir.parent / 'entries.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
