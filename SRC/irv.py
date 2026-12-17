from __future__ import annotations

import math
from typing import NamedTuple

import pandas as pd

from .constants import DEFAULT_ON_GEOGRAPHY_B, PARTIES
from .low_base_taper import tapered_primary, validate_config as validate_taper
from .preference_engine import get_preference_weights
from .reliability import assess_reliability


# Reported figures, in the order name_forced() expects.
FORCED_4CP = ("ALP", "LNP", "ON", "GRN")
FORCED_SETS = (("ALP", "LNP"), ("ALP", "ON"), ("ALP", "LNP", "ON"), FORCED_4CP)


def reported_sets(params):
    return FORCED_SETS if params.get("_record_stages") else FORCED_SETS[:-1]


def forced_columns(seat_row, matrix_info, params, apply_calibration=True) -> dict[str, float]:
    """Reported two- and three-party figures from the category count."""
    values = (
        run_forced_set(seat_row, matrix_info, params, keep, apply_calibration=apply_calibration)
        for keep in reported_sets(params))
    return name_forced(*values)


def name_forced(alp_lnp, alp_on, three, four=None) -> dict[str, float]:
    return {
        "ALP_2PP": alp_lnp["ALP"],
        "LNP_2PP": alp_lnp["LNP"],
        "ALP_ON_2CP": alp_on["ALP"],
        "ON_ALP_2CP": alp_on["ON"],
        "ALP_LNP_ON_3CP_ALP": three["ALP"],
        "ALP_LNP_ON_3CP_LNP": three["LNP"],
        "ALP_LNP_ON_3CP_ON": three["ON"],
        **({f"ALP_LNP_ON_GRN_4CP_{p}": four[p] for p in FORCED_4CP} if four is not None else {}),
    }


