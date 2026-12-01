import pandas as pd
import pytest

from SRC import loaders
from SRC.constants import PARTIES
from SRC.irv import apply_statewide_primary_adjustment, calibration_weights
from SRC.senate_scenario import continuing_seats


def test_stress_calibration_keeps_act_one_nation_absent():
    params = loaders.load_params()
    seats = loaders.load_seat_metadata()
    targets = dict(zip(PARTIES, [27, 21, 13, 28, 5.5, 5.5]))
    adjusted = apply_statewide_primary_adjustment(
        seats, targets, loaders.load_partisan_vote_index(params), params,
        loaders.load_baseline_results_by_seat(), loaders.load_baseline_primary_by_state(),
    )
    weights = calibration_weights(adjusted)
    national = dict(zip(PARTIES, weights @ adjusted[PARTIES].to_numpy() * 100))
    assert national == pytest.approx(targets, abs=1e-7)
    assert adjusted.loc[adjusted.state.eq("ACT"), "ON"].eq(0).all()


def test_calibration_is_turnout_weighted():
    seats = loaders.load_seat_metadata()
    assert seats["formal_votes"].notna().all()
    assert seats["formal_votes"].sum() == pytest.approx(15_490_236)
    params = loaders.load_params()
    targets = dict(zip(PARTIES, [34.56, 31.82, 12.2, 6.4, 7.27, 7.75]))
    adjusted = apply_statewide_primary_adjustment(
        seats, targets, loaders.load_partisan_vote_index(params), params,
        loaders.load_baseline_results_by_seat(), loaders.load_baseline_primary_by_state(),
    )
    weighted = calibration_weights(adjusted) @ adjusted[PARTIES].to_numpy() * 100
    assert dict(zip(PARTIES, weighted)) == pytest.approx(targets, abs=1e-7)
    # Equal-seat means legitimately differ from national shares.
    assert abs(adjusted["ALP"].mean() * 100 - 34.56) > 0.05


def test_unknown_and_missing_params_raise(monkeypatch):
    original = loaders._read_csv("PARAMS.csv", header=None)

    def load(rows):
        monkeypatch.setattr(loaders, "_read_csv", lambda *args, **kwargs: rows)
        loaders.load_params()

    wrong = original.copy()
    wrong.loc[wrong[0].eq("POOL_SHRINKAGE_K"), 0] = "POOL_SHRINKG_K"
    with pytest.raises(ValueError, match="Unknown PARAMS key: POOL_SHRINKG_K"):
        load(wrong)
    with pytest.raises(ValueError, match="Missing PARAMS keys: POOL_SHRINKAGE_K"):
        load(original[~original[0].eq("POOL_SHRINKAGE_K")])


def test_continuing_senate_uses_2025_state_cohort():
    continuing = continuing_seats()
    totals = pd.DataFrame(continuing).sum(axis=1).to_dict()
    assert totals == dict(ALP=14, LNP=12, GRN=6, ON=3, IND=0, OTH=1)
    assert sum(totals.values()) == 36
    assert all(not sum(continuing[state].values()) for state in ("ACT", "NT"))


def test_archived_house_snapshot_still_loads(monkeypatch):
    monkeypatch.setattr(loaders, "RAW_DIR", loaders.ROOT / "data/legacy_app")
    params = loaders.load_params(legacy=True)
    seats = loaders.load_seat_metadata()
    targets = dict(zip(PARTIES, [34.56, 31.82, 12.2, 6.4, 7.27, 7.75]))
    adjusted = apply_statewide_primary_adjustment(
        seats, targets, loaders.load_partisan_vote_index(params), params,
        loaders.load_baseline_results_by_seat(), loaders.load_baseline_primary_by_state(),
    )
    assert adjusted.ON.gt(0).any()
    assert adjusted[PARTIES].sum(axis=1).tolist() == pytest.approx([1.0] * len(seats))
