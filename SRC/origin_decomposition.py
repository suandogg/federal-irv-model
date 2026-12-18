"""Where each party's ballots end up in the forced national counts (diagnostic; 18 Dec 2026).

`central_with_decomposition` runs the candidate-level central count while recording, for the forced Labor v Coalition
and Labor v One Nation counts in every seat, the final holder of each first-preference origin's ballots (origin-tracked
parcels). National figures use the same seat weights as the release's forced 2PPs (`calibration_weights`, 2025 formal
votes). The engine's own results are unchanged: the recorder wraps two functions for the duration of the call and
restores them. Not thread-safe; for the single-user testing app and offline diagnostics.
"""
from collections import defaultdict
from contextlib import contextmanager

PAIRS = (("ALP", "LNP"), ("ALP", "ON"))


@contextmanager
def _recording(store):
    from . import candidate_irv as ci
    forced, seat = ci._forced_share, ci.run_candidate_irv_for_seat
    current = {}

    def forced_wrap(keep, start, exclude):
        out = forced(keep, start, exclude)
        if tuple(keep) in PAIRS:
            store[(current["key"], tuple(keep))] = {e: dict(p) for e, p in start[2].items()}
        return out

    def seat_wrap(row, *args, **kwargs):
        current["key"] = row.get("division_key", row["division"])
        return seat(row, *args, **kwargs)

    ci._forced_share, ci.run_candidate_irv_for_seat = forced_wrap, seat_wrap
    try:
        yield
    finally:
        ci._forced_share, ci.run_candidate_irv_for_seat = forced, seat


def central_with_decomposition(adjusted, matrices, params, evidence, apply_calibration=True):
    """Return (seat results, trace, summary). summary[pair] = {'ALP': national %, 'flows': {origin: % to ALP},
    'origin_share': {origin: % of national vote}}; summary['ALP_to'] = Labor exclusions into Coalition+One Nation."""
    from .candidate_irv import _entity_category as cat, run_candidate_irv_all
    from .irv import calibration_weights
    store = {}
    with _recording(store):
        results, trace = run_candidate_irv_all(adjusted, matrices, params, evidence, apply_calibration)
    weights = calibration_weights(adjusted)
    keys = adjusted.division_key.tolist()
    wt = dict(zip(keys, weights / weights.sum()))
    summary = {}
    for pair in PAIRS:
        total, to_alp = defaultdict(float), defaultdict(float)
        for key in keys:
            piles = store.get((key, pair))
            if not piles:
                continue
            mass = sum(sum(p.values()) for p in piles.values())
            for holder, pile in piles.items():
                for origin, votes in pile.items():
                    share = wt[key] * votes / mass
                    total[cat(origin)] += share
                    if cat(holder) == "ALP":
                        to_alp[cat(origin)] += share
        summary[pair] = {"ALP": 100 * sum(to_alp.values()),
                         "flows": {o: 100 * to_alp[o] / total[o] for o in total if total[o] > 0},
                         "origin_share": {o: 100 * total[o] for o in total}}
    # Labor excluded with only the Coalition and One Nation continuing (real counts; step level).
    rows = trace[(trace.eliminated == "ALP") & (trace.alive_after == "LNP+ON")] if len(trace) else trace
    if len(rows):
        mass = (rows.transfer * (rows.LNP_flow + rows.ON_flow)).sum()
        summary["ALP_to"] = {"LNP": 100 * (rows.transfer * rows.LNP_flow).sum() / mass, "seats": rows.division.nunique()}
    return results, trace, summary
