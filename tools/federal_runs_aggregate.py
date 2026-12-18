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

from federal_runs import BACKCAST_DATES
from federal_stage_output import CODES, FORCED

P = ['ALP', 'LNP', 'GRN', 'ON', 'IND', 'OTH']


def load(day_dir):
    files = sorted(glob.glob(f'{day_dir}/chunk*.npz'), key=lambda f: int(Path(f).stem[5:]))
    blocks = []
    for k, f in enumerate(files):
        if Path(f).stem != f'chunk{k}':
            raise ValueError(f'Missing chunk {k} in {day_dir}')
        with np.load(f, allow_pickle=True) as z:
            blocks.append((z['winners'], z['counts'], z['parties'], z['divisions']))
    w = np.concatenate([block[0] for block in blocks])
    c = pd.DataFrame(np.concatenate([block[1] for block in blocks]), columns=blocks[0][2])
    divs = blocks[0][3]
    if any(not np.array_equal(block[3], divs) or not np.array_equal(block[2], blocks[0][2]) for block in blocks):
        raise ValueError(f'Roster changed between chunks in {day_dir}')
    if not np.isin(w, P).all() or not c.sum(axis=1).eq(len(divs)).all():
        raise ValueError(f'Missing winners or seat totals in {day_dir}')
    return w, c, divs, len(files), json.loads(Path(day_dir, 'meta.json').read_text())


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


def recorded_summary(day_dir, baseline):
    """Aggregate local per-draw records. Shares and margins below are percentage points."""
    w, counts, divisions, n, meta = load(day_dir)
    fields = ('seat_primaries', *FORCED, *(f'national_{field}' for field in FORCED),
              *(f'stage{stage}_{field}' for stage in (2, 3, 4) for field in ('codes', 'shares')))
    blocks = []
    for k in range(n):
        chunk_meta = json.loads((Path(day_dir) / f'chunk{k}.json').read_text())
        if chunk_meta['engine_commit'] != meta['engine_commit'] or chunk_meta['seed'] != meta['seed_base'] + k:
            raise ValueError('Mixed engine commits or unexpected seed')
        with np.load(Path(day_dir) / f'chunk{k}.npz', allow_pickle=False) as z:
            blocks.append({field: z[field] for field in fields})
    values = {field: np.concatenate([block[field] for block in blocks]) for field in fields}
    del blocks
    labels = np.array(['LNP' if p in ('LP', 'NP') else p for p in CODES])

    def summarize_stage(stage, seat):
        codes = values[f'stage{stage}_codes'][:, seat]
        shares = values[f'stage{stage}_shares'][:, seat].astype(float)
        parties = labels[codes]
        keys = ['+'.join(sorted(set(field) - {''})) for field in parties]
        frequencies = pd.Series(keys).value_counts()
        conditional = {}
        for party in P:
            flag = (parties == party).any(axis=1)
            sample = int(flag.sum())
            conditional[party] = {
                'draws': sample,
                'mean_share': (100 * float(np.where(parties == party, shares, 0).sum(axis=1)[flag].mean())
                               if sample >= 50 else '<50 draws'),
            }
        return codes, shares, keys, {
            'sets': {str(k): {'draws': int(v), 'percent': 100 * int(v) / len(w)}
                     for k, v in frequencies.items()},
            'short_initial_fields': int(((codes != 0).sum(axis=1) < stage).sum()),
            'conditional_shares': conditional,
        }

    def distribution(array, scale=1):
        a = np.asarray(array) * scale
        if not len(a):
            return {'draws': 0}
        return dict(draws=len(a), mean=float(a.mean()), p05=float(np.quantile(a, .05)),
                    median=float(np.quantile(a, .50)), p95=float(np.quantile(a, .95)))

    seats = {}
    for i, key in enumerate(divisions):
        code2, share2, pairs, two = summarize_stage(2, i)
        code3, share3, _, three = summarize_stage(3, i)
        _, _, _, four = summarize_stage(4, i)
        paths = {}
        for pair, frame in pd.DataFrame({'pair': pairs, 'winner': w[:, i]}).groupby('pair'):
            totals = frame.winner.value_counts()
            paths[pair] = dict(draws=len(frame), frequency=100 * len(frame) / len(w),
                               win_given_pair={p: 100 * int(totals.get(p, 0)) / len(frame) for p in P})
        mean = values['seat_primaries'][:, i].astype(float).mean(axis=0) * 100
        seats[key] = dict(
            win={p: 100 * int((w[:, i] == p).sum()) / len(w) for p in P}, paths_to_victory=paths,
            stage2=two, stage3=three, stage4=four,
            exclusion_margin=distribution((share3[:, 1] - share3[:, 2])[code3[:, 2] != 0], 100),
            finish_margin=distribution((share2[:, 0] - share2[:, 1])[code2[:, 1] != 0], 100),
            primaries=dict(zip(P, mean)),
            primary_swing_2025={p: float(mean[j]) - float(baseline.at[key, p + '_primary'])
                                for j, p in enumerate(P) if key in baseline.index},
            forced={name: dict(zip(columns, (100 * values[name][:, i].astype(float).mean(axis=0)).tolist()))
                    for name, columns in FORCED.items()},
        )
    gov = counts.apply(lambda row: classify(row, 76), axis=1).value_counts(normalize=True)
    return dict(date=meta['date'], draws=len(w), engine_commit=meta['engine_commit'],
                national_forced_weighting=meta['national_forced_weighting'], seats=seats,
                government={k: 100 * float(v) for k, v in gov.items()},
                seat_totals={p: {int(k): int(v) for k, v in counts[p].value_counts().items()} for p in P},
                national_forced={name: {column: distribution(values[f'national_{name}'][:, j], 100)
                                        for j, column in enumerate(columns)} for name, columns in FORCED.items()})


