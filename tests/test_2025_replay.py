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
from SRC.senate_scenario import DEFAULT_HOUSE_PRIMARY


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="F1 candidate-category rebuild and candidate-level Coalition counts are pending",
)
def test_replay_2025_seat_primaries_and_winners():
    params = load_params()
    params["on_geography_b"] = 1.0
    projected = apply_statewide_primary_adjustment(
        load_seat_metadata(), DEFAULT_HOUSE_PRIMARY, load_partisan_vote_index(params),
        params=params, baseline_results_by_seat=load_baseline_results_by_seat(),
        baseline_primary_by_state=load_baseline_primary_by_state(),
    )
    results = count(projected, load_preference_matrices(), params, load_candidate_irv_evidence())
    candidates = pd.read_csv(RAW_DIR / "CANDIDATE_CLASSIFICATION.csv")
    candidates["division_key"] = candidates.Electorate.map(division_key)
    categories = {
        "ALP": "ALP", "LP": "LNP", "NP": "LNP", "LNP": "LNP", "CLP": "LNP",
        "GRN": "GRN", "GVIC": "GRN", "ON": "ON", "IND": "IND",
    }
    candidates["category"] = candidates.OfficialPartyCode.map(categories).fillna("OTH")
    votes = candidates.groupby(["division_key", "category"]).PrimaryVotes.sum().unstack(fill_value=0)
    actual = votes[PARTIES].div(votes.sum(axis=1), axis=0)
    assert len(projected) == len(results) == len(actual) == 150
    errors = projected.set_index("division_key")[PARTIES].sub(actual).abs().max(axis=1)
    actual_winners = candidates[candidates.Elected.eq("Y")].set_index("division_key").category
    predicted_winners = results.set_index("division_key").winner.reindex(actual_winners.index)
    # Test B missed Bullwinkel even with exact primaries and separate Coalition candidates.
    winner_exceptions = {"BULLWINKEL"}
    mismatches = set(actual_winners.index[predicted_winners.ne(actual_winners)]) - winner_exceptions
    assert errors.le(.005).all() and not mismatches, (
        f"Primary errors above 0.5 pp: {errors[errors.gt(.005)].to_dict()}; "
        f"unexpected winner differences: {sorted(mismatches)}"
    )
