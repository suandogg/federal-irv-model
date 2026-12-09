import pytest
import pandas as pd

import SRC.loaders as loaders
from SRC.constants import PARTIES
from SRC.irv import apply_statewide_primary_adjustment
from SRC.loaders import load_params, load_partisan_vote_index, load_seat_metadata


DEFAULT_TARGETS = {
    "ALP": 34.56,
    "LNP": 31.82,
    "GRN": 12.20,
    "ON": 6.40,
    "IND": 7.27,
    "OTH": 7.75,
}


def test_partisan_vote_index_is_keyed_to_all_electorates():
    pvi = load_partisan_vote_index(load_params())

    assert len(pvi) == 150
    assert pvi["division_key"].nunique() == 150


def test_wentworth_uses_its_named_calculation_row():
    params = dict(load_params(), pvi_file="PARTISAN_VOTE_INDEX_2025_ONLY.csv")
    pvi = load_partisan_vote_index(params).set_index("division_key")
    wentworth = pvi.loc["WENTWORTH"]

    candidates = loaders.load_candidate_classification()
    local = candidates[candidates.Electorate.eq("Wentworth")]
    for party in PARTIES:
        local_share = local.loc[local.ModelCategory.eq(party), "PrimaryVotes"].sum() / local.PrimaryVotes.sum()
        national_share = candidates.loc[candidates.ModelCategory.eq(party), "PrimaryVotes"].sum() / candidates.PrimaryVotes.sum()
        if party == "ON":
            from math import log
            expected = log(local_share / (1 - local_share)) - log(national_share / (1 - national_share))
        else:
            expected = local_share - national_share
        assert wentworth[party] == pytest.approx(expected)


def test_forecast_leans_blend_2025_and_2022_notional_75_25():
    """D-005: ALP, LNP and GRN leans are 0.75 x 2025 + 0.25 x 2022 notional; IND, ON and OTH are 2025."""
    latest = pd.read_csv(loaders.RAW_DIR / "PARTISAN_VOTE_INDEX_2025_ONLY.csv").set_index("Division")
    blended = pd.read_csv(loaders.RAW_DIR / "PARTISAN_VOTE_INDEX.csv").set_index("Division")
    notional = pd.read_csv(loaders.RAW_DIR.parent / "phase2/notional_2022_alp_lnp_grn.csv").set_index("Division")
    national = notional.loc["_NATIONAL_2022"]
    for party in ["ALP", "LNP", "GRN"]:
        lean22 = notional[party].drop("_NATIONAL_2022") - national[party]
        expected = 0.75 * latest[party] + 0.25 * lean22.reindex(latest.index)
        assert blended[party].to_numpy() == pytest.approx(expected.to_numpy(), abs=1e-6)
    for column in ["IND", "ON_LOGIT_PVI", "OTH"]:
        assert blended[column].to_numpy() == pytest.approx(latest[column].to_numpy())
    # Spot check against the pre-December release (75/25): Adelaide ALP lean 10.79 points.
    assert blended.at["Adelaide", "ALP"] == pytest.approx(0.1079, abs=5e-4)


def test_on_logit_pvi_comes_from_authoritative_partisan_tab(monkeypatch, tmp_path):
    (tmp_path / "PARTISAN_VOTE_INDEX.csv").write_text(
        "Division,State,ALP,LNP,GRN,ON_LOGIT_PVI,IND,OTH\n"
        "Example,NSW,0.1,0.2,0.3,-1.25,0.4,0.5\n"
    )
    # A conflicting legacy source must have no effect on production loading.
    (tmp_path / "LOGIT_PVI.csv").write_text(
        ",ON\nDivision,Primary PVI\nExample,9.0\n"
    )
    monkeypatch.setattr(loaders, "RAW_DIR", tmp_path)

    pvi = loaders.load_partisan_vote_index(
        {"primary_model": {"use_logit": {"ON": True}}}
    ).set_index("division_key")

    assert pvi.loc["EXAMPLE", "ON"] == pytest.approx(-1.25)


