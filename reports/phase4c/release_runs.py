"""Run and retain ordered 10,000-draw federal release results."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0,str(ROOT))
from SRC.candidate_irv import load_candidate_irv_evidence
from SRC.constants import PARTIES
from SRC.forecast_engine import count, run_forecast
from SRC.forecast_params import load_forecast_params
from SRC.irv import apply_statewide_primary_adjustment
from SRC.loaders import (load_baseline_primary_by_state, load_baseline_results_by_seat, load_params,
                         load_partisan_vote_index, load_preference_matrices, load_seat_metadata)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,default=6)
    parser.add_argument("--draws",type=int,default=10000)
    parser.add_argument("--scenario",choices=("current","on28"),required=True)
    args=parser.parse_args()
    current=json.loads((OUT.parent/"phase4/current_polling.json").read_text())
    targets = current["targets"] if args.scenario=="current" else dict(zip(PARTIES,[27,21,13,28,5.5,5.5]))
    seats,matrices,params = load_seat_metadata(),load_preference_matrices(),load_params()
    pvi=load_partisan_vote_index(params)
    baseline,nation = load_baseline_results_by_seat(),load_baseline_primary_by_state()
    evidence=load_candidate_irv_evidence()
    settings=load_forecast_params()[0]
    settings.update(SIMULATIONS=args.draws,SEED=20261014,
                    POLL_HORIZON_MONTHS=current["horizon_months"] if args.scenario=="current" else 0)
    path=OUT/"release"/args.scenario
    path.mkdir(parents=True,exist_ok=True)
    started=perf_counter()

    def progress(fraction):
        draw=round(fraction*args.draws)
        if draw % 500 == 0:
            print(f"{args.scenario}: {draw}/{args.draws}",flush=True)

    result=run_forecast(seats,matrices,params,pvi,baseline,nation,evidence,targets,settings,
                        workers=args.workers,progress=progress)
    seconds=perf_counter()-started
    for name in ("summary","events","seats","counts"):
        result[name].to_csv(path/f"{name}.csv",index=False)
    central=count(apply_statewide_primary_adjustment(seats,targets,pvi,params,baseline,nation),
                  matrices,{**params,"_origin_trace":False},evidence)
    closest=central.nsmallest(15,"winner_pct")[["division_key","winner","runner_up","winner_pct"]]
    closest.merge(result["seats"][["division_key",*[p+" win %" for p in PARTIES]]],on="division_key").to_csv(
        path/"closest.csv",index=False)
    (path/"receipt.json").write_text(json.dumps(
        {"seconds":seconds,"draws":args.draws,"workers":args.workers,"targets":targets,"settings":settings},
        indent=2)+"\n")
    print(json.dumps({"scenario":args.scenario,"seconds":seconds}),flush=True)


if __name__=="__main__":
    main()
