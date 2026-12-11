"""Central House count. Targets in percent, national and final shares in fractions."""
import math
from functools import lru_cache
from .constants import PARTIES
from .candidate_irv import run_candidate_irv_for_seat
from .irv import apply_statewide_primary_adjustment, calibration_weights


@lru_cache(1)
def inputs():
    from . import loaders as l
    from .forecast_params import load_forecast_params
    from .candidate_irv import load_candidate_irv_evidence
    from .origin_tracking import load_routes
    params = l.load_params()
    settings, _ = load_forecast_params()
    params.update(origin_tracking=bool(settings['ORIGIN_TRACKING']),
                  on_geography_b=settings['ON_GEOGRAPHY_B'], _origin_trace=False, _capture_three=True)
    evidence = load_candidate_irv_evidence()
    evidence['origin_routes'] = load_routes()
    return (l.load_seat_metadata(), l.load_preference_matrices(), params,
            l.load_partisan_vote_index(params), l.load_baseline_results_by_seat(),
            l.load_baseline_primary_by_state(), evidence)


def calculate(payload):
    values = payload.get('targets', {})
    if payload.get('draws', 0) != 0 or not isinstance(values, dict) or set(values) != set(PARTIES):
        raise ValueError('Expected six central-count targets')
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values.values()) or abs(math.fsum(values.values()) - 100) > 1e-12:
        raise ValueError('Invalid primary shares')
    targets = {p: float(values[p]) for p in PARTIES}
    seats, matrices, params, pvi, baseline, state, evidence = inputs()
    adjusted = apply_statewide_primary_adjustment(seats, targets, pvi, params, baseline, state)
    weights = calibration_weights(adjusted)
    rows = []
    for _, seat in adjusted.iterrows():
        key = seat['division_key']
        r, _ = run_candidate_irv_for_seat(seat, matrices[key], params, evidence)
        rows.append(dict(division=seat['division'], division_key=key, state=seat['state'],
                         held_by=seat['held_by'], winner=r['winner'], runner_up=r['runner_up'],
                         winner_candidate=r['winner_candidate'], runner_up_candidate=r['runner_up_candidate'],
                         exclusion_order=r['candidate_elimination_order'].split('>'),
                         winner_pct=float(r['winner_pct']), three=r.get('three'),
                         alp_lnp=float(r['ALP_2PP']), alp_on=float(r['ALP_ON_2CP']),
                         **{p: float(r[p+'_primary']) for p in PARTIES}))
    national = {k: math.fsum(float(w)*row[k] for w,row in zip(weights, rows, strict=True))
                for k in ('alp_lnp','alp_on')}
    return dict(central=rows, national=national, targets=targets, draws=0)
