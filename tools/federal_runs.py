"""Federal release candidate and time-series backcasts (17 Dec 2026).

One engine and one rule set for both:
- Poll targets: the website polling pipeline (otm-site-restyle/scripts/polling.py) on a frozen POLL DATABASE
  snapshot, using only polls available at each date. Independent/Other split from eligible donors; before any
  donor exists, the 2025 election split (IND 7.27 : OTH 7.75).
- Horizon: months to 15 May 2028 at each date (SRC/poll_defaults.months_to_election).
- MRP geography (OTM-027): weight 0.25 on ALP/LNP/GRN using releases published on or before the date; OTM-033 averages individually fitted contemporaneous patterns.
  No release yet -> weight 0. Releases never apply before their publication date.
- Common random numbers: chunk k uses seed 20261014 + k at every date, so dates differ only in inputs.

Usage:
  python tools/federal_runs.py plan SNAPSHOT
  python tools/federal_runs.py chunk SNAPSHOT OUTDIR DATE K [DRAWS=1000]
"""
import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE_SCRIPTS = ROOT.parent / 'otm-site-restyle' / 'scripts'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SITE_SCRIPTS))

SEED_BASE = 20261014
MRP_WEIGHT = 0.25
ELECTION_IND_SHARE = 7.27 / (7.27 + 7.75)
# (publication date, file in data/raw, fieldwork start, end).
MRP_SCHEDULE = [
    (date(2025, 12, 1), 'MRP_DEMOSAU_2025-12-01.csv', '2025-10-05', '2025-11-11'),
    (date(2026, 3, 20), 'MRP_DEMOSAU_2026-03-20.csv', '2026-01-13', '2026-03-03'),
    (date(2026, 5, 22), 'MRP_REDBRIDGE_2026-05-22.csv', '2026-04-29', '2026-05-14'),
    (date(2026, 7, 27), 'MRP_DEMOSAU_2026-07-27.csv', '2026-05-27', '2026-07-11'),
    (date(2026, 10, 12), 'MRP_DEMOSAU_2026-10-12.csv', '2026-08-04', '2026-09-19'),
    (date(2026, 12, 16), 'MRP_REDBRIDGE_2026-12-16.csv', '2026-11-16', '2026-12-03'),
    (date(2026, 12, 18), 'MRP_DEMOSAU_2026-12-18.csv', '2026-10-13', '2026-12-02'),
]
BACKCAST_DATES = [date(2025 + (m - 1) // 12, (m - 1) % 12 + 1, 1) for m in range(7, 7 + 18)]  # 1 Jul 2025 .. 1 Dec 2026
RELEASE_DATE = date(2026, 12, 19)


def mrp_for(d):
    from SRC.mrp import contemporaneous
    eligible = [entry for entry in MRP_SCHEDULE if entry[0] <= d]
    chosen = contemporaneous(eligible, lambda x: x[2:])
    if not chosen:
        return 0., None
    if len(chosen)==1:
        return MRP_WEIGHT, chosen[0][1]
    # The standard live file stores all eligible constituent releases, not pre-averaged raw shares.
    import csv
    path=ROOT/'data/raw/MRP_SEAT_PRIMARIES.csv'
    with path.open() as f:
        actual={row['release_date'] for row in csv.DictReader(f)}
    expected={entry[0].isoformat() for entry in chosen}
    if actual!=expected:
        raise ValueError(f'Live MRP blend does not match as-of schedule: {actual} vs {expected}')
    return MRP_WEIGHT, path.name


def targets_at(d, snapshot):
    from polling import records, aggregate, federal_forecast_targets
    polls = records(json.loads(Path(snapshot).read_text()))
    agg = aggregate(polls, d, federal=True)
    try:
        t, donors, _ = federal_forecast_targets(polls, agg)
    except ValueError:
        v = agg['values']
        t = {p: round(v[p], 2) for p in ('ALP', 'LNP', 'GRN')}
        t.update(ON=round(v['ONP'], 2), IND=round(v['RES'] * ELECTION_IND_SHARE, 2))
        t['OTH'] = round(100 - sum(t.values()), 2)
        donors = 0
    return t, agg['poll_count'], agg['latest_fieldwork'], donors


def inputs_at(d, snapshot):
    from SRC.poll_defaults import months_to_election
    t, n, latest, donors = targets_at(d, snapshot)
    weight, release = mrp_for(d)
    return {'date': d.isoformat(), 'targets': t, 'poll_count': n, 'latest_fieldwork': latest,
            'ind_split_donors': donors, 'horizon_months': months_to_election(d),
            'mrp_weight': weight, 'mrp_source_file': release}


def chunk(snapshot, outdir, d, k, draws=1000, workers=4, capture=True):
    import hashlib
    import os
    import subprocess
    import numpy as np
    os.chdir(ROOT)
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    from SRC import candidate_irv as irv
    from SRC.forecast_engine import run_forecast
    from SRC.forecast_params import load_forecast_params
    from SRC.loaders import (RAW_DIR, load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
                             load_partisan_vote_index, load_preference_matrices, load_seat_metadata)
    meta = inputs_at(d, snapshot)
    settings, source = load_forecast_params()
    if settings['MRP_WEIGHT'] != MRP_WEIGHT:
        raise SystemExit(f"FORECAST PARAMS MRP_WEIGHT is {settings['MRP_WEIGHT']}, release expects {MRP_WEIGHT}")
    settings.update(SIMULATIONS=draws, SEED=SEED_BASE + k, POLL_HORIZON_MONTHS=meta['horizon_months'],
                    MRP_WEIGHT=meta['mrp_weight'])
    if meta['mrp_source_file']:
        settings['MRP_SOURCE_FILE'] = meta['mrp_source_file']
        meta['mrp_sha256'] = hashlib.sha256((RAW_DIR / meta['mrp_source_file']).read_bytes()).hexdigest()
    seats, matrices, params = load_seat_metadata(), load_preference_matrices(), load_params()
    pvi, baseline, national = load_partisan_vote_index(params), load_baseline_results_by_seat(), load_baseline_primary_by_state()
    from SRC.irv import calibration_weights
    from federal_stage_output import Recorder
    recorder = Recorder(draws, len(seats), calibration_weights(seats), capture=capture)
    if capture:
        params['_record_stages'] = True
    start = time.perf_counter()
    r = run_forecast(seats, matrices, params, pvi, baseline, national, irv.load_candidate_irv_evidence(),
                     meta['targets'], settings, workers=workers, observe_count=recorder.observe)
    out = Path(outdir) / d.isoformat()
    out.mkdir(parents=True, exist_ok=True)
    w = r['winners']
    payload = recorder.fields()
    temporary = out / f'chunk{k}.tmp.npz'
    np.savez_compressed(temporary, winners=w.to_numpy().astype('U3'), divisions=np.array(w.columns),
                        counts=r['counts'].to_numpy(), parties=np.array(r['counts'].columns),
                        primaries=r['primaries'].to_numpy(), **payload)
    temporary.replace(out / f'chunk{k}.npz')
    elapsed = time.perf_counter() - start
    meta.update(chunk_draws=draws, seed_base=SEED_BASE, params_source=source,
                engine_commit=commit, capture=capture,
                national_forced_weighting='2025 formal votes',
                stage_codes=list(recorder.codes),
                snapshot_sha256=hashlib.sha256(Path(snapshot).read_bytes()).hexdigest(),
                fingerprint=r['manifest'].get('fingerprint'))
    (out / 'meta.json').write_text(json.dumps(meta, indent=1, default=str))
    (out / f'chunk{k}.json').write_text(json.dumps(dict(meta, seed=SEED_BASE + k, elapsed_seconds=elapsed), indent=1))
    print(d, 'chunk', k, draws, 'draws', round(elapsed, 1), 's', flush=True)


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'plan':
        for d in BACKCAST_DATES + [RELEASE_DATE]:
            m = inputs_at(d, sys.argv[2])
            print(d, f"h={m['horizon_months']:4.1f} polls={m['poll_count']:3d} donors={m['ind_split_donors']:2d} "
                     f"mrp={m['mrp_weight']:.2f} {m['mrp_source_file'] or '-':28s}",
                  ' '.join(f'{p} {v:5.2f}' for p, v in m['targets'].items()))
    elif cmd == 'chunk':
        chunk(sys.argv[2], sys.argv[3], date.fromisoformat(sys.argv[4]), int(sys.argv[5]),
              int(sys.argv[6]) if len(sys.argv) > 6 else 1000,
              capture='--without-stages' not in sys.argv[7:])
