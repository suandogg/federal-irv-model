import csv
import unittest

import numpy as np
import pandas as pd

from SRC.constants import DEFAULT_RETIREMENT_PENALTY_PP, DEFAULT_SOPHOMORE_BONUS_PP, PARTIES
from SRC.irv import apply_statewide_primary_adjustment, calibration_weights
from SRC.loaders import (RAW_DIR, division_key, load_baseline_primary_by_state, load_baseline_results_by_seat,
                         load_params, load_partisan_vote_index, load_seat_metadata)
from SRC.seat_adjustments import apply_seat_adjustments, load_seat_adjustments, requested_pp

TARGETS = {"ALP": 26.76, "LNP": 22.27, "GRN": 13.45, "ON": 26.32, "IND": 5.6, "OTH": 5.6}


class SeatAdjustmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = {k: v for k, v in load_params().items() if k != "mrp_settings"}  # MRP off: tests check seat adjustments alone
        cls.seats = load_seat_metadata()
        cls.args = (cls.seats, TARGETS, load_partisan_vote_index(cls.params))
        cls.kw = dict(baseline_results_by_seat=load_baseline_results_by_seat(),
                      baseline_primary_by_state=load_baseline_primary_by_state())

    def build(self, **overrides):
        return apply_statewide_primary_adjustment(*self.args, params={**self.params, **overrides}, **self.kw)

    def test_file_matches_rules_and_roster(self):
        rows = self.params["seat_adjustments"]
        self.assertEqual(self.params["retirement_penalty_pp"], DEFAULT_RETIREMENT_PENALTY_PP)
        self.assertEqual(self.params["sophomore_bonus_pp"], DEFAULT_SOPHOMORE_BONUS_PP)
        self.assertFalse({row["division_key"] for row in rows} - set(self.seats.division_key))
        self.assertNotIn("IND", {row["party"] for row in rows})
        # Every 2025 winner who was not the sitting member is a first re-election, bar the listed exceptions.
        new = {r["Electorate"] for r in csv.DictReader(open(RAW_DIR / "CANDIDATE_CLASSIFICATION.csv"))
               if r["Election"] == "2025" and r["Elected"] == "Y" and r["HistoricElected"] == "N"
               and r["ModelCategory"] != "IND"}
        sophomores = {row["division"] for row in rows if row["first_re_election"]}
        self.assertEqual(new - sophomores, {"Goldstein"})
        self.assertEqual(sophomores - new, {"Farrer"})
        roster = {r["division"]: r for r in csv.DictReader(open(RAW_DIR / "ROSTER_2028.csv"))}
        retiring = {(d, r["current_holder_party"]) for d, r in roster.items() if r["retiring"] == "yes"}
        self.assertLessEqual(retiring, {(row["division"], row["party"]) for row in rows if row["retiring_incumbent"]})

    def test_row_values_override_defaults(self):
        row = dict(enabled=True, retiring_incumbent=True, first_re_election=True,
                   retirement_penalty_pp=2.0, sophomore_bonus_pp=None, manual_adjustment_pp=.5)
        self.assertAlmostEqual(requested_pp(row, 1.0, 1.5), -2.0 + 1.5 + .5)
        self.assertEqual(requested_pp({**row, "enabled": False}, 1.0, 1.0), 0.0)

    def test_simultaneous_balance_and_structural_zeros(self):
        seats = pd.DataFrame([{"division_key": "X", "ALP": .4, "LNP": .3, "GRN": .1, "ON": .2, "IND": 0.0, "OTH": 0.0}])
        rows = [dict(division_key="X", party="ALP", enabled=True, retiring_incumbent=False, first_re_election=True,
                     retirement_penalty_pp=None, sophomore_bonus_pp=None, manual_adjustment_pp=None),
                dict(division_key="X", party="IND", enabled=True, retiring_incumbent=False, first_re_election=True,
                     retirement_penalty_pp=None, sophomore_bonus_pp=None, manual_adjustment_pp=None)]
        out = apply_seat_adjustments(seats, rows, 1.0, 1.0).iloc[0]
        self.assertAlmostEqual(out[list(PARTIES)].sum(), 1.0)
        self.assertAlmostEqual(out.ALP, .41)
        self.assertEqual((out.IND, out.OTH), (0.0, 0.0))  # a non-contesting party is never introduced
        self.assertAlmostEqual(out.LNP / out.ON, 1.5)       # the balancing movement is proportional

    def test_builder_moves_seats_and_keeps_national_targets(self):
        base, adjusted = self.build(seat_adjustments=[]), self.build()
        weights = calibration_weights(adjusted)
        target = pd.Series(TARGETS) / sum(TARGETS.values())
        np.testing.assert_allclose(weights @ adjusted[list(PARTIES)].to_numpy(), target[list(PARTIES)], atol=1e-8)
        by_key = lambda frame: frame.set_index("division_key")
        alp = by_key(adjusted).ALP - by_key(base).ALP
        lnp = by_key(adjusted).LNP - by_key(base).LNP
        self.assertGreater(alp[division_key("Menzies")], .007)       # Labor first re-election
        self.assertLess(lnp[division_key("Capricornia")], -.007)     # retiring Coalition member
        self.assertGreater(by_key(adjusted).ON[division_key("Farrer")], by_key(base).ON[division_key("Farrer")])
        untouched = {row["division_key"] for row in self.params["seat_adjustments"]}
        others = alp.drop(index=list(untouched))
        self.assertLess(others.abs().max(), .003)                    # elsewhere only the recalibration (max 0.21 pp)

    def test_effect_uncertainty_defaults_load_without_sheet_rows(self):
        from SRC.forecast_params import load_forecast_params
        settings, _ = load_forecast_params()
        self.assertEqual((settings["RETIREMENT_EFFECT_SD_PP"], settings["SOPHOMORE_EFFECT_SD_PP"]), (.3, .3))

    def test_legacy_builder_has_no_adjustments(self):
        self.assertEqual(load_params(legacy=True)["seat_adjustments"], [])


if __name__ == "__main__":
    unittest.main()