if __name__ == '__main__':
    out_dir = Path(sys.argv[1])
    sys.path.insert(0, str(ROOT))
    from SRC.loaders import load_baseline_results_by_seat, load_seat_metadata
    seats = load_seat_metadata()
    names = dict(zip(seats.division_key, seats.division))
    baseline = load_baseline_results_by_seat().set_index('division_key')
    release = sys.argv[2]
    rows = []
    summary_dir = out_dir.parent / 'stage-summaries'
    summary_dir.mkdir(exist_ok=True)
    for d in sorted(glob.glob(str(out_dir / '20*'))):
        day = Path(d).name
        e = entry(d, names, 'forecast' if day == release else 'backcast')
        expected = 10000 if day == release else 4000
        if e['draws'] != expected:
            raise ValueError(f'{day}: expected {expected} complete draws')
        rows.append(e)
        summary = recorded_summary(d, baseline)
        if day == release:
            central_path = out_dir.parent / 'central-release.json'
            central = json.loads(central_path.read_text())
            comparison = {p: {'mean':e['parties'][p], 'median':e['intervals'][p][1],
                              'central':int(central[p]), 'mean_minus_central':round(e['parties'][p]-central[p],3),
                              'median_minus_central':e['intervals'][p][1]-int(central[p])} for p in P}
            e['central_count'] = {p:int(central[p]) for p in P}
            e['seat_comparison'] = comparison
            summary['seat_comparison'] = comparison
            (out_dir.parent/'release-headline.json').write_text(json.dumps(comparison,indent=2)+'\n')

        (summary_dir / f'{day}.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1, allow_nan=False) + '\n')
        hung = 100 - sum(e['gov'].get(k, 0) for k in ('labor_majority', 'coalition_majority', 'on_majority', 'other_majority'))
        print(day, e['draws'], ' '.join(f"{p} {e['parties'][p]:5.1f}" for p in P),
              f"ALPmaj {e['gov'].get('labor_majority', 0):5.1f} hung {hung:5.1f}")
    expected_dates = {day.isoformat() for day in BACKCAST_DATES} | {release}
    if {e['poll_cutoff'] for e in rows} != expected_dates:
        raise ValueError('Missing planned dates')
    (out_dir.parent / 'entries.json').write_text(json.dumps(rows, ensure_ascii=False, indent=1) + '\n')
