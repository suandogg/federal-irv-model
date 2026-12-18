import copy
import unittest
import numpy as np
import pandas as pd
from SRC.constants import PARTIES
from SRC.loaders import (load_seat_metadata, load_params, load_preference_matrices, load_partisan_vote_index,
                         load_baseline_results_by_seat, load_baseline_primary_by_state)
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.forecast_engine import run_forecast, perturb_local_primaries
from SRC.forecast_params import defaults
from SRC.irv import apply_statewide_primary_adjustment, calibration_weights
from SRC.low_base_taper import (load_taper_config, validate_config, tapered_primary, error_scale, with_taper,
                                DEFAULT_K)

NEWSPOLL_LOW = dict(zip(PARTIES, [27, 21, 13, 28, 6, 5]))
BASELINE_2025 = dict(zip(PARTIES, [34.56, 31.82, 12.2, 6.4, 7.27, 7.75]))


class LowBaseTaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seats = load_seat_metadata(); cls.matrices = load_preference_matrices()
        # The taper thresholds below were set on the pre-9-Dec geography; pin it so these tests check the taper only.
        # MRP geography (17 Dec) is also off here: these tests check the taper on PRISM's own primaries.
        cls.params = with_taper({k: v for k, v in dict(load_params(), on_senate_adjust=False, grn_pvi_persistence=1.0,
                                     pvi_file="PARTISAN_VOTE_INDEX_2025_ONLY.csv").items() if k != "mrp_settings"}, False)
        cls.pvi = load_partisan_vote_index(cls.params); cls.baseline = load_baseline_results_by_seat()
        cls.national = load_baseline_primary_by_state(); cls.evidence = load_candidate_irv_evidence()
        cls.config = load_taper_config(cls.national)

    def build(self, targets, params, **options):
        return apply_statewide_primary_adjustment(
            self.seats, targets, self.pvi, params=params,
            baseline_results_by_seat=self.baseline, baseline_primary_by_state=self.national, **options,
        ).set_index('division_key')

    def forecast(self, params, targets, draws=3, **options):
        settings = defaults(); settings['SIMULATIONS'] = draws
        return run_forecast(self.seats, self.matrices, params, self.pvi, self.baseline, self.national,
                            self.evidence, targets, settings, **options)

    def test_config_uses_national_baseline_and_validates(self):
        self.assertAlmostEqual(self.config['base_share'], .3456)
        self.assertEqual(self.config['k'], DEFAULT_K)
        self.assertAlmostEqual(load_taper_config({})['base_share'], .3456)
        for bad in ({}, dict(self.config, party='LNP'), dict(self.config, k=0), dict(self.config, extra=1)):
            with self.assertRaises(ValueError):
                validate_config(bad)
        with self.assertRaises(ValueError):
            self.build(NEWSPOLL_LOW, dict(self.params, low_base_taper={'party': 'ALP'}))

    def test_formula_matches_additive_at_or_above_k(self):
        target = .27
        for pvi in (0, -.0456, .1):  # baselines .3456, .30, .4456
            self.assertAlmostEqual(tapered_primary(pvi, target, self.config), target+pvi)
        # Below K the swing shrinks in proportion to the baseline share.
        base = .3456-.25667
        self.assertAlmostEqual(tapered_primary(-.25667, target, self.config), base+(target-.3456)*base/.30)
        np.testing.assert_allclose(error_scale(np.array([0., .15, .30, .6]), self.config), [0, .5, 1, 1])

    def test_swing_taper_only_in_a_labor_fall(self):
        # A Labor gain (target above the .3456 baseline) keeps the additive swing in every division.
        for pvi in (-.25667, -.2, 0, .1):
            self.assertAlmostEqual(tapered_primary(pvi, .38, self.config), .38+pvi)
            self.assertAlmostEqual(tapered_primary(pvi, .3456, self.config), .3456+pvi)
        # A fall still tapers below K, elementwise for arrays too.
        np.testing.assert_allclose(tapered_primary(np.array([-.2, -.2]), np.array([.30, .38]), self.config),
                                   [.1456+(.30-.3456)*.1456/.30, .18])
        gain = dict(NEWSPOLL_LOW, ALP=37, ON=18)
        off = self.build(gain, self.params, iterations=0)
        on = self.build(gain, with_taper(self.params, True, self.national), iterations=0)
        np.testing.assert_allclose(on['ALP'], off['ALP'], atol=1e-12)

    def test_with_taper_does_not_mutate(self):
        original = copy.deepcopy(self.params)
        self.assertIs(with_taper(self.params, False), self.params)
        tapered = with_taper(self.params, True, self.national)
        self.assertEqual(self.params, original)
        self.assertEqual(tapered['low_base_taper'], self.config)

    def test_central_low_scenario(self):
        off = self.build(NEWSPOLL_LOW, self.params)
        on = self.build(NEWSPOLL_LOW, with_taper(self.params, True, self.national))
        for frame in (off, on):
            self.assertTrue((frame[PARTIES] >= 0).all().all())
            np.testing.assert_allclose(frame[PARTIES].sum(axis=1), 1)
        self.assertLess(off.at['INDI', 'ALP'], .02)
        self.assertGreater(on.at['INDI', 'ALP'], .04)
        national = lambda frame: calibration_weights(frame) @ frame[PARTIES].to_numpy()
        np.testing.assert_allclose(national(on), np.array(list(NEWSPOLL_LOW.values()))/100, atol=1e-9)
        np.testing.assert_allclose(national(off), national(on), atol=1e-9)
        np.testing.assert_array_equal(on['IND'].eq(0), off['IND'].eq(0))
        raw_off = self.build(NEWSPOLL_LOW, self.params, iterations=0)
        raw_on = self.build(NEWSPOLL_LOW, with_taper(self.params, True, self.national), iterations=0)
        high = (self.config['base_share']+self.pvi.set_index('division_key')['ALP']) >= self.config['k']
        np.testing.assert_allclose(raw_on.loc[high,'ALP'], raw_off.loc[high,'ALP'], atol=1e-12)

    def test_unchanged_at_2025_baseline(self):
        off = self.build(BASELINE_2025, self.params)
        on = self.build(BASELINE_2025, with_taper(self.params, True, self.national))
        pd.testing.assert_frame_equal(off[PARTIES], on[PARTIES], atol=1e-12, rtol=0)

    def test_inactive_taper_reproduces_draws_exactly(self):
        # With a tiny K every factor is 1, so draws must equal the switch-off path:
        # RNG consumption and every other step are unchanged.
        inactive = dict(self.params, low_base_taper=dict(self.config, k=1e-6))
        for options in ({}, {'structured_width': .3}, {'concentration_trial': True}):
            off = self.forecast(self.params, NEWSPOLL_LOW, **options)
            on = self.forecast(inactive, NEWSPOLL_LOW, **options)
            for key in ('winners', 'counts', 'primaries'):
                pd.testing.assert_frame_equal(off[key], on[key])
            np.testing.assert_allclose(off['seats']['ALP primary SD (pp)'], on['seats']['ALP primary SD (pp)'])

    def test_error_taper_shrinks_low_seat_error_and_keeps_totals(self):
        settings = defaults()
        central = self.build(NEWSPOLL_LOW, with_taper(self.params, True, self.national)).reset_index()
        rows = central[PARTIES].sum(axis=1).to_numpy(); columns = central[PARTIES].sum().to_numpy()
        draws = {False: [], True: []}
        for tapered in (False, True):
            rng = np.random.default_rng(7)
            for _ in range(40):
                out = perturb_local_primaries(central, settings, rng,
                                              low_base_taper=self.config if tapered else None)
                values = out[PARTIES].to_numpy()
                np.testing.assert_allclose(values.sum(axis=1), rows)
                np.testing.assert_allclose(values.sum(axis=0), columns, atol=1e-8)
                self.assertTrue(((central[PARTIES].to_numpy() == 0) <= (values == 0)).all())
                draws[tapered].append(out.set_index('division_key')['ALP'])
        sd = {k: pd.concat(v, axis=1).std(axis=1) for k, v in draws.items()}
        self.assertLess(sd[True]['INDI'], .6*sd[False]['INDI'])

    def test_forecast_records_taper_and_completes_house(self):
        for options in ({}, {'structured_width': .3}):
            result = self.forecast(with_taper(self.params, True, self.national), NEWSPOLL_LOW, draws=4, **options)
            self.assertEqual(result['manifest']['low_base_taper'], self.config)
            self.assertTrue((result['counts'].sum(axis=1) == len(self.seats)).all())
        off = self.forecast(self.params, NEWSPOLL_LOW, draws=2)
        self.assertIsNone(off['manifest']['low_base_taper'])
        self.assertNotEqual(off['manifest']['fingerprint'], result['manifest']['fingerprint'])




class TaperDefaultTests(unittest.TestCase):
    def test_release_default_is_on_and_can_be_switched_off(self):
        params = load_params()
        self.assertEqual(params['low_base_taper'], load_taper_config(load_baseline_primary_by_state()))
        self.assertNotIn('low_base_taper', with_taper(params, False))
        self.assertNotIn('low_base_taper', load_params(legacy=True))


if __name__ == '__main__':
    unittest.main()
