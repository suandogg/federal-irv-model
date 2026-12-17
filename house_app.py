import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.append(str(ROOT_DIR))

APP_MODE = os.environ.get("FEDERAL_IRV_APP_MODE", "development").strip().lower()
LEGACY_MODE = APP_MODE == "legacy"

if LEGACY_MODE:
    import SRC.loaders as _loaders

    _loaders.RAW_DIR = ROOT_DIR / "data" / "legacy_app"

import pandas as pd
import streamlit as st

from SRC.constants import PARTIES, PARTY_COLOURS, PARTY_LABELS, STATE_ORDER
from SRC.display_params import defaults as display_defaults
from SRC.presentation import table
DISPLAY = st.session_state.get('_display_settings',display_defaults())
PARTY_LABELS = {p:DISPLAY[p+'_LABEL'] for p in PARTIES}
PARTY_COLOURS = {p:{'bg':DISPLAY[p+'_COLOUR'],'text':DISPLAY[p+'_TEXT_COLOUR']} for p in PARTIES}

from SRC.candidate_irv import load_candidate_irv_evidence, run_candidate_irv_all
from SRC.irv import apply_statewide_primary_adjustment, run_irv_all
from SRC.constants import DEFAULT_ALP_LOW_BASE_TAPER
from SRC.low_base_taper import SESSION_KEY as TAPER_KEY, with_taper
from SRC.geography_trials import GRN_SESSION_KEY, EDU_SESSION_KEY, SEN_SESSION_KEY, with_trials
from SRC.live_sheet_sync import sync_inputs_from_google_sheet
from SRC.input_refresh import refresh_model_inputs
from SRC.loaders import (
    load_baseline_primary_by_state,
    load_baseline_results_by_seat,
    load_baseline_seats_by_state,
    load_params,
    load_partisan_vote_index,
    load_preference_matrices,
    load_projected_2cp,
    load_seat_metadata,
)


BASELINE_2PP = {
    "National": {"ALP": 55.28, "LNP": 44.72},
    "NSW": {"ALP": 55.27, "LNP": 44.73},
    "VIC": {"ALP": 56.30, "LNP": 43.70},
    "QLD": {"ALP": 49.42, "LNP": 50.58},
    "WA": {"ALP": 55.84, "LNP": 44.16},
    "SA": {"ALP": 59.19, "LNP": 40.81},
    "TAS": {"ALP": 63.34, "LNP": 36.66},
    "ACT": {"ALP": 72.49, "LNP": 27.51},
    "NT": {"ALP": 53.51, "LNP": 46.49},
}

DEFAULT_SCENARIO_PRIMARY = {
    "ALP": 34.56,
    "LNP": 31.82,
    "GRN": 12.20,
    "ON": 6.40,
    "IND": 7.27,
    "OTH": 7.75,
}


def party_cell_style(value):
    if not DISPLAY["COLOUR_PARTY_CELLS"]: return ""
    parts = str(value).split()
    if not parts:
        return ""

    party = parts[0]

    if party not in PARTY_COLOURS:
        for code, label in PARTY_LABELS.items():
            if value == label:
                party = code
                break

    if party not in PARTY_COLOURS:
        return ""

    colours = PARTY_COLOURS[party]
    return (
        f"background-color: {colours['bg']}; "
        f"color: {colours['text']}; "
        "font-weight: bold;"
    )


def blackout_cell(value):
    return "background-color: black; color: black;"


def placement_cell_style(value):
    if not DISPLAY["COLOUR_PARTY_CELLS"]: return ""
    party = str(value).strip()

    if party not in PARTY_COLOURS:
        return ""

    colours = PARTY_COLOURS[party]
    return (
        f"background-color: {colours['bg']}; "
        "color: transparent;"
    )


def elimination_position(row, position):
    order = [p for p in str(row.get("elimination_order", "")).split(">") if p]
    mapping = {
        "6th": 0,
        "5th": 1,
        "4th": 2,
        "3rd": 3,
    }
    idx = mapping[position]
    return order[idx] if len(order) > idx else ""


