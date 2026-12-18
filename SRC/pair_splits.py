"""Legacy uniform split diagnostic (18 Dec 2026).
Production testing counts use seat_pair_shifts; this module is only active
when explicit origin_pair_splits are passed. An empty list is the replay gate.
The raw CSV retains the two historical national decisions, not runtime overrides.
"""
import csv
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "data" / "raw" / "ORIGIN_PAIR_SPLITS.csv"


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
    return ()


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
