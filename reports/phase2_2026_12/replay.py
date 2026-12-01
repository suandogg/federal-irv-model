"""Write per-seat observed versus projected differences at rebuilt 2025 targets."""
from pathlib import Path
import sys
import pandas as pd
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.constants import PARTIES
from SRC.forecast_engine import count
from SRC.irv import apply_statewide_primary_adjustment
from SRC.loaders import (
    division_key, load_baseline_primary_by_state, load_baseline_results_by_seat,
    load_candidate_classification, load_params, load_partisan_vote_index,
    load_preference_matrices, load_seat_metadata,
)

candidates = load_candidate_classification()
candidates["division_key"] = candidates.Electorate.map(division_key)
votes = candidates.groupby(["division_key", "ModelCategory"]).PrimaryVotes.sum().unstack(fill_value=0)[PARTIES]
official = votes.div(votes.sum(axis=1), axis=0)
national = votes.sum() / votes.to_numpy().sum() * 100
params = load_params()
params["on_geography_b"] = 1.0
projected = apply_statewide_primary_adjustment(
    load_seat_metadata(use_roster=False), national.to_dict(), load_partisan_vote_index(params), params,
    load_baseline_results_by_seat(), load_baseline_primary_by_state(),
)
outcome = count(projected, load_preference_matrices(), params, load_candidate_irv_evidence()).set_index("division_key")
delta = (projected.set_index("division_key")[PARTIES] - official) * 100
result = delta.add_suffix("_delta_pp")
result["max_absolute_primary_error_pp"] = delta.abs().max(axis=1)
result["largest_error_party"] = delta.abs().idxmax(axis=1)
result["above_tolerance"] = result.max_absolute_primary_error_pp.gt(.5)
result["observed_winner"] = candidates.query("Elected == 'Y'").set_index("division_key").ModelCategory
result["projected_winner"] = outcome.winner
result.to_csv(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("replay_detail.csv"))
print(result.above_tolerance.sum(), result.max_absolute_primary_error_pp.max())
print(result.query("observed_winner != projected_winner")[["observed_winner","projected_winner"]])