def test_default_wentworth_primary_is_not_replaced_by_national_pattern():
    params = load_params()
    seats = load_seat_metadata()
    pvi = load_partisan_vote_index(params)
    adjusted = apply_statewide_primary_adjustment(
        seats,
        DEFAULT_TARGETS,
        pvi,
        params=params,
    )
    wentworth = adjusted.set_index("division_key").loc["WENTWORTH"]

    assert 13.0 < wentworth["ALP"] * 100 < 18.0
    assert wentworth["IND"] * 100 > 20.0
    assert sum(wentworth[party] for party in PARTIES) == pytest.approx(1.0)


def test_grn_and_ind_preserve_seat_baselines_and_apply_only_national_swing():
    seats = pd.DataFrame(
        [
            {
                "division": "Example",
                "division_key": "EXAMPLE",
                "held_by": "IND",
                "ind_candidate_status": "Incumbent",
                "ind_swing_responsiveness": float("nan"),
                **{party: 1 / len(PARTIES) for party in PARTIES},
            }
        ]
    )
    pvi_values = {party: 0.0 for party in PARTIES}
    pvi_values.update({"GRN": 0.18, "IND": 0.33})
    pvi = pd.DataFrame([{"division_key": "EXAMPLE", **pvi_values}])
    baseline = pd.DataFrame(
        [{"division_key": "EXAMPLE", "GRN_primary": 30.0, "IND_primary": 40.0}]
    )
    baseline_national = {"National": {"GRN": 12.0, "IND": 7.0}}
    params = {
        "primary_model": {
            "a": {"GRN": 0.8, "IND": 0.7},
            "use_logit": {},
        }
    }

    unchanged = apply_statewide_primary_adjustment(
        seats,
        {"ALP": 30, "LNP": 30, "GRN": 12, "ON": 10, "IND": 7, "OTH": 11},
        pvi,
        params=params,
        baseline_results_by_seat=baseline,
        baseline_primary_by_state=baseline_national,
        iterations=0,
    ).iloc[0]
    swung = apply_statewide_primary_adjustment(
        seats,
        {"ALP": 28, "LNP": 28, "GRN": 14, "ON": 10, "IND": 9, "OTH": 11},
        pvi,
        params=params,
        baseline_results_by_seat=baseline,
        baseline_primary_by_state=baseline_national,
        iterations=0,
    ).iloc[0]

    assert unchanged["GRN"] == pytest.approx(0.30)
    assert unchanged["IND"] == pytest.approx(0.40)
    assert swung["GRN"] == pytest.approx(0.30 + 0.8 * 0.02)
    assert swung["IND"] == pytest.approx(0.40 + 0.5 * 0.02)
    assert sum(swung[party] for party in PARTIES) == pytest.approx(1.0)


def test_ind_responsiveness_override_uses_its_own_division_status():
    seats = pd.DataFrame([
        dict(division_key='ABSENT', ind_candidate_status='NONE',
             ind_swing_responsiveness=0.8, **dict.fromkeys(PARTIES, 1 / 6)),
        dict(division_key='ACTIVE', ind_candidate_status='NEW',
             ind_swing_responsiveness=0.5, **dict.fromkeys(PARTIES, 1 / 6)),
    ])
    pvi = pd.DataFrame([
        dict(division_key=key, **dict.fromkeys(PARTIES, 0.0))
        for key in seats.division_key
    ])
    baseline = pd.DataFrame({'division_key': seats.division_key, 'IND_primary': [0, 8]})
    targets = dict(zip(PARTIES, [35, 30, 10, 10, 10, 5]))

    for ordered_seats in (seats, seats.iloc[::-1]):
        projected = apply_statewide_primary_adjustment(
            ordered_seats, targets, pvi, baseline_results_by_seat=baseline,
            baseline_primary_by_state={'National': {'IND': 6}},
            iterations=0,
        ).set_index('division_key')
        assert projected.at['ABSENT', 'IND'] == 0
        assert projected.at['ACTIVE', 'IND'] == pytest.approx(0.08)
