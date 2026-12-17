"""Resume a local release queue after verifying the 1,000-draw recording gate."""
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from federal_runs import BACKCAST_DATES, RELEASE_DATE, ROOT


def main(report):
    original_root = report / ("out_v1" if (report / "out_v1").exists() else "out")
    parity = {}
    for variant in ('baseline', 'recorded'):
        directory = report / f'parity-{variant}' / RELEASE_DATE.isoformat()
        parity[variant] = directory
    with np.load(parity['baseline'] / 'chunk0.npz', allow_pickle=True) as baseline, \
            np.load(parity['recorded'] / 'chunk0.npz', allow_pickle=True) as recorded, \
            np.load(original_root / RELEASE_DATE.isoformat() / 'chunk0.npz', allow_pickle=True) as original:
        for field in ('winners', 'counts', 'primaries', 'runners_up', 'divisions', 'parties'):
            np.testing.assert_array_equal(baseline[field], recorded[field], err_msg=field)
            if field == 'primaries':
                # The prior candidate ran on a different machine. Keep byte-exact
                # equality for the two same-machine gate runs above.
                archived_primary_delta = float(np.max(abs(original[field] - recorded[field])))
                np.testing.assert_allclose(original[field], recorded[field], rtol=0, atol=1e-12)
            elif field in original:
                np.testing.assert_array_equal(original[field], recorded[field], err_msg=f'archived {field}')
        assert recorded['counts'].shape == (1000, 6)
        for stage in (2, 3, 4):
            shares = recorded[f'stage{stage}_shares']
            np.testing.assert_allclose(shares.astype(float).sum(axis=2), 1, atol=.001)
    times = {key: json.loads((path / 'chunk0.json').read_text())['elapsed_seconds']
             for key, path in parity.items()}
    (report / 'stage-parity.json').write_text(json.dumps(dict(
        matched_draws=1000, archived_max_primary_delta_pp=archived_primary_delta, **times,
        overhead_pct=(times['recorded'] / times['baseline'] - 1) * 100), indent=2) + '\n')
    previous, output = report / 'out_v1', report / 'out'
    if not previous.exists():
        output.rename(previous)
    snapshot = report / 'poll-snapshot.json'
    for day in [RELEASE_DATE, *BACKCAST_DATES]:
        for k in range(10 if day == RELEASE_DATE else 4):
            folder = output / day.isoformat()
            if (folder / f'chunk{k}.npz').exists() and (folder / f'chunk{k}.json').exists():
                continue
            subprocess.run([sys.executable, str(ROOT / 'tools/federal_runs.py'), 'chunk',
                            str(snapshot), str(output), day.isoformat(), str(k), '1000'],
                           check=True, env=dict(os.environ, PYTHONHASHSEED='0', OPENBLAS_NUM_THREADS='1'))


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
