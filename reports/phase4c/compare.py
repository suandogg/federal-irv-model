"""Compare all widening splits on paired historical simulations."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import sys
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parent/"phase4b"))
from calibration_backtest import prepare, run_year

B = [(1.,c) for c in (1.,1.5,2.,2.5)]
C = [(i,c) for i in (1.25,1.5,2.) for c in (1.5,2.,2.5)]
A = (2.,1.)
FALLBACK = (1.5,1.)
YEARS = (2022,2025)


def log_normalization():
    """Correction for Jeffreys smoothing across every candidate in a division."""
    catalogs=prepare()
    return {year:float(np.mean([np.log(201/(200+len(c["initial"])/2))
                               for key,c in catalogs.items() if key[0]==year]))
            for year in YEARS}


def analyze():
    normalization=log_normalization()
    points = sorted({A,FALLBACK,*B,*C})
    with ProcessPoolExecutor(max_workers=6) as pool:
        jobs = {(year,point):pool.submit(run_year,year,200,4,*point)
                for point in points for year in YEARS}
        scores, totals, primary, calibration = [], [], [], []
        for (year,(i,c)),job in jobs.items():
            coverage,history,bands,national = job.result()
            predicted = [row[3] for row in bands if row[4]]
            # Jeffreys smoothing makes zero-hit finite Monte Carlo forecasts comparable.
            log_score = np.mean(np.log((np.asarray(predicted)*200+.5)/201))+normalization[year]
            brier = np.mean([row[-1] for row in history])
            margins = {}
            for _,_,level,endpoint,n,value in coverage:
                if endpoint in ("margin","margin_close"):
                    margins[f"{endpoint}_{int(level*100)}"] = value
                else:
                    primary.append([year,i,c,level,endpoint,n,value])
            for row in national:
                totals.append([year,i,c,*row[2:]])
            for _,_,decile,prob,won in bands:
                calibration.append([year,i,c,decile,prob,won])
            scores.append(dict(year=year,independent=i,correlated=c,brier=brier,
                               winner_log_score=log_score,**margins))
            print(year,i,c,round(brier,4),flush=True)
    scores=pd.DataFrame(scores)
    primary=pd.DataFrame(primary,columns=["year","independent","correlated","nominal","party","n","coverage"])
    primary.to_csv(OUT/"primary_grid.csv",index=False)
    totals=pd.DataFrame(totals,columns=["year","independent","correlated","nominal","party","low","high","actual"])
    totals["covered"]=totals.actual.between(totals.low,totals.high)
    totals.to_csv(OUT/"national_grid.csv",index=False)
    probabilities = pd.DataFrame(calibration,columns=["year","independent","correlated","decile","probability","won"])
    probabilities.groupby(["year","independent","correlated","decile"]).agg(
        n=("won","size"),mean_probability=("probability","mean"),frequency=("won","mean")
    ).to_csv(OUT/"winner_probability_bands.csv")
    for n in (.8,.95):
        for source,tag in ((primary,"primary"),(totals,"national")):
            key="coverage" if tag=="primary" else "covered"
            values=source[source.nominal.eq(n)].groupby(["year","independent","correlated"])[key].mean()
            scores=scores.join(values.rename(f"{tag}_{int(n*100)}"),on=["year","independent","correlated"])
    scores.to_csv(OUT/"grid_scores.csv",index=False)
    return scores


def choose(scores):
    folds=[]
    metric = scores.set_index(["year","independent","correlated"])
    for year in YEARS:
        donor=sum(YEARS)-year
        for name,grid in (("A",[A]),("B",B),("C",C),("Fallback",[FALLBACK])):
            pick=min(grid,key=lambda p:(metric.loc[(donor,*p)].brier,-metric.loc[(donor,*p)].winner_log_score))
            folds.append(dict(variant=name,**metric.loc[(year,*pick)].to_dict(),year=year,
                              independent=pick[0],correlated=pick[1]))
    folds=pd.DataFrame(folds)
    folds.to_csv(OUT/"held_out.csv",index=False)
    base=folds.query("variant=='A'").set_index("year")
    valid=[]
    for n,grid in (("B",B),("C",C)):
        test=folds[folds.variant.eq(n)].set_index("year")
        close=["margin_close_80","margin_close_95"]
        if (test.brier.mean()<base.brier.mean() and
                test.winner_log_score.mean()>base.winner_log_score.mean() and
                (test[close]>=base[close]).all().all()):
            valid.append((test.brier.mean(),-test.winner_log_score.mean(),n,grid))
    if valid:
        _,_,n,grid=min(valid)
        pick=min(grid,key=lambda p:(metric.xs(p,level=["independent","correlated"]).brier.mean(),
                                     -metric.xs(p,level=["independent","correlated"]).winner_log_score.mean()))
    else:
        n,pick="Fallback",FALLBACK
    (OUT/"choice.json").write_text(json.dumps(dict(variant=n,independent=pick[0],correlated=pick[1]),indent=2)+"\n")


if __name__=="__main__":
    choose(analyze())
