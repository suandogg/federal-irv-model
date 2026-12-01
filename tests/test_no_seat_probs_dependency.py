import unittest
from pathlib import Path

from SRC.loaders import load_coalition_on_flows, load_params


ROOT = Path(__file__).resolve().parents[1]


class SeatProbDependencyTests(unittest.TestCase):
    def test_directional_coalition_inputs_use_committed_field_profiles(self):
        profiles = load_coalition_on_flows()
        self.assertEqual(load_params()["coalition_on_flows"], profiles)
        self.assertEqual(set(profiles), {"LP", "NP", "LNP"})
        for party in profiles:
            self.assertEqual(set(profiles[party]), {"ALP+ON", "ALP+GRN+ON", "IND+ON", "wider"})

    def test_abandoned_sheet_is_not_referenced_by_model_or_sync_manifest(self):
        checked_files = (
            ROOT / "app.py",
            ROOT / "SRC" / "loaders.py",
            ROOT / "parity_report.py",
            ROOT / "data" / "raw" / "_manifest.csv",
        )
        forbidden_names = ("SEAT_PROBS_3CP", "SEAT_PROBS (3CP)")

        for path in checked_files:
            contents = path.read_text(encoding="utf-8")
            for forbidden_name in forbidden_names:
                self.assertNotIn(forbidden_name, contents, str(path))


if __name__ == "__main__":
    unittest.main()
