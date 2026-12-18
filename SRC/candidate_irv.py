from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from statistics import median

import pandas as pd

from .constants import PARTIES
from .irv import FORCED_4CP, forced_columns, name_forced, reported_sets, run_irv_for_seat
from .origin_tracking import load_routes, move_parcels
from .preference_engine import get_preference_weights
from .reliability import assess_reliability


ROOT = Path(__file__).resolve().parents[1]
CLASSIFICATION_PATH = ROOT / "data" / "raw" / "CANDIDATE_CLASSIFICATION.csv"
ROUNDS_PATH = ROOT / "data" / "derived" / "AEC_CANDIDATE_ROUNDS_LONG.csv"
TRANSFERS_PATH = ROOT / "data" / "derived" / "AEC_CANDIDATE_TRANSFERS_LONG.csv"


def _division_key(value: object) -> str:
    return str(value or "").replace("*", "").strip().upper()


SPLIT_CATEGORIES = {"IND", "OTH"}


def _candidate_entity(candidate_id: object, category: str = "IND") -> str:
    return f"{category}:{int(float(candidate_id))}"


def _entity_category(entity: str) -> str:
    return entity.split(":", 1)[0]


def _historical_entity(record, coalition_count):
    category = record["category"]
    if category in SPLIT_CATEGORIES or (category == "LNP" and coalition_count > 1):
        return _candidate_entity(record["candidate_id"], category)
    return category


def load_candidate_irv_evidence() -> dict:
    candidates = pd.read_csv(CLASSIFICATION_PATH)
    candidates["division_key"] = candidates["Electorate"].map(_division_key)
    candidates["CandidateID"] = pd.to_numeric(candidates["CandidateID"], errors="coerce")
    candidates["PrimaryVotes"] = pd.to_numeric(candidates["PrimaryVotes"], errors="coerce").fillna(0.0)
    candidates = candidates[candidates["CandidateID"].notna()].copy()
    candidates["CandidateID"] = candidates["CandidateID"].astype(int)

    room_path = ROOT / "data" / "raw" / "QLD_2025_COALITION_PARTY_ROOMS.csv"
    rooms = pd.read_csv(room_path).set_index("CandidateID")["FlowParty"].to_dict() if room_path.is_file() else {}
    roster = {}
    candidate_lookup = {}
    for division_key, group in candidates.groupby("division_key"):
        records = []
        for _, row in group.iterrows():
            record = {
                "candidate_id": int(row["CandidateID"]),
                "candidate_name": str(row.get("CandidateName", "") or ""),
                "party": row.get("OfficialPartyCode", ""),
                "flow_party": rooms.get(int(row["CandidateID"]), row.get("OfficialPartyCode", "")),
                "category": str(row.get("ModelCategory", "") or "").strip().upper(),
                "subtype": str(row.get("CandidateSubtype", "") or ""),
                "subgroup": row.get("CandidateSubgroup", "UNRESOLVED"),
                "primary_votes": float(row["PrimaryVotes"]),
                "tpp_to_alp": pd.to_numeric(str(row.get("TPPToALP", "")).rstrip("%"), errors="coerce") / 100,
                "elected": str(row.get("Elected", "") or "").strip().upper() == "Y",
            }
            records.append(record)
            candidate_lookup[(division_key, record["candidate_id"])] = record
        roster[division_key] = records

    junior_shares = [9901 / (12572 + 9901)]  # AEC Farrer 2026 by-election
    for _, group in candidates[candidates.ModelCategory.eq("LNP")].groupby("division_key"):
        if set(group.OfficialPartyCode) == {"LP", "NP"}:
            junior_shares.append(float(group.PrimaryVotes.min() / group.PrimaryVotes.sum()))
    default_junior_share = median(junior_shares)

    rounds = pd.read_csv(ROUNDS_PATH)
    rounds["division_key"] = rounds["Electorate"].map(_division_key)
    eliminated_rounds = rounds[rounds["IsExcludedThisCount"].fillna(False).astype(bool)].copy()

    transfers = pd.read_csv(TRANSFERS_PATH)
    transfers["division_key"] = transfers["Electorate"].map(_division_key)
    transfer_groups = {
        (key, int(candidate_id), int(count)): group
        for (key, candidate_id, count), group in transfers.groupby(
            ["division_key", "EliminatedCandidateID", "CountNumber"]
        )
    }

    exact_transfers = {}
    candidate_profiles = {}
    for _, row in eliminated_rounds.iterrows():
        key = row["division_key"]
        candidate_id = int(row["CandidateID"])
        count = int(row["CountNumber"])
        group = transfer_groups.get((key, candidate_id, count))
        if group is None or group.empty:
            continue

        alive_ids = {
            int(value)
            for value in str(row.get("AliveCandidateIDsAfter", "") or "").split(">")
            if value.strip().isdigit()
        }
        coalition_count = sum(record["category"] == "LNP" for record in roster[key])
        alive_entities = set()
        for alive_id in alive_ids:
            record = candidate_lookup.get((key, alive_id))
            if not record or record["category"] not in PARTIES:
                continue
            alive_entities.add(
                _historical_entity(record, coalition_count)
            )

        distribution = defaultdict(float)
        for _, transfer in group.iterrows():
            recipient_id = int(transfer["RecipientCandidateID"])
            record = candidate_lookup.get((key, recipient_id))
            if not record or record["category"] not in PARTIES:
                continue
            entity = _historical_entity(record, coalition_count)
            distribution[entity] += float(transfer.get("TransferVotes", 0.0) or 0.0)

        total = sum(distribution.values())
        if total <= 0:
            continue
        normalised = {entity: value / total for entity, value in distribution.items()}
        exact_transfers[(key, candidate_id, frozenset(alive_entities))] = normalised
        candidate_profiles[(key, candidate_id)] = normalised

    return {
        "roster": roster,
        "default_junior_share": default_junior_share,
        "exact_transfers": exact_transfers,
        "candidate_profiles": candidate_profiles,
    }


