"""Run old and fitted spreads with a common seed and the same central parcel engine."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import sys
from time import perf_counter

import numpy as np

from history import OUT, ROOT, PARTIES
sys.path.insert(0,str(ROOT))

CURRENT = json.loads((OUT/"current_polling.json").read_text())
TARGETS = {
    "default": dict(zip(PARTIES,[34.56,31.82,12.2,6.4,7.27,7.75])),
    "on28":dict(zip(PARTIES,[27,21,13,28,5.5,5.5])),
    "current":CURRENT["targets"],
}
STRUCTURAL = ("ON_GEOGRAPHY_SD","GREENS_ON_FINAL_SD","COALITION_JUNIOR_SD")


def worker(scenario,variant,draws):
    import pandas as pd
    from SRC.candidate_irv import load_candidate_irv_evidence
    from SRC.forecast_engine import count, run_forecast
    from SRC.forecast_params import load_forecast_params
    from SRC.irv import apply_statewide_primary_adjustment
    from SRC.loaders import (load_baseline_primary_by_state,load_baseline_results_by_seat,
                             load_params,load_partisan_vote_index,load_preference_matrices,load_seat_metadata)
    seats,matrices,params = load_seat_metadata(),load_preference_matrices(),load_params()
    pvi,baseline,nation = load_partisan_vote_index(params),load_baseline_results_by_seat(),load_baseline_primary_by_state()
    evidence = load_candidate_irv_evidence()
    settings = load_forecast_params()[0]
    settings.update(SIMULATIONS=draws,SEED=20261014,
                    POLL_HORIZON_MONTHS=CURRENT["horizon_months"] if scenario=="current" else 0)
    if variant=="old":
        settings.update(UNCERTAINTY_MODEL=0,REGION_PRIMARY_SD_PP=.75,SEAT_PRIMARY_SD_PP=1.5,
                        PREF_EXACT_LOG_SD=.05,PREF_POOLED_LOG_SD=.10,PREF_GENERIC_LOG_SD=.20,
                        PREF_CLASS_ON_LOG_SD=.10,PARCEL_LATENT_LOG_SD=.25,PARCEL_ENDPOINT_LOG_SD=.12)
        settings.update({f"NATIONAL_SD_{p}_PP":sd for p,sd in zip(PARTIES,[2,2,1,3,1,1])})
        settings.update(dict.fromkeys(STRUCTURAL,0))
    if variant in STRUCTURAL:
        settings[variant]=0
    targets = TARGETS[scenario]
    path = OUT/"results"/f"{scenario}_{variant}_{draws}"
    path.mkdir(parents=True,exist_ok=True)
    start = perf_counter()
    result = run_forecast(seats,matrices,params,pvi,baseline,nation,evidence,targets,settings)
    elapsed = perf_counter()-start
    for name in ("summary","events","counts","seats","primaries"):
        result[name].to_csv(path/f"{name}.csv",index=False)
    (path/"runtime.json").write_text(json.dumps(dict(seconds=elapsed,draws=draws,settings=settings),indent=2)+"\n")
    if variant=="fitted":
        central = count(apply_statewide_primary_adjustment(seats,targets,pvi,params,baseline,nation),
                        matrices,{**params,"_origin_trace":False},evidence)
        closest=central.nsmallest(15,"winner_pct")[["division_key","winner","runner_up","winner_pct"]]
        closest.merge(result["seats"][["division_key",*[p+" win %" for p in PARTIES]]],
                      on="division_key").to_csv(path/"closest.csv",index=False)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--benchmark",action="store_true")
    args=parser.parse_args()
    configs = [("current","fitted",1000)] if args.benchmark else [
        (scenario,variant,200) for scenario in TARGETS for variant in ("old","fitted")
    ]+[("on28",structural,200) for structural in STRUCTURAL]
    with ProcessPoolExecutor(max_workers=1 if args.benchmark else 3) as pool:
        jobs = {pool.submit(worker,*args):args for args in configs}
        for job,case in jobs.items():
            job.result()
            print(case,flush=True)


if __name__=="__main__":
    main()
