"""Preferences page: session-only preference sliders on the central count (18 Dec 2026).

Each slider calibrates a national end-to-end origin share by shifting the current seat pattern. Sliders start at the model's current national value.
An unticked slider applies nothing, so the model keeps its saved splits (OTM-030/031) and its seat-by-seat flows.
Nothing here writes to the Sheet or the committed CSV.
"""
import pandas as pd
import streamlit as st

from SRC.constants import PARTIES, DEFAULT_ALP_LOW_BASE_TAPER
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.forecast_params import load_forecast_params
from SRC.geography_trials import GRN_SESSION_KEY, EDU_SESSION_KEY, SEN_SESSION_KEY, with_trials
from SRC.irv import apply_statewide_primary_adjustment
from SRC.loaders import (load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
                         load_partisan_vote_index, load_preference_matrices, load_seat_metadata)
from SRC.low_base_taper import SESSION_KEY as TAPER_KEY, with_taper
from SRC.mrp_toggle import session_weight, with_mrp_params
from SRC.origin_decomposition import central_with_decomposition, ALL_PAIRS
from SRC.seat_pair_shifts import input_signature, slider_calibration
from SRC.pair_splits import load_splits
from SRC.poll_defaults import default_primaries
from SRC.senate_scenario import DEFAULT_HOUSE_PRIMARY

NAMES = {"ALP": "Labor", "LNP": "Coalition", "GRN": "Greens", "ON": "One Nation", "IND": "Independents", "OTH": "Others"}
VOTERS = {"ALP": "Labor", "LNP": "Coalition", "GRN": "Greens", "ON": "One Nation", "IND": "Independent", "OTH": "Other"}
# (origin, party_a, party_b, how the model's current national value is read)
SLIDERS = [
    ("ON", "LNP", "ALP", ("ALP", "LNP"), "ON", True),
    ("LNP", "ON", "ALP", ("ALP", "ON"), "LNP", True),
    ("GRN", "ALP", "LNP", ("ALP", "LNP"), "GRN", False),
    ("GRN", "ALP", "ON", ("ALP", "ON"), "GRN", False),
    ("ALP", "LNP", "ON", ("LNP", "ON"), "ALP", False),
    ("IND", "ALP", "LNP", ("ALP", "LNP"), "IND", False),
    ("OTH", "ALP", "LNP", ("ALP", "LNP"), "OTH", False),
]


@st.cache_data(show_spinner="Loading model inputs")
def inputs(signature):
    seats = load_seat_metadata()
    params = load_params()
    return (seats, load_preference_matrices(), params, load_partisan_vote_index(params),
            load_baseline_results_by_seat(), load_baseline_primary_by_state(), load_candidate_irv_evidence())


@st.cache_data(show_spinner="Running the central count (about half a minute)")
def central(target_items, taper, grn, edu, sen, mrp_weight, splits, signature):
    seats, matrices, params, pvi, baseline_results, baseline_primary, evidence = inputs(signature)
    params = with_taper(params, taper, baseline_primary)
    params = with_trials(params, grn, edu, sen)
    params = with_mrp_params(params, mrp_weight, load_forecast_params()[0])
    adjusted = apply_statewide_primary_adjustment(seats, dict(target_items), pvi, params=params,
                                                  baseline_results_by_seat=baseline_results,
                                                  baseline_primary_by_state=baseline_primary)
    if splits:
        params, checks = slider_calibration(adjusted, matrices, params, evidence, splits)
    else:
        checks = []
    results, _, summary = central_with_decomposition(adjusted, matrices, params, evidence, pairs=ALL_PAIRS)
    return {"max_residual_pp": max((100*abs(r["after"]-r["target"]) for r in checks),default=0), "counts": results.winner.value_counts().reindex(PARTIES, fill_value=0).astype(int).to_dict(),
            "winners": dict(zip(results.division, results.winner)),
            "summary": {("+".join(k) if isinstance(k, tuple) else k): v for k, v in summary.items()}}


def model_value(summary, pair, origin, complement):
    if pair is None:
        alp = summary.get("ALP_to")
        return alp["LNP"] if alp else None
    flows = summary["+".join(pair)]["flows"]
    if origin not in flows:
        return None
    return 100 - flows[origin] if complement else flows[origin]


st.title("Preferences")
st.caption("Move a preference split and rerun the central count. Session only: saved settings and the Sheet are unchanged.")

opening, as_of = default_primaries(DEFAULT_HOUSE_PRIMARY)
targets = {}
for col, party in zip(st.columns(len(PARTIES)), PARTIES):
    targets[party] = col.number_input(party, 0.0, 100.0, float(st.session_state.get(f"primary_{party}", opening[party])),
                                      1.0, format="%.2f", key=f"primary_{party}")
