"""Reported two-party figures come from the same count that picks the winner."""
import numpy as np

from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.forecast_engine import count
from SRC.irv import apply_statewide_primary_adjustment
from SRC.loaders import (load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
                         load_partisan_vote_index, load_preference_matrices, load_seat_metadata)

TARGETS = dict(ALP=25.77, LNP=23.05, GRN=13.65, ON=25.95, IND=5.5, OTH=6.08)  # 3 December 2026 release
PAIRS = (("ALP+LNP", "ALP_2PP", "LNP_2PP"), ("ALP+ON", "ALP_ON_2CP", "ON_ALP_2CP"))


def counted(**changes):
    params = {**load_params(), "_origin_trace": False, **changes}
    seats = apply_statewide_primary_adjustment(
        load_seat_metadata(), TARGETS, load_partisan_vote_index(params), params=params,
        baseline_results_by_seat=load_baseline_results_by_seat(),
        baseline_primary_by_state=load_baseline_primary_by_state())
    return count(seats, load_preference_matrices(), params, load_candidate_irv_evidence())


def check(result):
    for final, labor, other in PAIRS:
        seats = result[result.final_two.eq(final)]
        assert len(seats)
        np.testing.assert_allclose(seats[labor], seats.ALP_final, atol=1e-12)
        assert (seats[labor].gt(.5) == seats.winner.eq("ALP")).all()
        np.testing.assert_allclose(result[labor] + result[other], 1, atol=1e-12)
    three = result[[f"ALP_LNP_ON_3CP_{p}" for p in ("ALP", "LNP", "ON")]]
    np.testing.assert_allclose(three.sum(axis=1), 1, atol=1e-12)


def test_reported_pair_matches_the_count_with_parcels():
    check(counted())


def test_reported_pair_matches_the_count_without_parcels():
    check(counted(origin_tracking=0))


def test_one_nation_figure_exists_where_it_does_not_stand():
    bean = counted().set_index("division").loc["Bean"]
    assert bean.ON_primary == 0
    assert 0 < bean.ON_ALP_2CP < 1
