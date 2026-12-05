"""Compare the completed local simulation with the published Federal release."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import pandas as pd

PARTIES = ["ALP", "LNP", "GRN", "ON", "IND", "OTH"]
OUTCOMES = ["labor_majority", "labor_minority", "coalition_majority", "coalition_led", "on_majority", "on_led", "unclear"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("website", type=Path)
    parser.add_argument("revised", type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.website / "scripts"))
    from government_view import classify
    old = args.website / "data/federal-launch-release"
    new = args.revised
    approved = json.loads((old / "forecast.json").read_text())
    published = {r["division_id"]: r for r in approved["seats"]}
    before = pd.DataFrame(approved["summary"]).set_index("Party")
    after = pd.read_csv(new / "summary.csv").set_index("Party")
    seat_summary = pd.concat({"Published": before, "Revised": after}, axis=1)
    seat_summary.to_csv(new / "compare-party-seats.csv")
    b_counts, a_counts = (pd.read_csv(folder / "counts.csv") for folder in (old, new))
    assert len(b_counts) == len(a_counts) == approved["draws"] == 10_000

    def government(counts):
        frequencies = Counter()
        for row in counts.to_dict("records"):
            assert sum(row.values()) == 150
            outcome = classify(row, 76)
            frequencies[outcome if outcome in OUTCOMES else "unclear"] += 1
            frequencies["hung"] += max(row.values()) < 76
        return {key: frequencies[key] / 100 for key in (*OUTCOMES, "hung")}
    government_summary = pd.DataFrame({"Published": government(b_counts), "Revised": government(a_counts)})
    government_summary["Change pp"] = government_summary.Revised - government_summary.Published
    government_summary.to_csv(new / "compare-government.csv")

    central = pd.read_csv(new / "central.csv")
    winners = Counter(central.winner)
    changes = []
    for r in central.itertuples():
        if r.winner != published[r.division_key]["final"][0]["category"]:
            changes.append((r.division, published[r.division_key]["final"][0]["category"], r.winner))
    a_forced = json.loads((new / "central-forced.json").read_text())
    national = {
        "published_central_alp_pct": approved["forced"],
        "revised_central_alp_pct": {"ALP–LNP": a_forced["ALP_2PP"], "ALP–ON": a_forced["ALP_ON_2CP"]},
        "revised_alp_pct_draw_quantiles": pd.read_csv(new / "national-forced-draws.csv").quantile([.05, .5, .95]).to_dict(),
        "central_before": dict(Counter(r["final"][0]["category"] for r in published.values())),
        "central_after": dict(winners), "central_changes": changes,
    }
    (new / "compare-central-and-national.json").write_text(json.dumps(national, indent=2))
    division_changes = []
    for r in pd.read_csv(new / "seats.csv").to_dict("records"):
        for party in PARTIES:
            old_win = published[r["division_key"]]["win"][party]
            new_win = r[f"{party} win %"]
            if abs(new_win - old_win) > 5 + 1e-9:
                division_changes.append(dict(division=r["division"], party=party, published=old_win,
                                             revised=new_win, change_pp=new_win - old_win))
    division_changes.sort(key=lambda row: -abs(row["change_pp"]))
    pd.DataFrame(division_changes, columns=["division","party","published","revised","change_pp"]).to_csv(
        new / "compare-division-probabilities-over-5pp.csv", index=False)
    print(seat_summary.to_string(), government_summary.to_string(), json.dumps(national, indent=2),
          f"{len(division_changes)} party/division changes above 5 pp", sep="\n")


if __name__ == "__main__":
    main()