def run_irv_for_seat(
    seat_row: pd.Series,
    matrix_info: dict | None,
    params: dict,
    apply_calibration: bool = True,
    forced: bool = True,
) -> tuple[dict, list[dict]]:
    division = seat_row["division"]
    div_key = seat_row.get("division_key", division)
    state = (matrix_info or {}).get("state", "")
    seat_class = str(seat_row.get("classification", "") or "")
    matrix = (matrix_info or {}).get("matrix", {})
    seat_flows = (matrix_info or {}).get("seat_flows", {})
    seat_flow_evidence = (matrix_info or {}).get("seat_flow_evidence", {})

    votes = {party: float(seat_row.get(party, 0.0) or 0.0) for party in PARTIES}
    total = sum(votes.values())
    if total > 0:
        votes = {party: value / total for party, value in votes.items()}

    alive = {party for party, value in votes.items() if value > 0}
    trace = []
    round_no = 1

    while len(alive) > 2:
        eliminated = min(alive, key=lambda party: (votes.get(party, 0.0), party))
        alive_after = sorted(alive - {eliminated})
        aec_row = matrix.get(eliminated, {})

        weights, diagnostic = get_preference_weights(
            elim_party=eliminated,
            alive_parties=alive_after,
            aec_row=aec_row,
            params=params,
            apply_calibration=apply_calibration,
            seat_state=state or "NAT",
            division_key=div_key,
            seat_flows=seat_flows,
            seat_flow_evidence=seat_flow_evidence,
            aec_row_party=eliminated,
            seat_class=seat_class,
            coalition_party=seat_row.get("coalition_party", "LNP"),
        )

        transfer = votes.get(eliminated, 0.0)

        diagnostic.update(assess_reliability(diagnostic))
        trace.append(
            {
                "round": round_no,
                "division": division,
                "division_key": div_key,
                "eliminated": eliminated,
                "transfer": transfer,
                "alive_after": "+".join(alive_after),
                "basis": diagnostic["basis"],
                "coverage": diagnostic["coverage"],
                "anchor_weight": diagnostic["anchor_weight"],
                "seat_evidence_weight": diagnostic.get("seat_evidence_weight"),
                "pooled_evidence_weight": diagnostic.get("pooled_evidence_weight"),
                "nearest_distance": diagnostic.get("nearest_distance"),
                "nearest_scenarios": diagnostic.get("nearest_scenarios", ""),
                "class_evidence_weight": diagnostic.get("class_evidence_weight"),
                "class_evidence_seats": diagnostic.get("class_evidence_seats", 0),
                "pooled_evidence_seats": diagnostic.get("pooled_evidence_seats", 0),
                "pooled_mean_variance": diagnostic.get("pooled_mean_variance"),
                "position_conflict": diagnostic.get("position_conflict", False),
                "reliability": diagnostic.get("reliability", "Low"),
                "reliability_reason": diagnostic.get("reliability_reason", ""),
                "missing": "+".join(diagnostic["missing"]),
                **{party: votes.get(party, 0.0) for party in PARTIES},
                **{f"{party}_flow": weights.get(party, 0.0) for party in PARTIES},
            }
        )

        votes[eliminated] = 0.0
        for party in alive_after:
            votes[party] = votes.get(party, 0.0) + transfer * weights.get(party, 0.0)

        alive = set(alive_after)
        round_no += 1

    final_total = sum(votes[p] for p in alive)
    final = sorted(
        alive,
        key=lambda party: votes.get(party, 0.0),
        reverse=True,
    )
    winner = final[0]
    runner_up = final[1] if len(final) > 1 else ""
    winner_pct = votes[winner] / final_total if final_total > 0 else 0.0
    runner_up_pct = votes[runner_up] / final_total if runner_up and final_total > 0 else 0.0

    result = {
        "division": division,
        "division_key": seat_row.get("division_key", division),
        "canonical_division": seat_row.get("canonical_division", division),
        "state": state,
        "classification": seat_row.get("classification", ""),
        "status": seat_row.get("status", "Active"),
        "held_by": seat_row.get("held_by", ""),
        "held_party": seat_row.get("held_party", ""),
        "current_mp": seat_row.get("current_mp", ""),
        "current_margin": seat_row.get("current_margin", ""),
        "notes": seat_row.get("notes", ""),
        "winner": winner,
        "runner_up": runner_up,
        "winner_pct": winner_pct,
        "runner_up_pct": runner_up_pct,
        "final_two": "+".join(sorted(alive)),
        "elimination_order": ">".join(row["eliminated"] for row in trace),
        **{f"{party}_primary": float(seat_row.get(party, 0.0) or 0.0) for party in PARTIES},
    }

    for party in PARTIES:
        result[f"{party}_final"] = votes.get(party, 0.0) / final_total if final_total > 0 else 0.0

    if forced:
        result.update(forced_columns(seat_row, matrix_info, params, apply_calibration))

    return result, trace


def run_forced_set(
    seat_row: pd.Series,
    matrix_info: dict | None,
    params: dict,
    keep_parties: tuple[str, ...],
    apply_calibration: bool = True,
) -> dict[str, float]:
    state = (matrix_info or {}).get("state", "")
    seat_class = str(seat_row.get("classification", "") or "")
    div_key = seat_row.get("division_key", seat_row.get("division", ""))
    matrix = (matrix_info or {}).get("matrix", {})
    seat_flows = (matrix_info or {}).get("seat_flows", {})
    seat_flow_evidence = (matrix_info or {}).get("seat_flow_evidence", {})
    keep_set = set(keep_parties)

    votes = {party: float(seat_row.get(party, 0.0) or 0.0) for party in PARTIES}
    total = sum(votes.values())
    if total > 0:
        votes = {party: value / total for party, value in votes.items()}

    alive = {party for party in PARTIES if votes.get(party, 0.0) > 0 or party in keep_set}

    while any(party not in keep_set for party in alive):
        eliminable = [party for party in alive if party not in keep_set]
        eliminated = min(eliminable, key=lambda party: (votes.get(party, 0.0), party))
        alive_after = sorted(alive - {eliminated})
        aec_row = matrix.get(eliminated, {})

        weights, _ = get_preference_weights(
            elim_party=eliminated,
            alive_parties=alive_after,
            aec_row=aec_row,
            params=params,
            apply_calibration=apply_calibration,
            seat_state=state or "NAT",
            division_key=div_key,
            seat_flows=seat_flows,
            seat_flow_evidence=seat_flow_evidence,
            aec_row_party=eliminated,
            seat_class=seat_class,
            coalition_party=seat_row.get("coalition_party", "LNP"),
        )

        transfer = votes.get(eliminated, 0.0)
        votes[eliminated] = 0.0
        for party in alive_after:
            votes[party] = votes.get(party, 0.0) + transfer * weights.get(party, 0.0)

        alive = set(alive_after)

    keep_total = sum(votes.get(party, 0.0) for party in keep_parties)
    if keep_total <= 0:
        return {party: 0.0 for party in keep_parties}

    return {party: votes.get(party, 0.0) / keep_total for party in keep_parties}


