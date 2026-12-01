import unittest

from nearest_field_validation import build_nearest_field_validation


class NearestFieldValidationTests(unittest.TestCase):
    def test_scenario_holdout_selects_lowest_brier_k(self):
        result = build_nearest_field_validation()
        selected = result[result["Selected"]]
        self.assertEqual(len(selected), 1)
        self.assertEqual(float(selected.iloc[0]["MeanBrier"]), result["MeanBrier"].min())
        self.assertTrue(result["Observations"].eq(527).all())


if __name__ == "__main__":
    unittest.main()