@st.cache_data(show_spinner="Syncing Google Sheet inputs and loading model data...")
def load_static_inputs():
    if LEGACY_MODE:
        sync_status = {
            "ok": True,
            "synced": 0,
            "skipped": [],
            "errors": [],
            "message": "Frozen legacy manual-evidence snapshot; live sync disabled",
        }
    else:
        sync_status = st.session_state.get('_current_sync_status') or sync_inputs_from_google_sheet(st.secrets)
    seats = load_seat_metadata()
    matrices = load_preference_matrices()
    params = load_params(legacy=LEGACY_MODE)
    projected_2cp = load_projected_2cp()
    baseline_primary_by_state = load_baseline_primary_by_state()
    baseline_results_by_seat = load_baseline_results_by_seat()
    baseline_seats_by_state = load_baseline_seats_by_state()
    partisan_vote_index = load_partisan_vote_index(params)
    return (
        seats,
        matrices,
        params,
        projected_2cp,
        baseline_primary_by_state,
        baseline_results_by_seat,
        baseline_seats_by_state,
        partisan_vote_index,
        sync_status,
    )


def aggregate_primary(seats):
    totals = {party: seats[party].sum() for party in PARTIES}
    total = sum(totals.values())
    return {party: totals[party] / total * 100 if total > 0 else 0.0 for party in PARTIES}


def add_district_2cp_swing(results, baseline_results):
    if baseline_results.empty:
        results["district_2cp_swing"] = pd.NA
        return results

    baseline = baseline_results[["division_key", *[f"{party}_2CP" for party in PARTIES]]].copy()
    baseline["baseline_final_two"] = baseline.apply(
        lambda row: "+".join(
            sorted(
                party
                for party in PARTIES
                if float(row.get(f"{party}_2CP", 0.0) or 0.0) > 1e-9
            )
        ),
        axis=1,
    )
    merged = results.merge(baseline, on="division_key", how="left")

    def winner_swing(row):
        winner = row.get("winner")
        if row.get("final_two") != row.get("baseline_final_two"):
            return pd.NA
        baseline_share = row.get(f"{winner}_2CP")
        if pd.isna(baseline_share):
            return pd.NA
        return float(row.get("winner_pct", 0.0) or 0.0) * 100 - float(baseline_share)

    merged["district_2cp_swing"] = merged.apply(winner_swing, axis=1)
    return merged.drop(
        columns=[*[f"{party}_2CP" for party in PARTIES], "baseline_final_two"],
        errors="ignore",
    )


def trace_baseline_stage(row):
    alive_count = sum(1 for party in PARTIES if float(row.get(party, 0.0) or 0.0) > 1e-9)
    if alive_count <= 2:
        return "2CP"
    if alive_count == 3:
        return "3CP"
    return "primary"


def add_trace_swings(seat_trace, selected_division_key, baseline_results_by_seat):
    seat_trace = seat_trace.copy()
    seat_trace["baseline_stage"] = seat_trace.apply(trace_baseline_stage, axis=1)

    baseline = baseline_results_by_seat[
        baseline_results_by_seat["division_key"].eq(selected_division_key)
    ]
    if baseline.empty:
        for party in PARTIES:
            seat_trace[f"{party}_swing"] = pd.NA
        return seat_trace

    baseline_row = baseline.iloc[0]
    for party in PARTIES:
        swing_col = f"{party}_swing"
        seat_trace[swing_col] = seat_trace.apply(
            lambda row, p=party: (
                row[p] - baseline_row.get(f"{p}_{row['baseline_stage']}", 0.0)
                if p in row and pd.notna(row[p])
                else pd.NA
            ),
            axis=1,
        )
    return seat_trace


def render_table(df):
    table(
        df.style.map(party_cell_style, subset=[c for c in ["Party", "winner", "runner_up"] if c in df.columns]),
        width="stretch",
        hide_index=True,
    )