def prospective_coalition_party(records, configured, state):
    if state in {"QLD", "NT"} or len(records) != 1:
        return None
    other = {"LP": "NP", "NP": "LP"}.get(records[0].get("party"))
    return other if pd.isna(configured) or configured in {"", other} else None


def _normalise(values: dict[str, float], alive: set[str]) -> dict[str, float]:
    filtered = {entity: max(float(values.get(entity, 0.0) or 0.0), 0.0) for entity in alive}
    total = sum(filtered.values())
    if total <= 0:
        return {entity: 1.0 / len(alive) for entity in alive}
    return {entity: value / total for entity, value in filtered.items()}


def _project_candidate_profile(
    profile: dict[str, float],
    alive: set[str],
    votes: dict[str, float],
) -> dict[str, float] | None:
    projected = defaultdict(float)
    alive_by_category = defaultdict(list)
    for entity in sorted(alive):
        alive_by_category[_entity_category(entity)].append(entity)

    for recipient, share in profile.items():
        if recipient in alive:
            projected[recipient] += share
            continue
        category = _entity_category(recipient)
        recipients = alive_by_category.get(category, [])
        if not recipients:
            continue
        denominator = sum(votes.get(entity, 0.0) for entity in recipients)
        for entity in recipients:
            fraction = votes.get(entity, 0.0) / denominator if denominator > 0 else 1.0 / len(recipients)
            projected[entity] += share * fraction

    if sum(projected.values()) <= 0:
        return None
    return _normalise(projected, alive)


def _split_category_weights(
    category_weights: dict[str, float],
    alive: set[str],
    votes: dict[str, float],
) -> dict[str, float]:
    result = defaultdict(float)
    by_category = defaultdict(list)
    for entity in sorted(alive):
        by_category[_entity_category(entity)].append(entity)
    for category, share in category_weights.items():
        recipients = by_category.get(category, [])
        if not recipients:
            continue
        denominator = sum(votes.get(entity, 0.0) for entity in recipients)
        for entity in recipients:
            fraction = votes.get(entity, 0.0) / denominator if denominator > 0 else 1.0 / len(recipients)
            result[entity] += share * fraction
    return _normalise(result, alive)


def _forced_share(keep, start, exclude) -> dict[str, float]:
    """Finish a count in which the `keep` parties are never excluded; exclude() moves one pile."""
    votes, alive, parcels = start
    while True:
        eligible = [entity for entity in alive if not _last_of(entity, alive, keep)]
        if not eligible:
            break
        eliminated = min(eligible, key=lambda entity: (votes.get(entity, 0.0), entity))
        alive_after = alive - {eliminated}
        weights = exclude(eliminated, votes, alive_after, parcels, False)[0]
        transfer = votes.pop(eliminated)
        for entity in alive_after:
            votes[entity] += transfer * weights.get(entity, 0.0)
        alive = alive_after
    totals = {party: sum(votes[e] for e in alive if _entity_category(e) == party) for party in keep}
    total = sum(totals.values())
    return {party: value / total if total > 0 else 0.0 for party, value in totals.items()}


