import unittest

from SRC.geography_trials import GRN_PERSISTENCE, bachelor_deviation_by_key, with_trials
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

    def run_with(self, grn=False, edu=False):
        return apply_statewide_primary_adjustment(*self.args, params=with_trials(self.params, grn, edu), **self.kw)

    def test_off_is_unchanged(self):
        self.assertIs(with_trials(self.params), self.params)
        base = apply_statewide_primary_adjustment(*self.args, params=self.params, **self.kw)
        self.assertTrue(base.equals(self.run_with()))

    def test_bachelor_covers_all_divisions(self):
        keys = set(self.args[0]["division_key"])
        self.assertFalse(keys - set(bachelor_deviation_by_key()))

    def test_greens_trial_flattens_greens(self):
        base, trial = self.run_with(), self.run_with(grn=True)
        self.assertLess(trial["GRN"].std(), base["GRN"].std())
        self.assertEqual(GRN_PERSISTENCE, 0.88)

    def test_education_trial_lowers_on_in_high_degree_seats(self):
        base, trial = self.run_with(), self.run_with(edu=True)
        dev = base["division_key"].map(bachelor_deviation_by_key())
        change = trial["ON"] - base["ON"]
        self.assertLess(change.corr(dev), 0)


if __name__ == "__main__":
    unittest.main()