def render_result_table(df):
    styled = (
        df.style
        .map(party_cell_style, subset=[c for c in ["held_by", "winner", "runner_up"] if c in df.columns])
        .map(placement_cell_style, subset=[c for c in ["2nd", "3rd", "4th", "5th", "6th"] if c in df.columns])
    )
    table(
        styled,
        width="stretch",
        hide_index=True,
        column_config={
            "Winner 2CP %": st.column_config.NumberColumn(format="%.2f%%"),
            "Runner-up 2CP %": st.column_config.NumberColumn(format="%.2f%%"),
            "2CP Swing %": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )


st.title(
    "Federal IRV Election Model — Legacy Backup"
    if LEGACY_MODE
    else DISPLAY["APP_TITLE"]
)

if LEGACY_MODE:
    st.sidebar.warning(
        "Frozen backup: manual preference evidence, original fallback logic, and no live Sheet sync."
    )
elif st.sidebar.button("Refresh Google Sheet inputs"):
    refresh_model_inputs()
    st.rerun()

(
    seats,
    matrices,
    params,
    projected_2cp,
    baseline_primary_by_state,
    baseline_results_by_seat,
    baseline_seats_by_state,
    partisan_vote_index,
    sync_status,
) = load_static_inputs()
params = with_taper(params, bool(st.session_state.get(TAPER_KEY, DEFAULT_ALP_LOW_BASE_TAPER)), baseline_primary_by_state)
if "low_base_taper" not in params:
    st.caption("Labor low-baseline taper is off. The release default is on.")
params = with_trials(params, bool(st.session_state.get(GRN_SESSION_KEY, True)), bool(st.session_state.get(EDU_SESSION_KEY)), bool(st.session_state.get(SEN_SESSION_KEY, True)))
from SRC.forecast_params import load_forecast_params as _load_fp
from SRC.mrp_toggle import session_weight as _mrp_weight, with_mrp_params as _with_mrp
_fp = _load_fp()[0]
params = _with_mrp(params, _mrp_weight(st.session_state, _fp), _fp)
if sync_status.get("synced", 0) > 0:
    st.sidebar.caption(sync_status.get("message", "Google Sheet inputs synced"))
elif sync_status.get("message"):
    st.sidebar.caption(f"Using committed CSV inputs ({sync_status['message']}).")
if sync_status.get("errors"):
    st.sidebar.warning("Some Google Sheet tabs could not be synced; using available CSV inputs.")
raw_primary = aggregate_primary(seats)
from SRC.poll_defaults import default_primaries as _poll_defaults
default_primary, _poll_as_of = _poll_defaults(DEFAULT_SCENARIO_PRIMARY)

st.subheader("Scenario Inputs")

if st.button("Reset scenario inputs"):
    for party in PARTIES:
        st.session_state[f"primary_{party}"] = round(default_primary[party], 2)
    st.rerun()

cols = st.columns(len(PARTIES))
targets = {}
for col, party in zip(cols, PARTIES):
    with col:
        targets[party] = st.number_input(
            party,
            min_value=0.0,
            max_value=100.0,
            value=float(st.session_state.get(f"primary_{party}", round(default_primary[party], 2))),
            step=1.0,
            format="%.2f",
            key=f"primary_{party}",
        )

total_primary = sum(targets.values())
st.markdown(f"**Primary total: {total_primary:.2f}%**")
if abs(total_primary - 100.0) > 0.01:
    st.warning("Primary votes should add to 100%. The model will normalise internally.")

selected_state = st.selectbox("View", ["National", *STATE_ORDER], index=0)
apply_calibration = st.checkbox("Apply supported-AEC calibration", value=True)

adjusted_seats = apply_statewide_primary_adjustment(
    seats,
    targets,
    partisan_vote_index,
    params=params,
    baseline_results_by_seat=baseline_results_by_seat,
    baseline_primary_by_state=baseline_primary_by_state,
)
for party, target in adjusted_seats.attrs.get("dropped_primary_targets", {}).items():
    st.warning(f"{party} national target of {target:.2f}% was dropped because the party contests no seats.")
origin_tracking_enabled = bool(params.get("origin_tracking"))
candidate_level_ind_enabled = origin_tracking_enabled or (
    float(params.get("scalars", {}).get("USE_CANDIDATE_LEVEL_IND_IRV", 1.0)) >= 0.5
)
st.caption(
    "House count: "
    + (
        "Individual candidate IRV"
        if candidate_level_ind_enabled
        else "Category-level IRV"
    )
    + (" with first-preference parcels" if origin_tracking_enabled else "")
)
if candidate_level_ind_enabled:
    candidate_evidence = load_candidate_irv_evidence()
    results_df, traces_df = run_candidate_irv_all(
        adjusted_seats,
        matrices,
        params,
        candidate_evidence,
        apply_calibration=apply_calibration,
    )
else:
    results_df, traces_df = run_irv_all(
        adjusted_seats, matrices, params, apply_calibration=apply_calibration
    )
results_df = add_district_2cp_swing(results_df, baseline_results_by_seat)

if selected_state != "National":
    view_results = results_df[results_df["state"] == selected_state].copy()
    view_seats = adjusted_seats[adjusted_seats["division"].isin(view_results["division"])].copy()
else:
    view_results = results_df.copy()
    view_seats = adjusted_seats.copy()

st.subheader(f"{selected_state} Primary Vote")
view_primary = aggregate_primary(view_seats)
baseline_state_key = selected_state if selected_state == "National" else selected_state.upper()
baseline_primary = baseline_primary_by_state.get(
    baseline_state_key,
    baseline_primary_by_state.get("National", raw_primary),
)
primary_df = pd.DataFrame(
    [
        {
            "Party": PARTY_LABELS[party],
            "Primary Vote %": view_primary[party],
            "Swing %": view_primary[party] - baseline_primary.get(party, 0.0),
        }
        for party in PARTIES
    ]
)
table(
    primary_df.style.map(party_cell_style, subset=["Party"]),
    width="stretch",
    hide_index=True,
    column_config={
        "Primary Vote %": st.column_config.NumberColumn(format="%.2f%%"),
        "Swing %": st.column_config.NumberColumn(format="%.2f%%"),
    },
)

st.subheader(f"{selected_state} Summary")
seat_counts = view_results["winner"].value_counts().to_dict()
baseline_2pp_row = baseline_primary_by_state.get(
    baseline_state_key,
    baseline_primary_by_state.get("National", {}),
)
baseline_2pp = {
    "ALP": baseline_2pp_row.get("ALP_2PP", BASELINE_2PP.get(selected_state, BASELINE_2PP["National"])["ALP"]),
    "LNP": baseline_2pp_row.get("LNP_2PP", BASELINE_2PP.get(selected_state, BASELINE_2PP["National"])["LNP"]),
}
baseline_seats = baseline_seats_by_state.get(
    baseline_state_key,
    baseline_seats_by_state.get("National", {}),
)
alp_2pp = view_results["ALP_2PP"].mean() * 100
lnp_2pp = view_results["LNP_2PP"].mean() * 100

summary_df = pd.DataFrame(
    [
        {
            "Party": PARTY_LABELS["ALP"],
            "Equal-seat 2PP %": alp_2pp,
            "Swing vs turnout-weighted 2025 2PP (pp)": alp_2pp - baseline_2pp["ALP"],
            "Seats": seat_counts.get("ALP", 0),
            "Seat Change": seat_counts.get("ALP", 0) - baseline_seats.get("ALP", 0),
        },
        {
            "Party": PARTY_LABELS["LNP"],
            "Equal-seat 2PP %": lnp_2pp,
            "Swing vs turnout-weighted 2025 2PP (pp)": lnp_2pp - baseline_2pp["LNP"],
            "Seats": seat_counts.get("LNP", 0),
            "Seat Change": seat_counts.get("LNP", 0) - baseline_seats.get("LNP", 0),
        },
        *[
            {
                "Party": PARTY_LABELS[party],
                "Equal-seat 2PP %": 0.0,
                "Swing vs turnout-weighted 2025 2PP (pp)": 0.0,
                "Seats": seat_counts.get(party, 0),
                "Seat Change": seat_counts.get(party, 0) - baseline_seats.get(party, 0),
            }
            for party in ["GRN", "ON", "IND", "OTH"]
        ],
    ]
)

summary_style = (
    summary_df.style
    .map(party_cell_style, subset=["Party"])
    .map(
        blackout_cell,
        subset=pd.IndexSlice[
            summary_df.index[2:],
            ["Equal-seat 2PP %", "Swing vs turnout-weighted 2025 2PP (pp)"]
        ],
    )
)

table(
    summary_style,
    width="stretch",
    hide_index=True,
    column_config={
        "Equal-seat 2PP %": st.column_config.NumberColumn(format="%.2f%%"),
        "Swing vs turnout-weighted 2025 2PP (pp)": st.column_config.NumberColumn(format="%.2f%%"),
    },
)

st.subheader(f"{selected_state} Alternate 2CP")

alp_on_2cp = view_results["ALP_ON_2CP"].mean() * 100
on_alp_2cp = view_results["ON_ALP_2CP"].mean() * 100

alternate_2cp_df = pd.DataFrame(
    [
        {"Party": PARTY_LABELS["ALP"], "2CP %": alp_on_2cp},
        {"Party": PARTY_LABELS["ON"], "2CP %": on_alp_2cp},
    ]
)

table(
    alternate_2cp_df.style.map(party_cell_style, subset=["Party"]),
    width="stretch",
    hide_index=True,
    column_config={
        "2CP %": st.column_config.NumberColumn(format="%.2f%%"),
    },
)

st.subheader(f"{selected_state} 3CP")
three_cp_parties = ["ALP", "LNP", "ON"]
three_cp_df = pd.DataFrame(
    [
        {
            "Party": PARTY_LABELS[party],
            "3CP %": view_results[f"ALP_LNP_ON_3CP_{party}"].mean() * 100,
        }
        for party in three_cp_parties
    ]
)
table(
    three_cp_df.style.map(party_cell_style, subset=["Party"]),
    width="stretch",
    hide_index=True,
    column_config={
        "3CP %": st.column_config.NumberColumn(format="%.2f%%"),
    },
)

st.subheader(f"{selected_state} District Results")
display_cols = [
    "division",
    "state",
    "classification",
    "held_by",
    "division_key",
    "winner",
    "runner_up",
    "winner_pct",
    "runner_up_pct",
    "district_2cp_swing",
    "final_two",
    "elimination_order",
]
display_df = view_results[display_cols].copy()
display_df["Winner 2CP %"] = display_df["winner_pct"] * 100
display_df["Runner-up 2CP %"] = display_df["runner_up_pct"] * 100
display_df["2CP Swing %"] = display_df["district_2cp_swing"]
display_df["2nd"] = display_df["runner_up"]
for position in ["3rd", "4th", "5th", "6th"]:
    display_df[position] = display_df.apply(
        lambda row, pos=position: elimination_position(row, pos),
        axis=1,
    )
display_df = display_df.drop(columns=["winner_pct", "runner_up_pct", "district_2cp_swing"])
display_df = display_df[
    [
        "division",
        "state",
        "classification",
        "held_by",
        "winner",
        "runner_up",
        "Winner 2CP %",
        "Runner-up 2CP %",
        "2CP Swing %",
        "2nd",
        "3rd",
        "4th",
        "5th",
        "6th",
        "final_two",
        "elimination_order",
    ]
]
render_result_table(display_df)

st.subheader(f"{selected_state} Seats Changing Hands")

changes_df = display_df[
    (display_df["held_by"] != "") &
    (display_df["held_by"] != display_df["winner"])
].copy()

render_result_table(changes_df)

st.subheader("Seat Detail")
detail_options = (
    view_results[["division_key", "division"]]
    .drop_duplicates("division_key")
    .sort_values("division")
)
detail_labels = dict(zip(detail_options["division_key"], detail_options["division"]))
selected_division_key = st.selectbox(
    "Select division",
    detail_options["division_key"].tolist(),
    format_func=lambda key: detail_labels.get(key, key),
)

seat_trace = traces_df[traces_df["division_key"] == selected_division_key].copy()
for party in PARTIES:
    if party in seat_trace.columns:
        seat_trace[party] = seat_trace[party] * 100
    flow_col = f"{party}_flow"
    if flow_col in seat_trace.columns:
        seat_trace[flow_col] = seat_trace[flow_col] * 100

selected_result = results_df[results_df["division_key"] == selected_division_key].iloc[0]

seat_profile = selected_result[
    [
        "division",
        "state",
        "classification",
        "status",
        "held_party",
        "current_mp",
        "current_margin",
        "notes",
    ]
].copy()
profile_cols = st.columns(5)
profile_cols[0].metric("State", seat_profile.get("state") or "-")
profile_cols[1].metric("Classification", seat_profile.get("classification") or "-")
profile_cols[2].metric("Status", seat_profile.get("status") or "-")
profile_cols[3].metric("Held by", seat_profile.get("held_party") or selected_result.get("held_by") or "-")
profile_cols[4].metric("Current margin", seat_profile.get("current_margin") or "-")
if seat_profile.get("current_mp"):
    st.markdown(f"**Current MP:** {seat_profile['current_mp']}")
if seat_profile.get("notes"):
    st.markdown(str(seat_profile["notes"]))

final_trace_row = {
    "round": "Final",
    "eliminated": "",
    "transfer": pd.NA,
    "alive_after": selected_result["final_two"],
    "basis": "final_2cp",
    "coverage": pd.NA,
    "anchor_weight": pd.NA,
    "missing": "",
}
for party in PARTIES:
    final_trace_row[party] = selected_result.get(f"{party}_final", 0.0) * 100
    final_trace_row[f"{party}_flow"] = pd.NA
seat_trace = pd.concat([seat_trace, pd.DataFrame([final_trace_row])], ignore_index=True)
seat_trace = add_trace_swings(seat_trace, selected_division_key, baseline_results_by_seat)
seat_trace["round"] = seat_trace["round"].astype(str)

trace_columns = [
    "round",
    "eliminated",
    "eliminated_candidate",
    "eliminated_entity",
    "eliminated_subgroup",
    "coalition_split_source",
    "transfer",
    "alive_after",
    "alive_candidates_after",
    "baseline_stage",
    "basis",
    "coverage",
    "anchor_weight",
    "reliability",
    "reliability_reason",
    "pooled_evidence_seats",
    "pooled_mean_variance",
    "class_evidence_seats",
    "nearest_distance",
    "position_conflict",
    "missing",
    *PARTIES,
    *[f"{party}_swing" for party in PARTIES],
    *[f"{party}_flow" for party in PARTIES],
]
trace_columns = [col for col in trace_columns if col in seat_trace.columns]
table(
    seat_trace[trace_columns],
    width="stretch",
    hide_index=True,
    column_config={
        "transfer": st.column_config.NumberColumn(format="%.2f"),
        "coverage": st.column_config.NumberColumn(format="%.2f"),
        "anchor_weight": st.column_config.NumberColumn(format="%.2f"),
        **{party: st.column_config.NumberColumn(format="%.2f%%") for party in PARTIES},
        **{f"{party}_swing": st.column_config.NumberColumn(format="%.2f%%") for party in PARTIES},
        **{f"{party}_flow": st.column_config.NumberColumn(format="%.2f%%") for party in PARTIES},
    },
)
