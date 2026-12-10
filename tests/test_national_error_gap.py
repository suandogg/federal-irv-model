"""Vic 2026 audit (10 Dec 2026): election-day ALP-LNP gap uncertainty."""
import numpy as np
from SRC.forecast_params import load_forecast_params
from SRC.uncertainty import national_draw, national_tail, profile


def test_election_day_gap_sd_near_3_9_and_majors_anticorrelated():
    settings, _ = load_forecast_params(); settings["POLL_HORIZON_MONTHS"] = 0
    centre = np.array([26.76, 22.27, 13.45, 26.32, 5.6, 5.6]); rng = np.random.default_rng(1)
    draws = np.array([national_draw(centre, settings, national_tail(rng.normal(size=6), settings.get("NATIONAL_TAIL_DF", 0), rng))
                      for _ in range(6000)])
    gap = draws[:, 0] - draws[:, 1]
    assert 3.5 < gap.std() < 4.3
    assert np.corrcoef(draws[:, 0], draws[:, 1])[0, 1] < 0
    assert profile("NATIONAL_ERROR_MODEL.json")["correlation"][0][1] == -0.45
