import unittest

import numpy as np
import pandas as pd

from SRC.constants import PARTIES
from SRC.irv import resolve_independent_status as resolve, apply_statewide_primary_adjustment
from SRC.loaders import (load_baseline_primary_by_state, load_baseline_results_by_seat,
                         load_params, load_partisan_vote_index, load_seat_metadata)


class IndependentResolutionTests(unittest.TestCase):
    def test_roster_precedence(self):
        row = dict(held_by="IND", ind_candidate_status="Incumbent")
        for status in ("NONE", "NEW", "INCUMBENT", "ESTABLISHED"):
            r = resolve(dict(row, ind_candidate_status_override=status), .25)
            self.assertEqual(r, (status, "roster", status in {"INCUMBENT", "ESTABLISHED"}))

    def test_inference_and_retirement(self):
        for empty in ("", " ", pd.NA, None, np.nan):
            row = dict(held_by="ind", ind_candidate_status=empty)
            self.assertEqual(resolve(row, 0), ("INCUMBENT", "holder", True))
            self.assertFalse(resolve(dict(row, retiring="yes"), .3).senate_exempt)
        self.assertFalse(resolve(dict(held_by="IND", retiring="yes",
                                      ind_candidate_status="Incumbent"), .4).senate_exempt)
        self.assertTrue(resolve(dict(held_by="OTH"), None).senate_exempt)

    def test_combined_votes_and_helper_do_not_identify_a_returning_person(self):
        self.assertEqual(resolve({}, .10), ("ESTABLISHED", "primary", False))
        self.assertEqual(resolve({}, .099999), ("", "unknown", False))
        self.assertEqual(resolve({}, 0), ("NONE", "primary", False))
        self.assertEqual(resolve(dict(ind_candidate_status="Established"), .32),
                         ("ESTABLISHED", "helper", False))

    def test_adjustment_uses_both_outputs(self):
        meta = load_seat_metadata()
        base = load_baseline_results_by_seat()
        params = load_params()
        pv = load_partisan_vote_index(params)
        prior = load_baseline_primary_by_state()
        targets = dict(zip(PARTIES, [25.77, 23.05, 13.65, 25.95, 5.5, 6.08]))

        def trial(status, enabled, holder="ALP"):
            frame = meta.copy()
            i = frame.division.eq("Riverina")
            frame.loc[i, "ind_candidate_status"] = ""
            frame.loc[i, "ind_candidate_status_override"] = status
            frame.loc[i, "held_by"] = holder
            frame.loc[i, "ind_swing_responsiveness"] = .8
            result = apply_statewide_primary_adjustment(
                frame, targets, pv, dict(params, on_senate_adjust=enabled), base, prior)
            self.assertTrue((result.loc[~frame.on_contests, "ON"] == 0).all())
            return result[PARTIES].to_numpy()

        np.testing.assert_allclose(trial("", False), trial("ESTABLISHED", False))
        self.assertFalse(np.allclose(trial("", True), trial("ESTABLISHED", True)))
        np.testing.assert_allclose(trial("", True, "IND"), trial("INCUMBENT", True, "IND"))