if as_of:
    st.caption(f"Opening primaries: POLL AGGREGATE as of {as_of}.")

toggles = (bool(st.session_state.get(TAPER_KEY, DEFAULT_ALP_LOW_BASE_TAPER)), bool(st.session_state.get(GRN_SESSION_KEY, True)),
           bool(st.session_state.get(EDU_SESSION_KEY)), bool(st.session_state.get(SEN_SESSION_KEY, True)),
           session_weight(st.session_state, load_forecast_params()[0]))
target_items = tuple(sorted(targets.items()))
signature = (input_signature(), repr(st.session_state.get("_current_sync_status", {})))
model = central(target_items, *toggles, None, signature)

st.subheader("Preference splits")
st.caption("Tick a row to override it. Each slider starts at the model's current national value: the share of that "
           "party's voters who end up with the first party when the choice is between the two.")
saved = {(o, a, b): s for o, a, b, s in load_splits()}
chosen = []
for origin, a, b, pair, read, complement in SLIDERS:
    value = model_value(model["summary"], pair, origin, complement)
    left, right = st.columns([1, 3])
    label = f"{VOTERS[origin]} voters: {NAMES[a]} over {NAMES[b]}"
    note = f"Model: {value:.1f}%" if value is not None else "Model: not used at this count"
    if (origin, a, b) in saved:
        note += f" · national target {100 * saved[(origin, a, b)]:.2f}%"
    on = left.checkbox("Override", key=f"pref_on_{origin}_{a}_{b}")
    start = round(2 * (value if value is not None else 50.0)) / 2
    share = right.slider(f"{label} ({note})", 0.0, 100.0, float(start), 0.5,
                         key=f"pref_{origin}_{a}_{b}", disabled=not on)
    if on:
        chosen.append((origin, a, b, share / 100))

if st.button("Reset to model"):
    for origin, a, b, *_ in SLIDERS:
        st.session_state.pop(f"pref_on_{origin}_{a}_{b}", None)
        st.session_state.pop(f"pref_{origin}_{a}_{b}", None)
    st.rerun()

if chosen:
    splits = tuple(chosen)
else:
    splits = None

if st.button("Run central count", type="primary", disabled=not chosen):
    st.session_state["pref_result"] = (target_items, toggles, splits, signature, central(target_items, *toggles, splits, signature))

saved_run = st.session_state.get("pref_result")
scenario = saved_run[4] if saved_run and saved_run[:4] == (target_items, toggles, splits, signature) else None
if chosen and scenario is None:
    st.info("Press Run central count to see the effect.")

st.subheader("Seats")
seat_rows = {"Model": model["counts"]}
if scenario:
    seat_rows["Scenario"] = scenario["counts"]
    seat_rows["Change"] = {p: scenario["counts"][p] - model["counts"][p] for p in PARTIES}
st.dataframe(pd.DataFrame(seat_rows).T.rename(columns=NAMES), width="stretch")
if scenario:
    if scenario["max_residual_pp"] > .25:
        st.warning(f"Some seat targets cannot be reached within 0.25 pp; largest residual {scenario['max_residual_pp']:.2f} pp.")
    st.write("Achieved national splits: " + "; ".join(f"{VOTERS[o]} → {NAMES[a]}: {model_value(scenario['summary'], pair, o, complement):.2f}%" for o,a,b,pair,_,complement in SLIDERS if any((o,a,b)==r[:3] for r in chosen)))
    moved = [(d, model["winners"][d], w) for d, w in sorted(scenario["winners"].items()) if model["winners"][d] != w]
    st.write("Seats changing: " + ("; ".join(f"{d} ({NAMES[x]} → {NAMES[y]})" for d, x, y in moved) if moved else "none"))

st.subheader("Labor's national two-party figures")
runs = [("Model", model)] + ([("Scenario", scenario)] if scenario else [])
st.dataframe(pd.DataFrame({name: {"v Coalition": r["summary"]["ALP+LNP"]["ALP"], "v One Nation": r["summary"]["ALP+ON"]["ALP"]}
                           for name, r in runs}).T.round(2), width="stretch")
st.caption("Forced counts in every seat, weighted by 2025 formal votes.")

st.subheader("Where each party's voters end up")
for pair, title in ((("ALP+LNP"), "Labor v Coalition: % reaching Labor"), (("ALP+ON"), "Labor v One Nation: % reaching Labor")):
    table = {name: {VOTERS[o]: v for o, v in r["summary"][pair]["flows"].items() if o not in pair.split("+")} for name, r in runs}
    st.markdown(f"**{title}**")
    st.dataframe(pd.DataFrame(table).round(1), width="stretch")
