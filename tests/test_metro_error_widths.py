"""Seat labels ("Inner metro") must find the fitted error tables ("InnerMetro")."""
import numpy as np

from SRC.constants import PARTIES
from SRC.loaders import load_seat_metadata
from SRC.uncertainty import class_key, independent_wave, profile, seat_widths


def test_every_seat_class_has_fitted_widths():
    fitted = {class_key(name.split("|")[1]) for name in profile("GEOGRAPHY_ERROR_MODEL.json")["seat_strata"]}
    weighted = {class_key(name) for name in profile("INDEPENDENT_WAVE_MODEL.json")["class_weight"]}
    seats = {class_key(name) for name in load_seat_metadata().classification}
    assert seats <= fitted
    assert seats <= weighted


def test_metro_seats_use_their_own_width():
    model = profile("GEOGRAPHY_ERROR_MODEL.json")
    status = ("change",) * len(PARTIES)
    widths = seat_widths(["Inner metro", "Outer metro", "Rural"], [status] * 3, model)
    for row, cls in zip(widths, ["InnerMetro", "OuterMetro", "Rural"]):
        assert row.tolist() == [model["seat_strata"][f"{p}|{cls}|change"]["sd_pp"] for p in PARTIES]


def test_cells_never_fitted_keep_the_party_width():
    model = profile("GEOGRAPHY_ERROR_MODEL.json")
    assert "ON|InnerMetro|incumbent" not in model["seat_strata"]
    widths = seat_widths(["Inner metro"], [("incumbent",) * len(PARTIES)], model)
    assert widths[0, PARTIES.index("ON")] == model["seat_pp"]["ON"]


def test_independent_wave_uses_metro_weights():
    weights = profile("INDEPENDENT_WAVE_MODEL.json")["class_weight"]
    base = np.zeros((2, len(PARTIES)))
    base[:, PARTIES.index("IND")] = .30
    shift = independent_wave(base, ["Inner metro", "Outer metro"], [1, 1], 10, weights)[:, PARTIES.index("IND")]
    np.testing.assert_allclose(shift, [.10 * weights["InnerMetro"], .10 * weights["OuterMetro"]])
