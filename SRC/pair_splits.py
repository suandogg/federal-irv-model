"""Origin pair splits (OTM-030, OTM-031; 18 Dec 2026).

A row says: when ballots whose first preference was `origin` divide between `party_a` and `party_b` while both
continue, `party_a` receives `share_a` of the pair. Applied to the origin's own exclusion step and to origin-tracked
parcels with any holder, in the real count and every forced count. The pair's combined mass and all other recipients
are unchanged. Uniform across seats: it overrides seat-specific rows for that choice, including 2025 seat-exact AEC
rows (pre-surge).

`params["origin_pair_splits"]` (list of (origin, a, b, share) tuples) replaces the file's rows for a run; this is the
hook for session-only preference sliders. An empty list disables all splits.
"""
import csv
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "data" / "raw" / "ORIGIN_PAIR_SPLITS.csv"
_ACTIVE = None  # set per seat count by candidate_irv; None means the file's rows


@lru_cache(maxsize=1)
def load_splits(path=PATH):
    if not Path(path).exists():
        return ()
    rows = []
    with open(path, newline="") as stream:
        for row in csv.DictReader(stream):
            share = float(row["share_a"])
            if not 0 <= share <= 1 or row["party_a"] == row["party_b"]:
                raise ValueError(f"Invalid origin pair split: {row}")
            rows.append((row["origin"], row["party_a"], row["party_b"], share))
    return tuple(rows)


def active(params=None):
    if params is not None and "origin_pair_splits" in params:
        return tuple(tuple(r) for r in params["origin_pair_splits"])
    return load_splits()


def set_active(splits):
    global _ACTIVE
    _ACTIVE = tuple(splits) if splits is not None else None


def current():
    return load_splits() if _ACTIVE is None else _ACTIVE


def rescale(weights, a, b, share):
    """Set weights[a]/(weights[a]+weights[b]) = share, keeping the pair's mass and other recipients."""
    total = weights.get(a, 0.0) + weights.get(b, 0.0)
    if total <= 0:
        return weights
    out = dict(weights)
    out[a] = total * share
    out[b] = total * (1 - share)
    return out


def apply_step(weights, origin, alive, splits):
    """Category weights for `origin`'s own exclusion, with `alive` the continuing categories."""
    alive = {p.upper() for p in alive}
    for row_origin, a, b, share in splits:
        if row_origin == str(origin).upper() and a in alive and b in alive:
            weights = rescale(weights, a, b, share)
    return weights


def apply_route(route, origin, field, splits):
    """Origin-tracking route for `origin` parcels moving into `field` (categories joined by '+')."""
    parts = set(field.split("+"))
    for row_origin, a, b, share in splits:
        if row_origin != origin or a not in parts or b not in parts:
            continue
        if parts == {a, b}:
            route = ({a: share, b: 1 - share}, "direct", 10**6)
        elif route:
            shares, status, observations = route
            route = (rescale(shares, a, b, share), status, observations)
    return route