def _last_of(entity, alive, keep) -> bool:
    """True when excluding this candidate would leave a protected party with nobody in the count."""
    party = _entity_category(entity)
    return party in keep and not any(_entity_category(other) == party for other in alive if other != entity)


def _selected(seat_row, params, key, coalition):
    status = seat_row.get("second_coalition_status")
    selected = params.get("_second_coalition_draw", {}).get(
        key, status in {"confirmed", "likely"} or (pd.isna(status) and len(coalition) > 1)
    )
    return selected


def _leakage(seat_row, coalition, selected):
    leakage = 0.0
    if len(coalition) == 2 and not selected:
        senior, junior = coalition
        flow = junior.get("tpp_to_alp", float("nan"))
        non_coalition = [party for party in PARTIES if party != "LNP"]
        remainder = sum(float(seat_row.get(party, 0)) for party in non_coalition)
        if pd.notna(flow) and remainder > 0:
            seat_row = seat_row.copy()
            leakage = seat_row["LNP"] * junior["primary_votes"] / (senior["primary_votes"] + junior["primary_votes"]) * flow
            seat_row["LNP"] -= leakage
            for party in non_coalition:
                seat_row[party] *= 1 + leakage / remainder
    return seat_row, leakage


def prepare_roster_primaries(seats, params, evidence, weights):
    """Apply existing missing-junior effects once, ahead of final calibration."""
    from .mrp import rake
    out = seats.copy()
    out["_applied_leakage"] = 0.
    roster = evidence["roster"]
    for idx, key in seats.division_key.items():
        records = [r for r in roster.get(key, []) if r["category"] == "LNP"]
        if len(records) != 2:
            continue
        records.sort(key=lambda r: (-r["primary_votes"], r["candidate_id"]))
        seat = seats.loc[idx]
        row, leakage = _leakage(seat, records, _selected(seat, params, key, records))
        out.loc[idx, PARTIES] = row[PARTIES].to_numpy(float)
        out.at[idx, "_applied_leakage"] = leakage
    out[PARTIES] = rake(seats[PARTIES].to_numpy(), out[PARTIES].to_numpy(), weights)
    return out


