"""OTM-018 applies to projected whole piles in a Coalition–One Nation final."""
from unittest import TestCase

import pandas as pd

from SRC.candidate_irv import run_candidate_irv_for_seat
from SRC.loaders import load_params
from SRC.preference_engine import get_preference_weights


class InterimFinalFlows(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load_params()

    def test_whole_pile_including_inherited_votes(self):
        for holder, share in (("ALP", .136), ("GRN", .117)):
            with self.subTest(holder=holder):
                seat = pd.Series({"division": "Test", "division_key": "TEST",
                                  "LNP": .39, "ON": .38, holder: .18, "OTH": .05})
                # A deliberately conflicting parcel route must not reset the aggregate.
                routes = {("SELF", holder, "LNP+ON"): ({"ON": .8, "LNP": .2}, "direct", 5)}
                evidence = {"roster": {}, "origin_routes": routes}
                matrix = {"seat_flows": {f"OTH|{'+'.join(sorted([holder, 'LNP', 'ON']))}":
                                         {holder: 1.0}}}
                _, trace = run_candidate_irv_for_seat(
                    seat, matrix, dict(self.params, origin_tracking=True), evidence)
                last = trace[-1]
                self.assertEqual(last["basis"], "interim_lnp_on")
                self.assertGreater(last["transfer"], .18)
                self.assertAlmostEqual(last["ON_flow"], share)
                self.assertAlmostEqual(last["LNP_flow"], 1 - share)
                parcels = last["parcel_transfers"]
                self.assertEqual({r["origin"] for r in parcels}, {holder, "OTH"})
                self.assertFalse(any(r["observed_aggregate"] for r in parcels))
                self.assertAlmostEqual(sum(r["mass"] for r in parcels), last["transfer"])

    def test_amended_centre_is_independent_of_prior_and_input_order(self):
        for field in (["LNP", "ON"], ["ON", "LNP"]):
            for holder, share in (("ALP", .136), ("GRN", .117)):
                with self.subTest(holder=holder, field=field):
                    weights, diag = get_preference_weights(
                        holder, field, {}, self.params, continuing_candidates=2)
                    self.assertEqual(diag["basis"], "interim_lnp_on")
                    self.assertAlmostEqual(weights["ON"], share)
                    self.assertAlmostEqual(weights["LNP"], 1 - share)
                    self.assertAlmostEqual(sum(weights.values()), 1)

    def test_scope_and_exact_evidence(self):
        for holder in ("ALP", "GRN"):
            with self.subTest(holder=holder):
                weights, diag = get_preference_weights(
                    holder, ["ON", "LNP"], {"ON": .4, "LNP": .6}, self.params)
                self.assertEqual(diag["basis"], "aec_perfect")
                self.assertAlmostEqual(weights["ON"], .4)
                for field, count in ((["ON", "LNP"], 3), (["ON", "LNP", "IND"], 3),
                                     (["ALP" if holder == "GRN" else "GRN", "ON"], 2)):
                    _, diag = get_preference_weights(
                        holder, field, {}, self.params, continuing_candidates=count)
                    self.assertNotEqual(diag["basis"], "interim_lnp_on")
        self.assertFalse(load_params(legacy=True)["interim_lnp_on_flows"])
