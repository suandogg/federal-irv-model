"""Compare corrected priors in Queensland divisions reaching an ALP–ON final."""
import pandas as pd
from compare import OUT, ROOT, SCENARIOS
from SRC.loaders import load_seat_metadata


def main():
    qld = set(load_seat_metadata().query("state == 'QLD'").division_key)
    rows = []
    for scenario in SCENARIOS:
        first,after = [pd.read_csv(OUT/"results"/str(stage)/f"{scenario}_central.csv").set_index(
            "division_key") for stage in range(2)]
        for seat in sorted(qld):
            versions = first.loc[seat],after.loc[seat]
            if not any({row.winner,row.runner_up} == {"ALP","ON"} for row in versions):
                continue
            before,new = versions
            rows.append(dict(scenario=scenario,seat=seat,before_winner=before.winner,
                             before_runner=before.runner_up,before_winner_pct=100*before.winner_pct,
                             after_winner=new.winner,after_runner=new.runner_up,
                             after_winner_pct=100*new.winner_pct))
    pd.DataFrame(rows).to_csv(OUT/"qld_alp_on_correction.csv",index=False)


if __name__ == "__main__":
    main()