def run_candidate_irv_for_seat(
    seat_row: pd.Series,
    matrix_info: dict | None,
    params: dict,
    evidence: dict,
    apply_calibration: bool = True,
) -> tuple[dict, list[dict]]:
    key = str(seat_row.get("division_key", ""))
    from .pair_splits import active
    from .seat_pair_shifts import enabled
    shifts = params.get("origin_pair_shifts", {}).get(key, ()) if enabled(params) else ()
    legacy_splits = active(params)
    roster = evidence["roster"].get(key, [])
    by_category = defaultdict(list)
    for record in roster:
        by_category[record["category"]].append(record)
    coalition = sorted(by_category["LNP"], key=lambda rec: (-rec["primary_votes"], rec["candidate_id"]))
    selected = _selected(seat_row, params, key, coalition)
    if "_applied_leakage" in seat_row:
        leakage = seat_row["_applied_leakage"]
    else:
        seat_row, leakage = _leakage(seat_row, coalition, selected)
    if coalition and coalition[0].get("flow_party", coalition[0]["party"]) in {"LP", "NP"}:
        seat_row = seat_row.copy()
        seat_row["coalition_party"] = coalition[0].get("flow_party", coalition[0]["party"])
    base_result, base_trace = run_irv_for_seat(
        seat_row, matrix_info, params, apply_calibration=apply_calibration, forced=False
    )
    base_result["coalition_primary_leakage"] = leakage
    votes = {}
    names = {}
    coalition_senior = None
    coalition_split_source = ""
    subgroups = {}
    affiliations = {}
    flow_affiliations = {}
    ids = {}
    for party in PARTIES:
        total = float(seat_row.get(party, 0.0) or 0.0)
        if total <= 0:
            continue
        records = by_category[party]
        if not records:
            votes[party] = total
            continue
        split = party in SPLIT_CATEGORIES or (party == "LNP" and len(records) > 1)
        if party == "LNP":
            if split and not selected:
                records = [min(records, key=lambda rec: (-rec["primary_votes"], rec["candidate_id"]))]
                split = False
            national_fraction = seat_row.get("national_fraction")
            override = pd.notna(national_fraction)
            if selected and len(records) == 1:
                state = seat_row.get("state", (matrix_info or {}).get("state", ""))
                other = prospective_coalition_party(records, seat_row.get("second_coalition_party"), state)
                if other:
                    if not override:
                        junior_fraction = params.get("_default_junior_share", evidence.get("default_junior_share"))
                        if junior_fraction is not None:
                            national_fraction = junior_fraction if other == "NP" else 1 - junior_fraction
                    if pd.notna(national_fraction):
                        coalition_split_source = "roster split" if override else "default split"
                        override = True
                        records = [*records, {"candidate_id": -1, "candidate_name": "National" if other == "NP" else "Liberal",
                                              "party": other, "primary_votes": 0}]
                        split = True
            if split:
                coalition_split_source = coalition_split_source or ("roster split" if selected and override else "2025 split")
                records = sorted(records, key=lambda rec: (-rec["primary_votes"], rec["candidate_id"]))
                senior = records[0]
                if any(record["candidate_id"] == -1 for record in records):
                    senior = next(record for record in records if record["candidate_id"] != -1)
                coalition_senior = _candidate_entity(senior["candidate_id"], party)
        if not split:
            record = records[0]
            votes[party] = total
            if len(records) == 1:
                ids[party] = record["candidate_id"]
                names[party] = record["candidate_name"]
                flow_affiliations[party] = record.get("flow_party", record.get("party", "LNP"))
            continue
        roster_total = sum(record["primary_votes"] for record in records)
        for record in records:
            entity = _candidate_entity(record["candidate_id"], party)
            fraction = record["primary_votes"] / roster_total if roster_total else 1 / len(records)
            if party == "LNP" and override and selected:
                fraction = national_fraction if record.get("party") == "NP" else 1 - national_fraction
            votes[entity] = total * fraction
            names[entity] = record["candidate_name"]
            subgroups[entity] = record.get("subgroup", "")
            ids[entity] = record["candidate_id"]
            affiliations[entity] = record.get("party", "LNP")
            flow_affiliations[entity] = record.get("flow_party", affiliations[entity])

    origin_tracking = params.get("origin_tracking", False)
    if not origin_tracking and not any(":" in entity for entity in votes):
        base_result["candidate_mode"] = False
        base_result.update(forced_columns(seat_row, matrix_info, params, apply_calibration))
        base_result["winner_candidate"] = names.get(base_result["winner"], "")
        return base_result, base_trace

    total = sum(votes.values())
    votes = {entity: value / total for entity, value in votes.items()}
    alive = {entity for entity, value in votes.items() if value > 0}
    trace = []
    round_no = 1
    parcels = {}
    if origin_tracking:
        routes = evidence.get("origin_routes")
        if routes is None:
            routes = load_routes()
        detours = params.get("origin_detours", {}) if enabled(params) else {}
        detour = detours.get((matrix_info or {}).get("state"), detours.get("NAT"))
        if detour:
            share, n = detour
            routes = dict(routes)
            routes[("ON", "GRN", "ALP+LNP")] = ({"ALP":share,"LNP":1-share}, "direct", n)
        parcels = {entity: {entity: votes[entity]} for entity in alive}
        historical = {_historical_entity(record, len(coalition)): record["primary_votes"]
                      for record in roster}
        historical_total = sum(historical.values())
        anchor = (historical_total > 0 and set(historical) == alive
                  and all(abs(votes[e] - historical[e] / historical_total) <= .0005 for e in alive))
        preference_shocks = params.get("_forecast_shocks") or {}
        shocks = preference_shocks.get("origin")
        widths = preference_shocks.get("parcel_widths")

    matrix = (matrix_info or {}).get("matrix", {})
    seat_flows = (matrix_info or {}).get("seat_flows", {})
    seat_flow_evidence = (matrix_info or {}).get("seat_flow_evidence", {})

    def exclude(eliminated, votes, alive_after, parcels, origin_trace):
        """Shares of the excluded pile by recipient. Every reported count uses this one rule."""
        basis = "category_preference"
        weights = None
        diagnostic = {}

        other_coalition = next((entity for entity in sorted(alive_after)
                                if _entity_category(entity) == "LNP"), None)
        senior_first = eliminated == coalition_senior and other_coalition is not None
        if eliminated in ids and not senior_first:
            candidate_id = ids[eliminated]
            exact = evidence["exact_transfers"].get(
                (key, candidate_id, frozenset(alive_after))
            )
            if exact:
                weights = _normalise(exact, alive_after)
                basis = "exact_candidate_transfer"
            else:
                profile = evidence["candidate_profiles"].get((key, candidate_id))
                if profile and (_entity_category(eliminated) in SPLIT_CATEGORIES or
                                (eliminated.startswith("LNP:") and other_coalition)):
                    weights = _project_candidate_profile(profile, alive_after, votes)
                    if weights:
                        basis = "projected_candidate_transfer"

        if weights is None:
            eliminated_category = _entity_category(eliminated)
            category_recipients = alive_after - {other_coalition} if senior_first else alive_after
            alive_categories = sorted({_entity_category(entity) for entity in category_recipients})
            category_weights, diagnostic = get_preference_weights(
                elim_party=eliminated_category,
                alive_parties=alive_categories,
                aec_row=matrix.get(eliminated_category, {}),
                params=params,
                apply_calibration=apply_calibration,
                seat_state=(matrix_info or {}).get("state", "NAT"),
                division_key=key,
                seat_flows=seat_flows,
                seat_flow_evidence=seat_flow_evidence,
                aec_row_party=eliminated_category,
                seat_class=str(seat_row.get("classification", "") or ""),
                coalition_party=flow_affiliations.get(eliminated, seat_row.get("coalition_party", "LNP")),
                candidate_subgroup=subgroups.get(eliminated, ""),
                continuing_candidates=len(alive_after),
            )
            weights = _split_category_weights(category_weights, category_recipients, votes)
            basis = diagnostic.get("basis", basis)
            if senior_first:
                others = alive_after - {other_coalition}
                only_labor = others == {"ALP"}
                key_name = "COALITION_SENIOR_TO_OTHER_ALP_ONLY" if only_labor else "COALITION_SENIOR_TO_OTHER_WIDE"
                share = params.get("scalars", {}).get(key_name, .80 if only_labor else .55)
                residual = _normalise(weights, others)
                weights = {entity: (1 - share) * value for entity, value in residual.items()}
                weights[other_coalition] = share
                basis = "assumed_coalition_senior_first"
            diagnostic.update(assess_reliability(diagnostic))

        if basis in {'exact_candidate_transfer', 'projected_candidate_transfer'}:
            from .forecast_preferences import perturb
            weights = perturb(weights, eliminated, basis,
                              str(seat_row.get('classification', '') or ''), params)

        transfer = votes[eliminated]
        details = []
        if origin_tracking:
            parcel_transfers, details = move_parcels(
                parcels, eliminated, tuple(sorted(alive_after)), weights, routes,
                anchor=anchor and basis == "exact_candidate_transfer", shocks=shocks,
                constrain_total=basis == "interim_lnp_on",
                trace=origin_trace, widths=widths, pair_shifts=shifts, legacy_splits=legacy_splits,
            )
            weights = {entity: mass / transfer for entity, mass in parcel_transfers.items()}
        return weights, basis, diagnostic, transfer, details

    def snapshot():
        return dict(votes), set(alive), {entity: dict(pile) for entity, pile in parcels.items()}

    record_stages = params.get("_record_stages", False)
    stages = {}

    def recorded_field():
        ordered = sorted(alive, key=lambda entity: (-votes[entity], entity))
        total = sum(votes[entity] for entity in ordered)
        return tuple(
            (flow_affiliations[entity]
             if _entity_category(entity) == "LNP" and flow_affiliations.get(entity) in ("LP", "NP")
             else _entity_category(entity), votes[entity] / total)
            for entity in ordered
        )

    if record_stages:
        for n in (2, 3, 4):
            if len(alive) <= n:
                stages[n] = recorded_field()

    reported = reported_sets(params)
    audit_pairs = tuple(params.get("_audit_pairs", ()))
    sets = tuple(dict.fromkeys((*reported, *audit_pairs)))
    # Each reported pairing follows the real count until that count would exclude one of its parties.
    forced_starts = {}
    for keep in sets:
        absent = [party for party in keep if not any(_entity_category(entity) == party for entity in alive)]
        if absent and keep != FORCED_4CP:
            start_votes, start_alive, start_parcels = snapshot()
            start_votes.update(dict.fromkeys(absent, 0.0))
            start_parcels.update({party: {} for party in absent})
            forced_starts[keep] = start_votes, start_alive | set(absent), start_parcels

    while len(alive) > 2:
        if record_stages and len(alive) in (3, 4) and len(alive) not in stages:
            stages[len(alive)] = recorded_field()
        eliminated = min(alive, key=lambda entity: (votes.get(entity, 0.0), entity))
        alive_after = alive - {eliminated}
        for keep in sets:
            if keep not in forced_starts and _last_of(eliminated, alive, keep):
                forced_starts[keep] = snapshot()
        weights, basis, diagnostic, transfer, details = exclude(
            eliminated, votes, alive_after, parcels, params.get("_origin_trace", True))
        category_votes = defaultdict(float)
        category_flows = defaultdict(float)
        for entity in sorted(alive):
            category_votes[_entity_category(entity)] += votes[entity]
        for entity, share in weights.items():
            category_flows[_entity_category(entity)] += share
        trace.append(
            {
                "round": round_no,
                "division": seat_row["division"],
                "division_key": key,
                "eliminated": _entity_category(eliminated),
                "eliminated_candidate": names.get(eliminated, ""),
                "eliminated_entity": eliminated,
                "coalition_split_source": coalition_split_source,
                "eliminated_subgroup": subgroups.get(eliminated, ""),
                "transfer": transfer,
                "alive_after": "+".join(sorted(_entity_category(entity) for entity in alive_after)),
                "alive_candidates_after": "+".join(sorted(names.get(entity, entity) for entity in alive_after)),
                **diagnostic,
                "basis": basis,
                **({"parcel_transfers": details} if details else {}),
                "missing": "+".join(diagnostic.get("missing", [])),
                **{party: category_votes[party] for party in PARTIES},
                **{f"{party}_flow": category_flows[party] for party in PARTIES},
            }
        )
        votes[eliminated] = 0.0
        for entity in alive_after:
            votes[entity] += transfer * weights.get(entity, 0.0)
        alive = alive_after
        round_no += 1

    if record_stages and 2 not in stages:
        stages[2] = recorded_field()
    final = sorted(alive, key=lambda entity: (-votes[entity], entity))
    final_total = sum(votes[entity] for entity in final)
    winner_entity = final[0]
    runner_entity = final[1] if len(final) > 1 else ""
    forced = {}
    origin_pairs = {}
    for keep in sets:
        start = forced_starts.get(keep) or snapshot()
        forced[keep] = _forced_share(keep, start, exclude)
        if keep in audit_pairs:
            origin_pairs[keep] = start[2]
    if audit_pairs:
        base_result["_origin_pairs"] = origin_pairs
    base_result.update(
        {
            "candidate_mode": True,
            "coalition_split_source": coalition_split_source,
            "winner": _entity_category(winner_entity),
            "runner_up": _entity_category(runner_entity),
            "winner_candidate": names.get(winner_entity, ""),
            "runner_up_candidate": names.get(runner_entity, ""),
            "winner_pct": votes[winner_entity] / final_total,
            "runner_up_pct": votes.get(runner_entity, 0.0) / final_total,
            "final_two": "+".join(sorted(_entity_category(entity) for entity in final)),
            "elimination_order": ">".join(row["eliminated"] for row in trace),
            "candidate_elimination_order": ">".join(row["eliminated_entity"] for row in trace),
            **{f"{party}_final": sum(votes[entity] for entity in final if _entity_category(entity) == party)
               / final_total for party in PARTIES},
            **name_forced(*(forced[keep] for keep in reported)),
        }
    )
    base_result.update({f"recorded_stage{n}": field for n, field in stages.items()})
    return base_result, trace


def run_candidate_irv_all(
    seats: pd.DataFrame,
    matrices: dict[str, dict],
    params: dict,
    evidence: dict,
    apply_calibration: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    results = []
    traces = []
    for _, row in seats.iterrows():
        result, trace = run_candidate_irv_for_seat(
            row,
            matrices.get(row.get("division_key", row["division"])),
            params,
            evidence,
            apply_calibration,
        )
        results.append(result)
        traces.extend(trace)
    return pd.DataFrame(results), pd.DataFrame(traces)
