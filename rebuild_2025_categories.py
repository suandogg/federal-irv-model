"""Rebuild the 2025 polling categories and observed seat totals from pinned inputs."""
from pathlib import Path

import numpy as np
import pandas as pd

from SRC.constants import PARTIES

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "data/phase2"
OUTPUT = ROOT / "data/raw"
KEY = ["Division", "State"]


def rebuild():
    candidates = pd.read_csv(INPUT / "task_e_proposal.csv")
    candidates["ModelCategory"] = candidates.pop("ProposedModelCategory")
    candidates["CandidateSubgroup"] = candidates.pop("ProposedSubgroup").str.upper().str.replace("-", "_")
    candidates["CandidateSubgroup"] = candidates.CandidateSubgroup.replace("INDEPENDENT_UNRESOLVED", "UNRESOLVED")
    goodenough = candidates.CandidateName.eq("Ian Goodenough") & candidates.Electorate.eq("Moore")
    assert goodenough.sum() == 1 and candidates.CandidateID.is_unique
    candidates.loc[goodenough, ["ModelCategory", "CandidateSubgroup", "AssignmentBasis"]] = [
        "IND", "EX_MAJOR_PARTY", "Owner-approved classification of the unaffiliated former Liberal incumbent."
    ]
    candidates.to_csv(OUTPUT / "CANDIDATE_CLASSIFICATION.csv", index=False)
    votes = candidates.rename(columns={"Electorate": "Division"}).pivot_table(
        index=KEY, columns="ModelCategory", values="PrimaryVotes", aggfunc="sum", fill_value=0
    )[PARTIES]
    shares = votes.div(votes.sum(axis=1), axis=0)
    national = votes.sum() / votes.to_numpy().sum()
    pvi = shares - national
    logit = lambda x: np.log(x / (1 - x))
    pvi["ON"] = logit(shares.ON.clip(1e-6, 1-1e-6)) - logit(national.ON)
    pvi.rename(columns={"ON": "ON_LOGIT_PVI"}).to_csv(OUTPUT / "PARTISAN_VOTE_INDEX.csv")

    baseline = pd.read_csv(INPUT / "legacy_baseline.csv").set_index(KEY).reindex(shares.index)
    counts = pd.read_csv(INPUT / "HouseDopByDivisionDownload-31496.csv.gz", skiprows=1)
    counts = counts[counts.CalculationType.eq("Preference Count") & counts.CalculationValue.gt(0)]
    counts = counts.merge(candidates[["CandidateID", "ModelCategory"]], on="CandidateID", validate="many_to_one")
    counts["remaining"] = counts.groupby(["DivisionID", "CountNumber"]).CandidateID.transform("size")
    for stage, size in [("primary", 0), ("3CP", 3), ("2CP", 2)]:
        stage_shares = shares
        if size:
            stage_counts = counts[counts.remaining.eq(size)]
            stage_counts = stage_counts[stage_counts.CountNumber.eq(stage_counts.groupby("DivisionID").CountNumber.transform("max"))]
            totals = stage_counts.rename(columns={"DivisionNm": "Division", "StateAb": "State"}).pivot_table(
                index=KEY, columns="ModelCategory", values="CalculationValue", aggfunc="sum", fill_value=0
            ).reindex(columns=PARTIES, fill_value=0)
            stage_shares = totals.div(totals.sum(axis=1), axis=0).reindex(shares.index)
        for p in PARTIES:
            baseline[f"{p}_{stage}"] = stage_shares[p].map(lambda x: f"{x:.8%}" if pd.notna(x) else "")
    baseline.to_csv(OUTPUT / "BASELINE_RESULTS_BY_SEAT.csv")


if __name__ == "__main__":
    rebuild()
