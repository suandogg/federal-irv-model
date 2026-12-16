import unittest

from SRC.geography_trials import GRN_PERSISTENCE, bachelor_deviation_by_key, senate_factor_by_key, with_trials
from SRC.irv import apply_statewide_primary_adjustment
from SRC.loaders import (load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
                         load_partisan_vote_index, load_seat_metadata)

TARGETS = {"ALP": 26.76, "LNP": 22.27, "GRN": 13.45, "ON": 26.32, "IND": 5.6, "OTH": 5.6}


class GeographyTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load_params()
        cls.args = (load_seat_metadata(), TARGETS, load_partisan_vote_index(cls.params))
        cls.kw = dict(baseline_results_by_seat=load_baseline_results_by_seat(),
                      baseline_primary_by_state=load_baseline_primary_by_state())

    def run_with(self, grn=False, edu=False, sen=False):
        return apply_statewide_primary_adjustment(*self.args, params=with_trials(self.params, grn, edu, sen), **self.kw)

    def test_defaults_are_senate_and_greens_on(self):
        self.assertTrue(self.params["on_senate_adjust"])
        self.assertEqual(self.params["grn_pvi_persistence"], GRN_PERSISTENCE)
        default = apply_statewide_primary_adjustment(*self.args, params=self.params, **self.kw)
        self.assertTrue(default.equals(self.run_with(grn=True, sen=True)))

    def test_legacy_builder_keeps_earlier_geography(self):
        legacy = load_params(legacy=True)
        self.assertFalse(legacy["on_senate_adjust"])
        self.assertEqual(legacy["grn_pvi_persistence"], 1.0)

    def test_bachelor_covers_all_divisions(self):
        keys = set(self.args[0]["division_key"])
        self.assertFalse(keys - set(bachelor_deviation_by_key()))

    def test_greens_trial_flattens_greens(self):
        base, trial = self.run_with(), self.run_with(grn=True)
        self.assertLess(trial["GRN"].std(), base["GRN"].std())
        self.assertEqual(GRN_PERSISTENCE, 0.90)

    def test_education_trial_lowers_on_in_high_degree_seats(self):
        base, trial = self.run_with(), self.run_with(edu=True)
        dev = base["division_key"].map(bachelor_deviation_by_key())
        change = trial["ON"] - base["ON"]
        self.assertLess(change.corr(dev), 0)

    def test_senate_factor_covers_all_divisions(self):
        keys = set(self.args[0]["division_key"])
        self.assertFalse(keys - set(senate_factor_by_key()))

    def test_senate_trial_follows_factor(self):
        base, trial = self.run_with(), self.run_with(sen=True)
        fac = base["division_key"].map(senate_factor_by_key())
        self.assertGreater((trial["ON"] - base["ON"]).corr(fac), 0.5)
        page = base.index[base["division_key"].eq("PAGE")][0]
        self.assertGreater(trial.at[page, "ON"], base.at[page, "ON"])

    def test_senate_trial_keeps_house_geography_where_independent_recontests(self):
        seats = self.args[0].copy()
        recontest = seats["ind_candidate_status"].astype(str).str.upper().isin(["INCUMBENT", "ESTABLISHED"])
        # Make the original repeat-candidacy premise explicit, including non-holders.
        seats.loc[recontest, "ind_candidate_status_override"] = (
            seats.loc[recontest, "ind_candidate_status"].str.upper()
        )
        base, trial = (
            apply_statewide_primary_adjustment(
                seats, *self.args[1:], params=with_trials(self.params, False, False, sen), **self.kw
            ) for sen in (False, True)
        )
        self.assertTrue(recontest.any())
        # Only calibration rescaling moves these seats: their ON relative to target barely changes.
        rel_change = (trial.loc[recontest, "ON"] / base.loc[recontest, "ON"])
        self.assertLess(rel_change.std(), 0.05)


if __name__ == "__main__":
    unittest.main()
