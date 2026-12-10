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


def national_tail(noise,df,rng):
    if df:
        return noise*np.sqrt((df-2)/rng.chisquare(df))
    return noise


def national_draw(centre, settings, noise):
    model = profile("NATIONAL_ERROR_MODEL.json")
    months = settings["POLL_HORIZON_MONTHS"]
    widths = []
    for i, party in enumerate(PARTIES):
        fitted = model["widths"][party]
        control = settings[f"NATIONAL_SD_{party}_PP"]
        # Election-day polling error added in quadrature (Vic 2026 audit, 10 Dec 2026): the fitted day width
        # under-covers recent federal final-poll misses on the ALP-LNP gap (2019 +5.4, 2022 +2.7, 2025 -5.0).
        baseline = np.hypot(fitted["day_pp"], model.get("election_day_extra_pp", {}).get(party, 0.0))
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


def geography_shock(seats, settings, regional, local, rng, model=None):
    """Preserve local support via the caller's balancing while using fitted primary shocks."""
    model = model or profile("GEOGRAPHY_ERROR_MODEL.json")
    states = seats.state.tolist()
    classes = seats.classification.fillna("Unknown").tolist()
    state_width = np.array([model["state_pp"][p] for p in PARTIES])
    group_width = np.array([model["group_pp"][p] for p in PARTIES])
    state_factor = settings["REGION_PRIMARY_SD_PP"]/.75
    seat_factor = settings["SEAT_PRIMARY_SD_PP"]/1.5
    state = np.array([regional[s] for s in states]) * state_width * state_factor
    group = {cell:rng.normal(size=len(PARTIES)) for cell in sorted(set(zip(states,classes)))}
    state += np.array([group[cell] for cell in zip(states,classes)])*group_width*seat_factor
    df = np.array([model["df"][p] for p in PARTIES])
    active_t = df>0
    if active_t.any():
        local[:,active_t] *= np.sqrt(
            (df[active_t]-2)/rng.chisquare(df[active_t],size=(len(seats),sum(active_t))))
    if "_uncertainty_status" in seats:
        statuses = seats["_uncertainty_status"].tolist()
    else:
        holders = seats["held_by"].tolist() if "held_by" in seats else [""]*len(seats)
        retiring = seats["retiring"].tolist() if "retiring" in seats else [""]*len(seats)
        statuses = [tuple("incumbent" if p == holder and str(flag).lower() != "yes" else "change"
                          for p in PARTIES) for holder,flag in zip(holders,retiring)]
    width = np.array([
        [model["seat_strata"].get(f"{p}|{cls}|{status}",{}).get("sd_pp",model["seat_pp"][p])
         for p,status in zip(PARTIES,strata)] for cls,strata in zip(classes,statuses)])
    state *= settings.get("EMPIRICAL_CORRELATED_SPREAD_FACTOR",1)
    width = np.sqrt(np.maximum(width**2-group_width**2,.01))
    return (state+local*width*seat_factor*settings.get("EMPIRICAL_SEAT_SPREAD_FACTOR",1))/100

def independent_wave(base, classes, ranks, shock, class_weights):
    """Tilt established IND seats together while preserving candidate support."""
    ind = PARTIES.index("IND")
    gate = np.clip(base[:,ind]/.15,0,1)
    load = gate * np.asarray(ranks) * np.asarray([class_weights.get(c,.75) for c in classes])
    result = np.zeros_like(base)
    result[:,ind] = shock * load / 100
    return result
