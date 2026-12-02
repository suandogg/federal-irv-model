"""Tune one residual multiplier with election-level holdouts."""
from concurrent.futures import ProcessPoolExecutor
import json
import pandas as pd

from calibration_backtest import OUT, run_year

GRID = (1.,1.25,1.5,1.75,2.)


def objective(rows, factor):
    close, overall, primary = 0.,0.,0.
    for _,_,q,metric,_,observed in rows:
        if metric == "margin_close":
            close += (observed-q)**2
        elif metric == "margin":
            overall += (observed-q)**2
        else:
            primary += (observed-q)**2
    return close+.5*overall+primary/12+.005*(factor-1)**2


def main():
    years = (2022,2025)
    with ProcessPoolExecutor(max_workers=4) as pool:
        jobs = {(year,k):pool.submit(run_year,year,100,4,k) for year in years for k in GRID}
        scores = {(year,k):objective(job.result()[0],k) for (year,k),job in jobs.items()}
    chosen = {year:min(GRID,key=lambda k:scores[other,k])
              for year,other in ((2022,2025),(2025,2022))}
    pooled=min(GRID,key=lambda k:sum(scores[year,k] for year in years))
    pd.DataFrame([(year,k,loss) for (year,k),loss in scores.items()],
                 columns=["year","residual_factor","objective"]).to_csv(OUT/"widening_grid.csv",index=False)
    (OUT/"widening_choice.json").write_text(json.dumps(
        {"held_out_factor":chosen,"pooled_release_factor":pooled,"grid_draws":100,
         "preference_factor":1},indent=2)+"\n")


if __name__ == "__main__":
    main()
