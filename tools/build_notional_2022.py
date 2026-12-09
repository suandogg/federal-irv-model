"""Pin 2022 notional ALP/LNP/GRN primaries on the 2025 boundaries (D-005 75/25 leans).

Notional 2022 share = 2025 share - AEC Swing column (the AEC computes Swing against its
2022 notional on the 2025 boundaries). Coalition parties that stood in 2022 but not in 2025
in the same division are added at their 2022 actual share (Indi NP, Nicholls LP).

Usage: python tools/build_notional_2022.py <AEC 31496 first-prefs csv> <AEC 27966 first-prefs csv>
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
COALITION = {"LP", "LNP", "NP", "CLP"}


def category(party):
    return "LNP" if party in COALITION else party if party in {"ALP", "GRN"} else None


def build(path25, path22):
    d = pd.read_csv(path25, skiprows=1)
    d = d[d.Surname.ne("Informal")].copy()
    d["share"] = d.TotalVotes / d.groupby("DivisionNm").TotalVotes.transform("sum")
    d["notional"] = d.share - d.Swing.fillna(0) / 100
    d["cat"] = d.PartyAb.map(category)
    out = d.dropna(subset=["cat"]).pivot_table(index=["DivisionNm", "StateAb"], columns="cat",
                                               values="notional", aggfunc="sum", fill_value=0.0)
    o = pd.read_csv(path22, skiprows=1)
    o = o[o.Surname.ne("Informal")].copy()
    o["share"] = o.TotalVotes / o.groupby("DivisionNm").TotalVotes.transform("sum")
    for (div, state), _ in out.iterrows():
        stood25 = set(d[(d.DivisionNm == div) & d.PartyAb.isin(COALITION)].PartyAb)
        gone = o[(o.DivisionNm == div) & o.PartyAb.isin(COALITION) & ~o.PartyAb.isin(stood25)]
        out.loc[(div, state), "LNP"] += gone.share.sum()
    o["cat"] = o.PartyAb.map(category)
    national = o.groupby("cat").TotalVotes.sum() / o.TotalVotes.sum()
    out = out[["ALP", "LNP", "GRN"]].reset_index().rename(columns={"DivisionNm": "Division", "StateAb": "State"})
    nat = pd.DataFrame([{"Division": "_NATIONAL_2022", "State": "AUS", **{p: national[p] for p in ["ALP", "LNP", "GRN"]}}])
    pd.concat([out, nat]).to_csv(ROOT / "data/phase2/notional_2022_alp_lnp_grn.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
