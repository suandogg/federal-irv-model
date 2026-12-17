import pandas as pd
import streamlit as st

from SRC.candidate_irv import load_candidate_irv_evidence, run_candidate_irv_all
from SRC.constants import PARTIES, PARTY_COLOURS, PARTY_LABELS
from SRC.display_params import defaults as display_defaults
from SRC.presentation import table
DISPLAY = st.session_state.get('_display_settings',display_defaults())
PARTY_LABELS = {p:DISPLAY[p+'_LABEL'] for p in PARTIES}
PARTY_COLOURS = {p:{'bg':DISPLAY[p+'_COLOUR'],'text':DISPLAY[p+'_TEXT_COLOUR']} for p in PARTIES}

from SRC.irv import apply_statewide_primary_adjustment, run_irv_all
from SRC.constants import DEFAULT_ALP_LOW_BASE_TAPER
from SRC.low_base_taper import SESSION_KEY as TAPER_KEY, with_taper
from SRC.geography_trials import GRN_SESSION_KEY, EDU_SESSION_KEY, SEN_SESSION_KEY, with_trials
from SRC.loaders import (
    load_baseline_primary_by_state,
    load_baseline_results_by_seat,
    load_params,
    load_partisan_vote_index,
    load_preference_matrices,
    load_seat_metadata,
)
from SRC.senate_scenario import DEFAULT_HOUSE_PRIMARY, project_chamber


def party_style(value):
    if not DISPLAY["COLOUR_PARTY_CELLS"]: return ""
    for party, label in PARTY_LABELS.items():
        if value in {party, label}:
            colours = PARTY_COLOURS[party]
            return f"background-color: {colours['bg']}; color: {colours['text']}; font-weight: bold;"
    return ""


@st.cache_data(show_spinner="Running House and Senate models...")
def run_dashboard(target_items, low_base_taper=DEFAULT_ALP_LOW_BASE_TAPER, grn_trial=True, edu_trial=False, sen_trial=True, mrp_weight=None, mrp_source=None):
    targets = dict(target_items)
    seats = load_seat_metadata()
    matrices = load_preference_matrices()
    params = load_params()
    baseline_primary = load_baseline_primary_by_state()
    baseline_results = load_baseline_results_by_seat()
    pvi = load_partisan_vote_index(params)
    params = with_taper(params, low_base_taper, baseline_primary)
    params = with_trials(params, grn_trial, edu_trial, sen_trial)
    if mrp_weight is not None:
        from SRC.forecast_params import load_forecast_params
        from SRC.mrp_toggle import with_mrp_params
        params = with_mrp_params(params, mrp_weight, load_forecast_params()[0])
    adjusted = apply_statewide_primary_adjustment(
        seats, targets, pvi, params=params,
        baseline_results_by_seat=baseline_results,
        baseline_primary_by_state=baseline_primary,
    )
    if float(params.get("scalars", {}).get("USE_CANDIDATE_LEVEL_IND_IRV", 1.0)) >= 0.5:
        house, _ = run_candidate_irv_all(adjusted, matrices, params, load_candidate_irv_evidence(), apply_calibration=True)
    else:
        house, _ = run_irv_all(adjusted, matrices, params, apply_calibration=True)
    return house["winner"].value_counts().to_dict(), project_chamber(targets)


st.title(DISPLAY["DASHBOARD_TITLE"])
st.subheader("Scenario Inputs")
from SRC.poll_defaults import default_primaries as _poll_defaults
_opening, _ = _poll_defaults(DEFAULT_HOUSE_PRIMARY)
cols = st.columns(len(PARTIES))
targets = {}
for col, party in zip(cols, PARTIES):
    with col:
        targets[party] = st.number_input(
            party, min_value=0.0, max_value=100.0,
            value=float(st.session_state.get(f"primary_{party}", _opening[party])),
            step=1.0, format="%.2f", key=f"primary_{party}",
        )

def _session_mrp():
    """Weight and release signature; the signature is part of the cache key."""
    from SRC.forecast_params import load_forecast_params
    from SRC.mrp_toggle import session_weight, source_signature
    settings = load_forecast_params()[0]
    weight = session_weight(st.session_state, settings)
    return weight, (source_signature(settings) if weight else None)


taper_on = bool(st.session_state.get(TAPER_KEY, DEFAULT_ALP_LOW_BASE_TAPER))
house_seats, senate = run_dashboard(tuple(sorted(targets.items())), taper_on,
                                    bool(st.session_state.get(GRN_SESSION_KEY, True)), bool(st.session_state.get(EDU_SESSION_KEY)), bool(st.session_state.get(SEN_SESSION_KEY, True)),
                                    *_session_mrp())
if not taper_on:
    st.caption("Labor low-baseline taper is off for the House. The release default is on.")
left, right = st.columns(2) if DISPLAY['DASHBOARD_CHAMBERS_SIDE_BY_SIDE'] else (st.container(),st.container())
with left:
    st.subheader("House")
    house_df = pd.DataFrame([
        {"Party": PARTY_LABELS[party], "Seats": house_seats.get(party, 0)} for party in PARTIES
    ])
    table(house_df.style.map(party_style, subset=["Party"]), width="stretch", hide_index=True)
with right:
    st.subheader("Senate")
    senate_df = pd.DataFrame([
        {"Party": PARTY_LABELS[party], "Projected seats": senate["chamber_seats"][party],
         "Current chamber (reference)": senate["current_chamber"][party]} for party in PARTIES
    ])
    table(senate_df.style.map(party_style, subset=["Party"]), width="stretch", hide_index=True)

if DISPLAY['SHOW_DASHBOARD_FORMATION_TABLE']:
    st.subheader("House Majority")
    majority = sum(house_seats.values()) // 2 + 1
    largest = max(house_seats.values())
    leaders = ", ".join(PARTY_LABELS[party] for party in PARTIES if house_seats.get(party) == largest)
    if largest >= majority:
        st.success(f"{leaders} has a House majority with {largest} seats.")
    else:
        st.warning(f"Hung House. Largest seat count: {largest} ({leaders}). Majority requires {majority} seats.")
