"""Versioned federal uncertainty inputs shared by the native and browser counts."""
from functools import lru_cache
import json

import numpy as np

from .constants import PARTIES
from .loaders import RAW_DIR


@lru_cache(maxsize=None)
def profile(filename):
    with (RAW_DIR / filename).open() as stream:
        return json.load(stream)


@lru_cache(maxsize=1)
def national_factor():
    return np.linalg.cholesky(profile("NATIONAL_ERROR_MODEL.json")["correlation"])


def national_draw(centre, settings, noise):
    model = profile("NATIONAL_ERROR_MODEL.json")
    months = settings["POLL_HORIZON_MONTHS"]
    widths = []
    for i, party in enumerate(PARTIES):
        fitted = model["widths"][party]
        control = settings[f"NATIONAL_SD_{party}_PP"]
        baseline = fitted["day_pp"]
        if party == "ON":
            high_support_weight = float(np.clip((centre[i] - 10) / 10, 0, 1))
            baseline = max(baseline, high_support_weight*model["on_high_support_day_sd_floor_pp"])
        width = np.sqrt(baseline**2 + fitted["variance_per_year"]*months/12)
        widths.append(width*control/fitted["day_pp"])
    active = centre > 0
    relative = (national_factor() @ noise) * np.asarray(widths) / np.maximum(centre, 3)
    logits = np.log(centre[active]) + relative[active]
    probabilities = np.exp(logits - logits.max())
    output = np.zeros_like(centre)
    output[active] = 100*probabilities/probabilities.sum()
    return output
