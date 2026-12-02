"""Common AEC federal election input readers."""
from pathlib import Path
import pandas as pd

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
AEC = ROOT.parent/"analysis/ind_propensity_2026_12/data"
PARTIES = ["ALP","LNP","GRN","ON","IND","OTH"]
DATES = {2004:"2004-10-09",2007:"2007-11-24",2010:"2010-08-21",2013:"2013-09-07",
         2016:"2016-07-02",2019:"2019-05-18",2022:"2022-05-21",2025:"2025-05-03"}


def category(code):
    if code in ("LP","NP","LNP","LNQ","CLP"): return "LNP"
    if code == "GVIC": return "GRN"
    if code in ("ONP","PHON","HAN"): return "ON"
    return code if code in PARTIES else "OTH"


def aec(year, file="HouseFirstPrefsByCandidateByVoteTypeDownload"):
    path = AEC/f"{year}-{file}.csv"
    try:
        return pd.read_csv(path,skiprows=1,encoding="utf-8-sig")
    except UnicodeDecodeError:
        return pd.read_csv(path,skiprows=1,encoding="latin1")


def candidates(year):
    df = aec(year).query("CandidateID != 999").copy()
    df["party"] = df.PartyAb.map(category)
    df["seat"] = df.DivisionNm.str.strip().str.upper()
    df["candidate"] = df.Surname.str.strip().str.upper() + "|" + df.GivenNm.str.strip().str.upper()
    return df


def returns(year):
    return candidates(year).groupby(["StateAb","seat","party"]).TotalVotes.sum().unstack(fill_value=0).reindex(columns=PARTIES,fill_value=0)
