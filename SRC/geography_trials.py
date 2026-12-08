"""Opt-in geography trials (8 December 2026). Off by default: without them every caller keeps the current method exactly.

Both pass Callum's rule that a model change needs support from at least two of Vic 2026, SA 2026 and federal 2025
(evidence: State Model/reports/residual_study_2026-12-08/, project doc claude/VIC2026_RESIDUAL_STUDY_2026-12-08.md).

- Greens persistence: Greens seat leans shrank toward the mean between elections. Slope of current on prior seat
  deviation: Vic 2026 0.91, SA 2026 0.86, federal 2022->25 0.84. The trial multiplies the Greens PVI by 0.88.
- One Nation education term: seats with more degree-holders had lower ON vote than prior ON geography implied
  (Vic, SA and federal 2022->25 all agree). The trial replaces the logit geography slope ON_GEOGRAPHY_B with the
  common setting 0.4 and subtracts 0.02 x (bachelor-or-higher % minus its division mean) on the logit scale.
  The ON_GEOGRAPHY_B simulation spread does not apply while the trial is on.
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd

GRN_PERSISTENCE = 0.88
ON_EDU_PRIOR_SLOPE = 0.4
ON_EDU_SLOPE_PER_PP = -0.02

GRN_SESSION_KEY = 'trial_grn_persistence'
GRN_LABEL = f'Trial: Greens persistence {GRN_PERSISTENCE} (review)'
GRN_HELP = ('Shrinks Greens seat leans to this share before calibration. Observed shrinkage: Vic 0.91, '
            'SA 0.86, federal 0.84. A trial setting, not an approved central method.')
EDU_SESSION_KEY = 'trial_on_education'
EDU_LABEL = 'Trial: One Nation education term (review)'
EDU_HELP = ('One Nation geography = 0.4 x 2025 logit lean - 0.02 x bachelor-or-higher % (ABS 2021, 2025 boundaries). '
            'Common setting fitted across Vic 2026, SA 2026 and federal 2022-25. A trial setting, not an approved central method.')

DATA = Path(__file__).resolve().parents[1] / 'data' / 'raw' / 'DIVISION_BACHELOR_PLUS.csv'


@lru_cache(maxsize=1)
def bachelor_deviation_by_key():
    """Bachelor-or-higher % minus the mean over divisions, keyed by division_key."""
    from .loaders import division_key
    t = pd.read_csv(DATA)
    t['key'] = t['Division'].map(division_key)
    mean = t['bachelor_plus_pct'].mean()
    return dict(zip(t['key'], t['bachelor_plus_pct'] - mean))


def with_trials(params, grn=False, edu=False):
    """Return params carrying the enabled trials; never mutates the input."""
    if not grn and not edu:
        return params
    out = dict(params)
    if grn:
        out['grn_pvi_persistence'] = GRN_PERSISTENCE
    if edu:
        out['on_edu_trial'] = True
    return out
