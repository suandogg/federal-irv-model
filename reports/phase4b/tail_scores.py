"""Grouped leave-one-election-out scores for variance-matched elliptical tails."""
from math import lgamma, log, log1p, pi
from pathlib import Path
import sys
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parent/"phase4"))
from fit_national import fit, PARTIES


def main():
    data = pd.read_csv(OUT.parent/"phase4/national_poll_errors.csv")
    scores = []
    for year, test in data.groupby("year"):
        estimator = fit(data[data.year.ne(year)])
        corr = np.asarray(estimator["correlation"])
        for months, block in test.groupby("months"):
            errors = block.set_index("party").error.reindex(PARTIES).to_numpy()
            mask = np.isfinite(errors)
            target = block.set_index("party").poll.reindex(PARTIES).to_numpy()[mask]
            actual = block.set_index("party").result.reindex(PARTIES).to_numpy()[mask]
            d = len(target)-1
            contrasts = np.linalg.qr(np.vstack((np.eye(d),-np.ones(d))))[0].T
            sd = np.array([(estimator["widths"][p]["day_pp"]**2
                  + estimator["widths"][p]["variance_per_year"]*months/12)**.5 for p in PARTIES])[mask]
            relative_sd = sd/np.maximum(target,3)
            covariance = contrasts@(corr[np.ix_(mask,mask)]*np.outer(relative_sd,relative_sd))@contrasts.T
            error = contrasts@np.log(np.maximum(actual,.05)/np.maximum(target,.05))
            delta = error@np.linalg.solve(covariance,error)
            det = np.linalg.slogdet(covariance)[1]
            for df in (0,4,6,10):
                if df:
                    scale=(df-2)/df
                    score = (lgamma((df+d)/2)-lgamma(df/2)-d/2*log(df*pi)
                             -.5*(det+d*log(scale))-(df+d)/2*log1p(delta/(df*scale)))
                else:
                    score = -.5*(d*log(2*pi)+det+delta)
                scores.append([year,months,d,df,score])
    results=pd.DataFrame(scores,columns=["year","months","dimensions","df","log_score"])
    results.to_csv(OUT/"national_tail_scores.csv",index=False)
    means=results.groupby("df").log_score.mean()
    (OUT/"national_tail_choice.txt").write_text(str(int(means.idxmax()))+"\n")
    print(means)


if __name__=="__main__":
    main()