def run_forced_pair(
    seat_row: pd.Series,
    matrix_info: dict | None,
    params: dict,
    pair: tuple[str, str],
    apply_calibration: bool = True,
) -> dict[str, float]:
    return run_forced_set(
        seat_row,
        matrix_info,
        params,
        keep_parties=pair,
        apply_calibration=apply_calibration,
    )


def run_irv_all(
    seats: pd.DataFrame,
    matrices: dict[str, dict],
    params: dict,
    apply_calibration: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    results = []
    traces = []

    for _, row in seats.iterrows():
        result, trace = run_irv_for_seat(
            row,
            matrices.get(row.get("division_key", row["division"])),
            params,
            apply_calibration=apply_calibration,
        )
        results.append(result)
        traces.extend(trace)

    return pd.DataFrame(results), pd.DataFrame(traces)


def calibration_weights(seats: pd.DataFrame):
    """Seat weights for national calibration, summing to one.

    National targets are turnout-weighted shares, so seats are weighted by
    2025 formal votes. Seats without a count take the mean; with no counts at
    all, every seat counts equally.
    """
    count = len(seats)
    if "formal_votes" not in seats:
        return pd.Series(1.0 / count, index=seats.index).to_numpy()
    votes = pd.to_numeric(seats["formal_votes"], errors="coerce")
    votes = votes.where(votes > 0)
    if votes.notna().sum() == 0:
        return pd.Series(1.0 / count, index=seats.index).to_numpy()
    votes = votes.fillna(votes.mean())
    return (votes / votes.sum()).to_numpy()


class IndependentStatus(NamedTuple):
    status: str
    source: str
    senate_exempt: bool


def resolve_independent_status(row, primary: float | None) -> IndependentStatus:
    """Resolve swing status and evidence for retaining House geography separately.

    primary is a fraction. Explicit Established entries, including the legacy
    helper, keep House geography pending review. Vote-only inferences do not.
    """
    def value(column):
        raw = row.get(column)
        return "" if pd.isna(raw) else str(raw).strip().upper()

    held = value("held_by")
    roster = value("ind_candidate_status_override")
    status = roster or value("ind_candidate_status")
    source = "roster" if roster else "helper"
    if not roster and held == "IND" and value("retiring") == "YES" and status == "INCUMBENT":
        status = ""
    if not status:
        if held == "IND" and value("retiring") != "YES":
            status, source = "INCUMBENT", "holder"
        elif primary is not None and primary >= .10:
            status, source = "ESTABLISHED", "primary"
        elif primary is not None and primary <= 0:
            status, source = "NONE", "primary"
        else:
            source = "unknown"
    exempt = held == "OTH" or status == "INCUMBENT" or (status == "ESTABLISHED" and source in {"roster", "helper"})
    return IndependentStatus(status, source, exempt)


def apply_statewide_primary_adjustment(
    seats: pd.DataFrame,
    targets: dict[str, float],
    partisan_vote_index: pd.DataFrame | None = None,
    params: dict | None = None,
    baseline_results_by_seat: pd.DataFrame | None = None,
    baseline_primary_by_state: dict[str, dict[str, float]] | None = None,
    iterations: int = 500,
) -> pd.DataFrame:
    adjusted = seats.copy()

    target_total = sum(targets.values())
    target_shares = {
        party: (targets.get(party, 0.0) / target_total if target_total > 0 else 0.0)
        for party in PARTIES
    }

    legacy = (params or {}).get("legacy_primary_builder", False)
    primary_model = (params or {}).get("primary_model", {})
    model_a = primary_model.get("a", {})
    use_logit = primary_model.get("use_logit", {})
    low_base_taper = (params or {}).get("low_base_taper")
    if low_base_taper is not None:
        validate_taper(low_base_taper)

    baseline_national = (baseline_primary_by_state or {}).get("National", {})
    baseline_by_seat = pd.DataFrame()
    if baseline_results_by_seat is not None and not baseline_results_by_seat.empty:
        baseline_by_seat = baseline_results_by_seat.set_index("division_key")

    historical_oth = None
    if not legacy and "OTH_primary" in baseline_by_seat and len(seats):
        shares = seats["division_key"].map(baseline_by_seat["OTH_primary"])
        if shares.notna().all():
            historical_oth = float(calibration_weights(seats) @ shares.to_numpy()) / 100

    def clamp_share(value: float) -> float:
        return min(max(value, 1e-9), 1.0 - 1e-9)

    def logit(value: float) -> float:
        value = clamp_share(value)
        return math.log(value / (1.0 - value))

    def inv_logit(value: float) -> float:
        if value >= 0:
            z = math.exp(-value)
            return 1.0 / (1.0 + z)
        z = math.exp(value)
        return z / (1.0 + z)

    if partisan_vote_index is not None and not partisan_vote_index.empty:
        pvi = partisan_vote_index.set_index("division_key")
        for idx, row in adjusted.iterrows():
            div_key = row.get("division_key")
            if div_key not in pvi.index:
                continue

            ind_primary = None
            if div_key in baseline_by_seat.index and "IND_primary" in baseline_by_seat:
                raw_ind = baseline_by_seat.at[div_key, "IND_primary"]
                if pd.notna(raw_ind):
                    ind_primary = float(raw_ind) / 100.0
            independent = resolve_independent_status(row, ind_primary)
            raw_values = {}
            anchored_parties = set()
            for party in PARTIES:
                pvi_value = float(pvi.at[div_key, party]) if party in pvi.columns else 0.0
                strength = float(model_a.get(party, 1.0))
                baseline_col = f"{party}_primary"
                has_pvi_anchor = (
                    party in {"GRN", "IND"}
                    and party in baseline_national
                )
                if party == "OTH" and historical_oth is not None:
                    seat_oth = baseline_by_seat.at[div_key, baseline_col] / 100
                    raw_values[party] = max(0.0, seat_oth + strength * (target_shares[party] - historical_oth))
                    anchored_parties.add(party)
                    continue
                if party == "GRN":
                    pvi_value *= float((params or {}).get("grn_pvi_persistence", 1.0))
                if has_pvi_anchor:
                    national_baseline = float(baseline_national[party]) / 100.0
                    if party == "IND":
                        status = independent.status
                        configured = row.get("ind_swing_responsiveness")
                        if pd.notna(configured):
                            strength = float(configured)
                        else:
                            strength = {
                                "INCUMBENT": 0.5,
                                "ESTABLISHED": 0.8,
                                "NEW": 1.1,
                                "NONE": 0.0,
                            }.get(status, strength)
                    if party == "IND" and status == "NONE":
                        raw_values[party] = 0.0
                    else:
                        raw_values[party] = max(
                            national_baseline
                            + pvi_value
                            + strength * (target_shares[party] - national_baseline),
                            0.0,
                        )
                    anchored_parties.add(party)
                    continue
                if (
                    not legacy and party == "ON" and "ON" in baseline_national
                    and "ON_primary" in baseline_by_seat and div_key in baseline_by_seat.index
                ):
                    seat_on = baseline_by_seat.at[div_key, "ON_primary"]
                    if not row.get("on_contests", True) or not target_shares[party]:
                        raw_values[party] = 0.0
                    elif pd.isna(seat_on) or seat_on <= 0:
                        # New contest has no historical seat geography.
                        raw_values[party] = target_shares[party]
                    else:
                        b = (params or {}).get("on_geography_b", DEFAULT_ON_GEOGRAPHY_B)
                        national_on = float(baseline_national["ON"]) / 100.0
                        senate = bool((params or {}).get("on_senate_adjust"))
                        if senate and not independent.senate_exempt:
                            from .geography_trials import senate_factor_by_key
                            seat_on = seat_on * senate_factor_by_key().get(div_key, 1.0)
                        geography = b * (logit(seat_on / 100.0) - logit(national_on))
                        if (params or {}).get("on_edu_trial"):
                            from .geography_trials import ON_EDU_SETTINGS, bachelor_deviation_by_key
                            slope, per_pp = ON_EDU_SETTINGS[senate]
                            geography = (slope * (logit(seat_on / 100.0) - logit(national_on))
                                         + per_pp * bachelor_deviation_by_key().get(div_key, 0.0))
                        raw_values[party] = inv_logit(logit(target_shares[party]) + geography)
                    anchored_parties.add(party)
                elif not legacy and party == "ON" and not row.get("on_contests", True):
                    raw_values[party] = 0.0
                elif bool(use_logit.get(party, False)):
                    raw_values[party] = inv_logit(logit(target_shares[party]) + strength * pvi_value)
                elif low_base_taper and party == low_base_taper["party"]:
                    raw_values[party] = max(
                        float(tapered_primary(pvi_value, target_shares[party], low_base_taper, strength)),
                        0.0,
                    )
                else:
                    raw_values[party] = max(target_shares[party] + strength * pvi_value, 0.0)

            anchored_total = sum(raw_values[p] for p in anchored_parties)
            other_parties = [party for party in PARTIES if party not in anchored_parties]
            other_total = sum(raw_values[party] for party in other_parties)
            if anchored_parties and other_total > 0:
                for party in anchored_parties:
                    adjusted.at[idx, party] = raw_values[party] / max(1.0, anchored_total)
                for party in other_parties:
                    adjusted.at[idx, party] = (
                        raw_values[party] / other_total * max(0.0, 1.0 - anchored_total)
                    )
            else:
                raw_total = sum(raw_values.values())
                if raw_total > 0:
                    for party in PARTIES:
                        adjusted.at[idx, party] = raw_values[party] / raw_total

    if not legacy and "on_contests" in adjusted:
        adjusted.loc[~adjusted["on_contests"], "ON"] = 0.0
        if target_shares["ON"] and not adjusted["on_contests"].any():
            adjusted.attrs["dropped_primary_targets"] = {"ON": target_shares["ON"] * 100}
            target_shares["ON"] = 0.0
            supported = sum(target_shares.values())
            if supported:
                target_shares = {party: share / supported for party, share in target_shares.items()}

    if not legacy and (params or {}).get("seat_adjustments"):
        # Candidate effects move votes between seats; the calibration below restores the targets.
        from .seat_adjustments import apply_seat_adjustments
        adjusted = apply_seat_adjustments(
            adjusted, params["seat_adjustments"],
            float(params.get("retirement_penalty_pp", 0.0)), float(params.get("sophomore_bonus_pp", 0.0)))

    if legacy:
        iterations = min(iterations, 8) if baseline_by_seat.empty else 0
    if target_total > 0 and iterations and len(adjusted):
        shares = adjusted[PARTIES].to_numpy(dtype=float, copy=True)
        target = pd.Series(target_shares).reindex(PARTIES).to_numpy()
        weights = calibration_weights(adjusted)
        for _ in range(iterations):
            current = weights @ shares
            if max(abs(current - target)) < 1e-10:
                break
            scale = target / pd.Series(current).where(current > 0, 1).to_numpy()
            shares *= scale
            totals = shares.sum(axis=1)
            shares /= pd.Series(totals).where(totals > 0, 1).to_numpy()[:, None]
        adjusted[PARTIES] = shares

    if (params or {}).get("mrp_settings"):
        from .mrp import prepare, apply_pattern
        config, _ = prepare(params["mrp_settings"], adjusted)
        from .candidate_irv import prepare_roster_primaries, load_candidate_irv_evidence
        weights = calibration_weights(adjusted)
        observed = prepare_roster_primaries(adjusted, params, load_candidate_irv_evidence(), weights)
        adjusted = apply_pattern(adjusted, config, weights, shocked=observed)
    return adjusted
