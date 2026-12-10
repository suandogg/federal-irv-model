"""Export national two-party preference flows for the polls page (estimated 2PPs for polls that publish none).

For each pair (ALP v LNP, ALP v ON) the model's seat-level forced-pair count is run at the given national
targets; Labor's gain over its primary in each seat is regressed on the other parties' primaries, weighted by
2025 formal votes. The coefficients are the share of each party's votes reaching Labor. Freeze the output at each
monthly forecast update so poll estimates do not move between updates.

Usage: python tools/export_two_party_flows.py OUT.json ALP LNP GRN ON IND OTH
"""
import json, subprocess, sys
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from SRC.candidate_irv import load_candidate_irv_evidence  # noqa: E402
from SRC.constants import PARTIES  # noqa: E402
from SRC.forecast_engine import count  # noqa: E402
from SRC.irv import apply_statewide_primary_adjustment, calibration_weights  # noqa: E402
from SRC.loaders import (load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,  # noqa: E402
                         load_partisan_vote_index, load_preference_matrices, load_seat_metadata)


def flows(targets):
    params = load_params(); seats = load_seat_metadata()
    projected = apply_statewide_primary_adjustment(
        seats, targets, load_partisan_vote_index(params), params=params,
        baseline_results_by_seat=load_baseline_results_by_seat(), baseline_primary_by_state=load_baseline_primary_by_state())
    result = count(projected, load_preference_matrices(), params, load_candidate_irv_evidence())
    weights = calibration_weights(projected.set_index("division_key").loc[result.division_key].reset_index())
    out = {}
    for key, column, other in [("alp_lnp", "ALP_2PP", "LNP"), ("alp_onp", "ALP_ON_2CP", "ON")]:
        origins = [p for p in PARTIES if p not in ("ALP", other)]
        X = np.column_stack([result[f"{p}_primary"].astype(float) * 100 for p in origins])
        y = result[column].astype(float) * 100 - result["ALP_primary"].astype(float) * 100
        root = np.sqrt(weights)
        coef, *_ = np.linalg.lstsq(X * root[:, None], y * root, rcond=None)
        fitted = X @ coef
        out[key] = {"to_ALP": {p: round(float(c), 4) for p, c in zip(origins, coef)},
                    "model_national": round(float((result[column].astype(float) * 100 * weights).sum()), 2),
                    "seat_rmse_pp": round(float(np.sqrt((((y - fitted) ** 2) * weights).sum())), 2)}
    return out


if __name__ == "__main__":
    path = Path(sys.argv[1]); targets = dict(zip(PARTIES, map(float, sys.argv[2:8])))
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).resolve().parents[1]).stdout.strip()
    data = {"model_commit": commit, "computed": date.today().isoformat(), "targets": targets,
            "independent_share_of_remainder": round(targets["IND"] / (targets["IND"] + targets["OTH"]), 4),
            "method": "Share of each party's primary vote reaching Labor in the model's seat-level forced-pair counts at "
                      "these national targets (vote-weighted regression across the 150 divisions).",
            "pairs": flows(targets)}
    path.write_text(json.dumps(data, indent=1)); print(json.dumps(data["pairs"]))
