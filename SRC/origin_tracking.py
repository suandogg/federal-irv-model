"""Candidate-identity parcels and partially pooled conditional transfer routes."""
from collections import defaultdict
from csv import DictReader
from functools import lru_cache
from math import exp
from pathlib import Path

import numpy as np


# OTM-034 modifies forecast whole-pile centres geographically, after balancing.
# Exact historical anchors retain their observed aggregate totals.
POST_BALANCE_PAIRS = frozenset({('LNP','ALP','ON'), ('ALP','LNP','ON'), ('GRN','LNP','ON')})

PRIOR_COUNTS = {"direct": 4, "endpoint": 8, "latent": 12}
ROOT = Path(__file__).resolve().parents[1]


def category(entity):
    return entity.partition(":")[0]


@lru_cache(maxsize=1)
def load_routes():
    path = ROOT / "data/derived/ORIGIN_ROUTES.csv"
    if not path.exists():
        return {}
    routes = {}
    with path.open() as stream:
        for row in DictReader(stream):
            key = row["holder"], row["origin"], row["field"]
            weights = {party: float(row[party]) for party in row["field"].split("+")}
            routes[key] = weights, row["status"], int(row["observations"])
    return routes


def choose_route(holder, origin, field, models, own):
    # Coalition votes leaving the Coalition for a field with One Nation and no Coalition candidate follow
    # COALITION_ON_FLOWS only. The F9 route "SELF, LNP, ALP+ON" is the 2025 Hunter Nationals endpoint, which
    # already informs the Nationals centre there; as a route it was also blended into Liberal votes (10 Dec 2026).
    if own and category(origin) == "LNP" and "ON" in field.split("+") and "LNP" not in field.split("+"):
        return None
    if own:
        direct = models.get(("SELF", origin, field))
        if direct is not None:
            return direct
    route = models.get((holder, origin, field))
    if route is not None:
        return route
    return models.get(("*", origin, field))


def distribution(base, categories, holder, origin, field, models, own, shocks=None, widths=None, *, pair_shifts=(), legacy_splits=()):
    from .pair_splits import apply_route
    from .seat_pair_shifts import shift
    route = apply_route(choose_route(holder, origin, field, models, own), origin, field, legacy_splits)
    if not route:
        return shift(base, categories, origin, pair_shifts), "holder_prior", 0
    shares, status, observations = route
    weight = observations / (observations + PRIOR_COUNTS[status])
    by_category = defaultdict(float)
    counts = defaultdict(int)
    for party, share in zip(categories, base):
        by_category[party] += share
        counts[party] += 1
    weights = []
    for party, baseline in zip(categories, base):
        within = baseline / by_category[party] if by_category[party] else 1 / counts[party]
        probability = (1 - weight) * baseline + weight * shares.get(party, 0) * within
        if shocks and status != "direct":
            # Common origin/destination shock with wider uncertainty for inferred routes.
            width = (widths or {"latent":.25,"endpoint":.12})[status]
            probability *= exp(width * shocks.get(origin, {}).get(party, 0))
        weights.append(probability)
    total = sum(weights)
    return shift([value / total for value in weights], categories, origin, pair_shifts), status, observations


def balance(proposals, row_totals, column_totals):
    """Allocate latent cells while satisfying observed origin and recipient totals."""
    rows = np.asarray(row_totals, dtype=float)
    cols = np.asarray(column_totals, dtype=float)
    table = np.maximum(np.asarray(proposals, dtype=float), 1e-10)
    for _ in range(120):
        table *= (rows / table.sum(axis=1))[:, None]
        col_sum = table.sum(axis=0)
        table *= np.divide(cols, col_sum, out=np.zeros_like(cols), where=col_sum > 0)
        if np.max(np.abs(table.sum(axis=1) - rows)) <= 1e-10 * rows.sum():
            return table
    # Guarantees exact feasible margins in ill-conditioned sparse tables.
    return np.outer(rows, cols) / rows.sum()


def move_parcels(parcels, holder, recipients, holder_weights, models, *, anchor=False, constrain_total=False,
                 shocks=None, trace=False, widths=None, pair_shifts=(), legacy_splits=()):
    origins, masses = zip(*parcels.pop(holder).items())
    categories = tuple(map(category, recipients))
    field = "+".join(sorted(set(categories)))
    base = [holder_weights.get(entity, 0.0) for entity in recipients]
    post_shifts = tuple(row for row in pair_shifts if row[:3] in POST_BALANCE_PAIRS)
    normal_shifts = tuple(row for row in pair_shifts if row[:3] not in POST_BALANCE_PAIRS) if post_shifts else pair_shifts
    proposed = [
        distribution(base, categories, category(holder), category(origin), field, models, origin == holder, shocks, widths,
                     pair_shifts=normal_shifts, legacy_splits=legacy_splits)
        for origin in origins
    ]
    # A forecast whole-pile target also constrains parcel totals, but only
    # historical anchors should be labelled as observed in the trace.
    if anchor or constrain_total:
        total = sum(masses)
        amounts = balance([weights for weights, _, _ in proposed], masses, [p * total for p in base])
    else:
        amounts = [[mass * p for p in weights] for mass, (weights, _, _) in zip(masses, proposed)]
    if post_shifts and not anchor:
        from .seat_pair_shifts import shift
        amounts = [shift(allocation, categories, category(origin), post_shifts)
                   for origin, allocation in zip(origins, amounts)]
    details = []
    transferred = defaultdict(float)
    for origin, allocation, (_, status, observations) in zip(origins, amounts, proposed):
        for recipient, mass in zip(recipients, allocation):
            if mass <= 0:
                continue
            pile = parcels[recipient]
            pile[origin] = pile.get(origin, 0.0) + mass
            transferred[recipient] += mass
            if trace:
                details.append(dict(holder=holder, origin=origin, recipient=recipient,
                                    mass=float(mass), identification=status, observations=observations,
                                    observed_aggregate=anchor))
    return transferred, details
