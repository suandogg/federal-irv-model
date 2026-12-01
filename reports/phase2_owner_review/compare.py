"""Compare committed Phase 2 increments using isolated input snapshots."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import os
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SCENARIOS = {
    "default": [34.56, 31.82, 12.20, 6.40, 7.27, 7.75],
    "on28": [27, 21, 13, 28, 5.5, 5.5],
}
PARTIES = ["ALP", "LNP", "GRN", "ON", "IND", "OTH"]


def worker(folder, draws):
    from SRC.candidate_irv import load_candidate_irv_evidence
    import SRC.forecast_engine as engine
    from SRC.forecast_engine import count, run_forecast
    from collections import Counter
    from SRC.forecast_params import load_forecast_params
    from SRC.irv import apply_statewide_primary_adjustment
    from SRC.loaders import (
        load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
        load_partisan_vote_index, load_preference_matrices, load_seat_metadata,
    )
    

    params = load_params()
    inputs = (
        load_seat_metadata(), load_preference_matrices(), params, load_partisan_vote_index(params),
        load_baseline_results_by_seat(), load_baseline_primary_by_state(), load_candidate_irv_evidence(),
    )
    for scenario, targets in SCENARIOS.items():
        targets = dict(zip(PARTIES, targets))
        seats, matrices, params, pvi, baseline, national, evidence = inputs
        adjusted = apply_statewide_primary_adjustment(seats, targets, pvi, params, baseline, national)
        actual = count(adjusted, matrices, params, evidence)
        key = "division_key"
        house = actual[[key, "winner", "runner_up", "winner_pct", "ALP_2PP"]].merge(
            adjusted[[key, *PARTIES]], on=key, validate="one_to_one",
        )
        if "coalition_split_source" in actual:
            activations = Counter()

            def track(*args, **kwargs):
                result = count(*args, **kwargs)
                if "coalition_split_source" in result:
                    for seat, source in result[["division_key", "coalition_split_source"]].itertuples(index=False):
                        if pd.notna(source) and source:
                            activations[(seat, source)] += 1
                return result

            engine.count = track
        house.to_csv(folder / f"{scenario}_central.csv", index=False)
        if draws:
            settings, _ = load_forecast_params()
            settings["SIMULATIONS"] = draws
            settings["SEED"] = 20261014
            forecast = run_forecast(*inputs, targets, settings)
            if "coalition_split_source" in actual:
                columns = ["division_key", "split_source", "activated_draws"]
                counts = pd.DataFrame([(*pair,n) for pair,n in activations.items()], columns=columns)
                central = actual.set_index("division_key").coalition_split_source.fillna("").ne("")
                counts["central_active"] = counts.division_key.map(central)
                counts.sort_values("division_key").to_csv(folder / f"{scenario}_activations.csv", index=False)
            forecast["summary"].to_csv(folder / f"{scenario}_simulation_summary.csv", index=False)
            forecast["seats"].to_csv(folder / f"{scenario}_simulation_seats.csv", index=False)



def snapshot(name, commit, draws):
    folder = OUT / "results" / name
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temporary:
        code = subprocess.check_output(["git", "-C", ROOT, "archive", commit, "SRC", "data"])
        with tarfile.open(fileobj=BytesIO(code)) as archive:
            archive.extractall(temporary, filter="data")
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([temporary, os.environ.get("PYTHONPATH", "")]))
        command = [sys.executable, str(__file__), "--worker", str(folder), "--draws", str(draws)]
        subprocess.run(command, cwd=temporary, env=env, check=True)


def compare(draws, head):
    commits = subprocess.check_output(
        ["git", "-C", ROOT, "rev-list", "--reverse", f"e827961..{head}"], text=True,
    ).split()
    commits = commits[:3]
    if len(commits) != 3:
        raise ValueError("Select the Phase 2 branch")
    commits = ["e827961", *commits]
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(snapshot,str(i),c,draws) for i,c in enumerate(commits)]
        for job in jobs:
            job.result()
    summarize(commits)


def summarize(commits):
    sys.path.insert(0, str(ROOT))
    from SRC.loaders import division_key
    candidates = pd.read_csv(ROOT / "data/raw/CANDIDATE_CLASSIFICATION.csv")
    formal = candidates.groupby(candidates.Electorate.map(division_key)).PrimaryVotes.sum()
    summaries, changes, simulations = [], [], []
    for scenario in SCENARIOS:
        previous = original = None
        for i,commit in enumerate(commits):
            run = pd.read_csv(OUT / "results" / str(i) / f"{scenario}_central.csv").set_index("division_key")
            if original is None:
                original = run
            row = {"scenario": scenario, "item": i, "commit": commit,
                   "winner_changes_vs_baseline": int(run.winner.ne(original.winner).sum())}
            weights = formal.reindex(run.index)
            row.update({f"{p}_primary_pct": (run[p] * weights).sum() / weights.sum() * 100 for p in PARTIES})
            row.update({f"{p}_seats": int(run.winner.eq(p).sum()) for p in PARTIES})
            if previous is not None:
                different = run.winner.ne(previous.winner)
                row["winner_changes_vs_previous"] = int(different.sum())
                for seat in run.index[different]:
                    changes.append([scenario, i, seat, previous.at[seat,"winner"], run.at[seat,"winner"]])
            path = OUT / "results" / str(i) / f"{scenario}_simulation_summary.csv"
            if path.exists():
                for party in pd.read_csv(path).itertuples():
                    simulations.append([scenario,i,party.Party,party.Average])
            previous = run
            summaries.append(row)
        for seat in run.index[run.winner.ne(original.winner)]:
            changes.append([scenario, "combined", seat, original.at[seat,"winner"], run.at[seat,"winner"]])
    pd.DataFrame(summaries).to_csv(OUT / "national_and_seats_by_item.csv", index=False)
    pd.DataFrame(changes, columns=["scenario","item","seat","before","after"]).to_csv(OUT / "winner_changes.csv", index=False)
    simulation = pd.DataFrame(simulations, columns=["scenario","item","party","mean_seats"])
    if not simulation.empty:
        simulation["change_from_previous"] = simulation.groupby(["scenario","party"]).mean_seats.diff()
    simulation.to_csv(OUT / "simulation_by_item.csv", index=False)
    top = pd.read_csv(OUT / "results/3/on28_central.csv").nlargest(15, "ON")
    top[["division_key", "ON", "winner"]].to_csv(OUT / "on28_top_15.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--draws", type=int, default=200)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--worker", type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker,args.draws)
    else:
        compare(args.draws,args.head)
