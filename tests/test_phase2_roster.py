from SRC.candidate_irv import load_candidate_irv_evidence, run_candidate_irv_for_seat
from SRC.loaders import load_params, load_preference_matrices, load_seat_metadata


def test_farrer_and_new_england_carry_current_one_nation_incumbency():
    seats = load_seat_metadata().set_index("division_key")
    assert seats.loc[["FARRER", "NEW ENGLAND"], "held_by"].tolist() == ["ON", "ON"]
    assert seats.loc[["FARRER", "NEW ENGLAND"], "on_incumbent"].all()
    assert seats.loc[["FARRER", "NEW ENGLAND"], "on_contests"].all()


def test_prospective_candidate_remains_single_until_selected():
    seat = load_seat_metadata().query("division_key == 'FARRER'").iloc[0].copy()
    params = load_params()
    evidence = load_candidate_irv_evidence()
    matrices = load_preference_matrices()
    seat[["ALP", "LNP", "GRN", "ON", "IND", "OTH"]] = [.2, .25, .14, .22, .19, 0]
    _, without = run_candidate_irv_for_seat(seat, matrices["FARRER"], params, evidence)
    _, with_national = run_candidate_irv_for_seat(
        seat, matrices["FARRER"], dict(params, _second_coalition_draw={"FARRER": True}), evidence
    )
    assert all(row["eliminated_entity"] != "LNP:-1" for row in without)
    assert with_national[0]["eliminated_entity"] == "LNP:-1"
    assert abs(with_national[0]["transfer"] - .25 * seat.national_fraction) < 1e-12


def test_senior_first_flow_uses_explicit_labor_only_parameter():
    import pandas as pd
    import pytest

    seat = pd.Series(dict(division="Example", division_key="EXAMPLE", ALP=.56, LNP=.36, OTH=.08))
    records = [
        dict(candidate_id=1, candidate_name="Liberal", category="LNP", party="LP", primary_votes=60),
        dict(candidate_id=2, candidate_name="National", category="LNP", party="NP", primary_votes=40),
        dict(candidate_id=3, candidate_name="Other", category="OTH", primary_votes=100),
    ]
    evidence = {
        "roster": {"EXAMPLE": records},
        "exact_transfers": {("EXAMPLE", 3, frozenset({"ALP", "LNP:1", "LNP:2"})): {"LNP:2": 1.0}},
        "candidate_profiles": {},
    }
    for share in (.65, .8, .95):
        params = {"scalars": {"COALITION_SENIOR_TO_OTHER_ALP_ONLY": share}}
        result, trace = run_candidate_irv_for_seat(seat, None, params, evidence)
        assert trace[1]["basis"] == "assumed_coalition_senior_first"
        assert trace[1]["LNP_flow"] == share
        assert result["LNP_final"] == pytest.approx(.224 + share * .216)


def test_coalition_only_primary_can_finish_with_two_coalition_candidates():
    seats = load_seat_metadata()
    seat = seats.query("division_key == 'BENDIGO'").iloc[0].copy()
    seat["second_coalition_status"] = "confirmed"
    seat[["ALP", "LNP", "GRN", "ON", "IND", "OTH"]] = [0, 1, 0, 0, 0, 0]
    result, _ = run_candidate_irv_for_seat(
        seat, load_preference_matrices()["BENDIGO"], load_params(), load_candidate_irv_evidence()
    )
    assert result["final_two"] == "LNP+LNP"
    assert result["winner_candidate"] == "Andrew Lethlean"
    assert result["LNP_final"] == 1
