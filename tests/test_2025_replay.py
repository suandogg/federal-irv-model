import pandas as pd
import pytest

from SRC.constants import PARTIES
from SRC.forecast_engine import count
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.irv import apply_statewide_primary_adjustment
from SRC.loaders import (
    RAW_DIR, division_key, load_baseline_primary_by_state, load_baseline_results_by_seat,
    load_params, load_partisan_vote_index, load_preference_matrices, load_seat_metadata,
)


@pytest.mark.parametrize("origin_tracking",[0,1])
def test_replay_2025_seat_primaries_and_winners(origin_tracking):
    params = load_params()
    params["origin_tracking"] = origin_tracking
    params["on_geography_b"] = 1.0
    # Reconstructing the 2025 result needs the 2025 House geography itself.
    params["on_senate_adjust"] = False
    params["grn_pvi_persistence"] = 1.0
    params["pvi_file"] = "PARTISAN_VOTE_INDEX_2025_ONLY.csv"  # replay uses 2025-only leans
    params["seat_adjustments"] = []  # 2028 retirement and first re-election effects do not apply to 2025
    params.pop("mrp_settings", None)  # 2026 MRP releases postdate the 2025 election
    params["origin_pair_splits"] = []  # surge-era pair splits (OTM-030/031) do not apply to the 2025 replay
    candidates = pd.read_csv(RAW_DIR / "CANDIDATE_CLASSIFICATION.csv")
    candidates["division_key"] = candidates.Electorate.map(division_key)
    votes = candidates.groupby(["division_key", "ModelCategory"]).PrimaryVotes.sum().unstack(fill_value=0)
    national_votes = votes[PARTIES].sum()
    historical_targets = (100 * national_votes / national_votes.sum()).to_dict()
    projected = apply_statewide_primary_adjustment(
        load_seat_metadata(use_roster=False), historical_targets, load_partisan_vote_index(params),
        params=params, baseline_results_by_seat=load_baseline_results_by_seat(),
        baseline_primary_by_state=load_baseline_primary_by_state(),
    )
    results = count(projected, load_preference_matrices(), params, load_candidate_irv_evidence())
    actual = votes[PARTIES].div(votes.sum(axis=1), axis=0)
    assert len(projected) == len(results) == len(actual) == 150
    errors = projected.set_index("division_key")[PARTIES].sub(actual).abs().max(axis=1)
    actual_winners = candidates[candidates.Elected.eq("Y")].set_index("division_key").ModelCategory
    predicted_winners = results.set_index("division_key").winner.reindex(actual_winners.index)
    mismatches = set(actual_winners.index[predicted_winners.ne(actual_winners)])
    assert errors.le(.005).all() and not mismatches, (
        f"Primary errors above 0.5 pp: {errors[errors.gt(.005)].to_dict()}; "
        f"unexpected winner differences: {sorted(mismatches)}"
    )

    actual_candidates = candidates[candidates.Elected.eq("Y")].set_index("division_key").CandidateName
    predicted_candidates = results.set_index("division_key").winner_candidate.reindex(actual_candidates.index)
    assert predicted_candidates.eq(actual_candidates).all(), predicted_candidates[predicted_candidates.ne(actual_candidates)].to_dict()
