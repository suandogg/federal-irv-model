"""Fit a conditional multinomial transfer prior across incomplete fields."""
import numpy as np


def fit_prior(observations, parties, old_prior, pseudoseats=.5):
    """Each observation supplies a distribution over a known continuing field."""
    old = np.array([max(old_prior.get(p, 0), 1e-6) for p in parties])
    old /= old.sum()
    if not observations:
        return dict(zip(parties, old))
    masks = np.array([[p in row for p in parties] for row in observations])
    target = np.array([[row.get(p, 0) for p in parties] for row in observations])
    target /= target.sum(axis=1, keepdims=True)
    masks, inverse = np.unique(masks, axis=0, return_inverse=True)
    counts = np.bincount(inverse)
    observed = target.sum(axis=0) + pseudoseats * old
    x = np.log(old)
    for _ in range(80):
        exponent = np.exp(x - max(x))
        predicted = masks * exponent
        predicted /= predicted.sum(axis=1, keepdims=True)
        full = exponent / exponent.sum()
        expected = counts @ predicted + pseudoseats * full
        gradient = (expected - observed)[:-1]
        if max(abs(gradient)) < 1e-10:
            break
        curvature = np.diag(expected) - predicted.T @ (counts[:, None] * predicted)
        curvature -= pseudoseats * np.outer(full, full)
        update = np.linalg.solve(curvature[:-1, :-1], gradient)
        # Bound the Newton step in rarely supported directions.
        x[:-1] -= update / max(1, max(abs(update)))
    fitted = np.exp(x - max(x))
    fitted /= fitted.sum()
    return dict(zip(parties, fitted))
