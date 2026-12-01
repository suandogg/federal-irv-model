"""Compare fixed historical priors and fitted priors trained outside each test seat."""
import pandas as pd

from fit_ideology import OUT, ROOT, PARTIES, fit_prior, observations, predict
from SRC.loaders import division_key
from loo_validation import build_flow_validation
from shadow_loo_validation import build_shadow_loo_validation

GRID = (0, 0.25, 0.5, 1)


def main():
    old = pd.read_csv(OUT / "data/ideology_phase2.csv").set_index("Eliminated").to_dict("index")
    evidence = pd.read_csv(ROOT / "data/raw/CATEGORY_PREF_FLOWS_LONG.csv")
    evidence["division"] = evidence.Seat.map(division_key)
    seats = evidence.division.unique()
    fitted, ranges = {}, []
    for seat in seats:
        training = evidence[evidence.division.ne(seat)]
        fitted[seat] = {
            origin: fit_prior(observations(group), [p for p in PARTIES if p != origin], old[origin])
            for origin, group in training.groupby("Eliminated")
        }
        for row in evidence[evidence.division.eq(seat)].itertuples():
            comparable = training.loc[
                training.Eliminated.eq(row.Eliminated)
                & training.AliveSet.eq(row.AliveSet)
                & training.Recipient.eq(row.Recipient), "Share"
            ]
            if comparable.empty:
                continue
            low, high = comparable.min(), comparable.max()
            before = predict(old[row.Eliminated], row.AliveSet, row.Recipient)
            after = predict(fitted[seat][row.Eliminated], row.AliveSet, row.Recipient)
            ranges.append([seat, row.Eliminated, row.AliveSet, row.Recipient, low, high,
                           before, after, not low-1e-9 <= before <= high+1e-9,
                           not low-1e-9 <= after <= high+1e-9])
    pd.DataFrame(ranges, columns=["seat","origin","field","recipient","min","max","before","after",
                                  "before_outside","after_outside"]).to_csv(OUT / "loo_ranges.csv", index=False)
    for name, priors in (("before", dict.fromkeys(seats, old)), ("after", fitted)):
        for label, validation in (("classic", build_flow_validation),
                                  ("shadow", build_shadow_loo_validation)):
            detail, summary, *_ = validation(pool_grid=GRID, ideology_by_seat=priors)
            summary.to_csv(OUT / f"loo_{label}_{name}.csv", index=False)
            details = detail[detail.loo_seats.eq(1)]
            keys = ["method", "pool_k"] + (["matrix_weight"] if "matrix_weight" in detail else [])
            details.groupby(keys).agg(observations=("mae","size"), mean_mae=("mae","mean"),
                                      mean_brier=("brier","mean")).to_csv(
                                          OUT / f"loo_{label}_{name}_one_other_seat.csv")


if __name__ == "__main__":
    main()
