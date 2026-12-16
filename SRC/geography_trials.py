"""Geography switches. Approved as defaults on 9 December 2026: Senate-adjusted One Nation geography and Greens
persistence 0.90 (set in load_params; the switches can turn them off for review). The education term stays an
opt-in trial, off by default.

All three pass Callum's rule that a model change needs support from at least two of Vic 2026, SA 2026 and federal 2025
(evidence: State Model/reports/residual_study_2026-12-08/, project doc claude/VIC2026_RESIDUAL_STUDY_2026-12-08.md).

- Greens persistence: Greens seat leans shrank toward the mean between elections. Slope of current on prior seat
  deviation: Vic 2026 0.91, SA 2026 0.86, federal 2022->25 0.84. On the 75/25 blended prior (9 Dec): Vic 0.90, federal 0.89-0.90, SA ~1.00 (2018 name-matched); default 0.90.
- Senate-adjusted One Nation geography: within each state, the 2025 House ON geography is replaced by the 2025
  Senate ON geography (factor = division Senate/House ON ratio, data/raw/ON_SENATE_ADJUSTMENT_2025.csv, built by
  tools/build_on_senate_adjustment.py). Removes House candidate-field effects: short fields inflated ON, strong
  independents suppressed it (Wannon 1.72, Page 1.54, Farrer 1.50; Kingsford Smith 0.57, Sydney 0.58). No fitted
  parameters. Seat ON RMSE improved in Vic 2026 (4.50 -> 2.78) and federal 2022->25 (1.92 -> 1.74); worse in SA 2026.
  Independent incumbents, explicit Established entries including legacy (OTM-019), and divisions held by a minor-party
  (OTH) member such as Kennedy, keep the House geography, because that candidate's suppression of the One Nation
  vote is expected to recur in 2028.
- One Nation education term: seats with more degree-holders had lower ON vote than prior ON geography implied.
  The trial replaces the logit geography slope ON_GEOGRAPHY_B with a smaller prior slope and subtracts a per-point
  bachelor-or-higher term on the logit scale. Settings depend on the prior: on the Senate-adjusted geography 0.6 and
  -0.01 per point (stacking education on the Senate prior without lowering the slope double-counts); on the House
  geography 0.4 and -0.02. On the Senate prior it improved Vic and SA standalone but not federal or the full
  Victorian model, so it remains a trial. The ON_GEOGRAPHY_B simulation spread does not apply while it is on.
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd

GRN_PERSISTENCE = 0.90
ON_EDU_SETTINGS = {False: (0.4, -0.02), True: (0.6, -0.01)}  # keyed by Senate adjustment on/off: (prior slope, per pp)

GRN_SESSION_KEY = 'trial_grn_persistence'
GRN_LABEL = f'Greens persistence {GRN_PERSISTENCE} (default on)'
GRN_HELP = ('Shrinks Greens seat leans to this share before calibration. Observed shrinkage: Vic 0.91, '
            'SA 0.86, federal 0.84. Approved default (9 Dec 2026); untick to use the full 2025 Greens lean.')
EDU_SESSION_KEY = 'trial_on_education'
EDU_LABEL = 'Trial: One Nation education term (review)'
EDU_HELP = ('One Nation geography = smaller 2025 lean slope minus a bachelor-or-higher term (ABS 2021, 2025 boundaries): '
            '0.6 and -0.01 per point with the Senate adjustment, 0.4 and -0.02 without. A trial setting, not an approved central method.')
SEN_SESSION_KEY = 'trial_on_senate_adjust'
SEN_LABEL = 'Senate-adjusted One Nation geography (default on)'
SEN_HELP = ('Replaces the 2025 House One Nation geography within each state with the 2025 Senate geography, removing '
            'House candidate-field effects. No fitted parameters. Approved default (9 Dec 2026); untick to use the House geography.')
SENATE_DATA = Path(__file__).resolve().parents[1] / 'data' / 'raw' / 'ON_SENATE_ADJUSTMENT_2025.csv'

DATA = Path(__file__).resolve().parents[1] / 'data' / 'raw' / 'DIVISION_BACHELOR_PLUS.csv'


@lru_cache(maxsize=1)
def bachelor_deviation_by_key():
    """Bachelor-or-higher % minus the mean over divisions, keyed by division_key."""
    from .loaders import division_key
    t = pd.read_csv(DATA)
    t['key'] = t['Division'].map(division_key)
    mean = t['bachelor_plus_pct'].mean()
    return dict(zip(t['key'], t['bachelor_plus_pct'] - mean))


@lru_cache(maxsize=1)
def senate_factor_by_key():
    from .loaders import division_key
    t = pd.read_csv(SENATE_DATA)
    return dict(zip(t['Division'].map(division_key), t['factor']))


def with_trials(params, grn=True, edu=False, sen=True):
    """Return params with each switch set explicitly (defaults: Greens persistence and Senate adjustment on,
    education off); never mutates the input."""
    out = dict(params)
    out['on_senate_adjust'] = bool(sen)
    out['grn_pvi_persistence'] = GRN_PERSISTENCE if grn else 1.0
    out['on_edu_trial'] = bool(edu)
    return out
