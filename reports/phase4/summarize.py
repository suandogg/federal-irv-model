"""Summarize selected scenario and structural comparisons from saved draws."""
from pathlib import Path
import pandas as pd

from history import OUT, PARTIES
from scenarios import TARGETS, STRUCTURAL


def main():
    path = OUT/"results"
    summaries,events,national,structural = [],[],[],[]
    for scenario in TARGETS:
        for variant in ("old","fitted"):
            root=path/f"{scenario}_{variant}_200"
            summaries.append(pd.read_csv(root/"summary.csv").assign(scenario=scenario,model=variant))
            events.append(pd.read_csv(root/"events.csv").assign(scenario=scenario,model=variant))
            primaries=pd.read_csv(root/"primaries.csv")
            for party in PARTIES:
                national.append(dict(scenario=scenario,model=variant,party=party,
                                     target=TARGETS[scenario][party],mean=primaries[party].mean(),
                                     sd_pp=primaries[party].std()))
    for name, rows in (("scenario_seats",summaries),("scenario_government",events)):
        pd.concat(rows,ignore_index=True).to_csv(OUT/f"{name}.csv",index=False)
    pd.DataFrame(national).to_csv(OUT/"scenario_national_draws.csv",index=False)
    all_draws = pd.read_csv(path/"on28_fitted_200/counts.csv")
    for parameter in STRUCTURAL:
        variant=path/f"on28_{parameter}_200"
        omitted = pd.read_csv(variant/"counts.csv")
        for party in PARTIES+["any"]:
            major_full=all_draws.max(axis=1) if party=="any" else all_draws[party]
            major_omitted=omitted.max(axis=1) if party=="any" else omitted[party]
            structural.append(dict(parameter=parameter,party=party,
                                   mean_absolute_paired_seats=(major_full-major_omitted).abs().mean(),
                                   full_seat_sd=major_full.std(),omitted_seat_sd=major_omitted.std(),
                                   full_majority_pct=100*major_full.ge(76).mean(),
                                   omitted_majority_pct=100*major_omitted.ge(76).mean(),
                                   majority_status_changed_pct=100*major_full.ge(76).ne(major_omitted.ge(76)).mean()))
    pd.DataFrame(structural).to_csv(OUT/"structural_ablation.csv",index=False)


if __name__ == "__main__":
    main()
