import unittest
from SRC.mrp_toggle import (SESSION_KEY, WEIGHT_KEY, session_weight, sheet_defaults,
                            with_mrp_params, with_mrp_settings)

SETTINGS = {'MRP_WEIGHT': 0., 'MRP_SOURCE_FILE': 'MRP_SEAT_PRIMARIES.csv', 'MRP_PARTIES': 'ALP,LNP,GRN'}


class MrpToggleTests(unittest.TestCase):
    def test_defaults_follow_sheet(self):
        self.assertEqual(sheet_defaults(SETTINGS), (True, .25))
        self.assertEqual(sheet_defaults(dict(SETTINGS, MRP_WEIGHT=.4)), (True, .4))

    def test_session_weight(self):
        self.assertEqual(session_weight({}, SETTINGS), .25)
        self.assertEqual(session_weight({SESSION_KEY: True}, SETTINGS), .25)
        self.assertEqual(session_weight({SESSION_KEY: True, WEIGHT_KEY: .5}, SETTINGS), .5)
        self.assertEqual(session_weight({SESSION_KEY: False}, dict(SETTINGS, MRP_WEIGHT=.25)), 0.)

    def test_params_on_off_without_mutation(self):
        base = {'scalars': {}, 'mrp_settings': {'MRP_WEIGHT': .25}}
        off = with_mrp_params(base, 0., SETTINGS)
        self.assertNotIn('mrp_settings', off)
        self.assertIn('mrp_settings', base)
        on = with_mrp_params({'scalars': {}}, .25, SETTINGS)
        self.assertEqual(on['mrp_settings']['MRP_WEIGHT'], .25)
        self.assertEqual(on['mrp_settings']['MRP_PARTIES'], 'ALP,LNP,GRN')
        self.assertEqual(with_mrp_settings(SETTINGS, .25)['MRP_WEIGHT'], .25)
        self.assertEqual(SETTINGS['MRP_WEIGHT'], 0.)


    def test_source_signature_tracks_content(self):
        from SRC.mrp_toggle import source_signature
        sig = source_signature(SETTINGS)
        self.assertEqual(sig[:2], ('MRP_SEAT_PRIMARIES.csv', 'ALP,LNP,GRN'))
        self.assertEqual(len(sig[2]), 64)


if __name__ == '__main__':
    unittest.main()
