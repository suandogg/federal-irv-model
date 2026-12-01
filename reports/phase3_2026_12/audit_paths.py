"""Audit central natural-count transfers against the 2025 empirical field ranges."""
import pandas as pd

from compare import OUT, ROOT, PARTIES, SCENARIOS, snapshot


def estimated_prior_weight(row, stage):
    """Attribute identifiable prior mass from runtime decision diagnostics."""
    if row.basis in {"ideology", "subgroup_ideology", "ideology_missing_entry"}:
        return 1.0
    anchor = 0 if pd.isna(row.anchor_weight) else row.anchor_weight
    if row.basis in {"ideology_aec_blend", "subgroup_ideology_aec_blend"}:
        missing = str(row.missing).split("+")
        reserved = sum(getattr(row, f"{party}_flow") for party in PARTIES if party in missing)
        return (1 - anchor) if stage == "before" else reserved + (1 - reserved) * (1 - anchor)
    if pd.isna(row.pooled_evidence_weight):
        return 0.0
    class_weight = 0 if pd.isna(row.class_evidence_weight) else row.class_evidence_weight
    seat_weight = 0 if pd.isna(row.seat_evidence_weight) else row.seat_evidence_weight
    return (1 - anchor) * (1 - class_weight) * (1 - seat_weight) * (1 - row.pooled_evidence_weight)


def main():
    # The same committed inputs drive both the central count and the simulation.
    snapshot("0", "f4ce487", draws=0)
    snapshot("5", "HEAD", draws=0)
    evidence = pd.read_csv(ROOT / "data/raw/CATEGORY_PREF_FLOWS_LONG.csv")
    ranges = evidence.groupby(["Eliminated","AliveSet","Recipient"]).Share.agg(["min","max"])
    sources, cells, finals, prior_shares = [], [], [], []
    for name, stage in (("before", "0"), ("after", "5")):
        for scenario in SCENARIOS:
            trace = pd.read_csv(OUT / "results" / stage / f"{scenario}_rounds.csv")
            trace["is_deciding"] = trace["round"].eq(trace.groupby("division_key")["round"].transform("max"))
            weights = trace.apply(lambda row: estimated_prior_weight(row, name), axis=1)
            prior_shares.append([name, scenario, 100 * weights.gt(0).mean(),
                                 100 * (weights * trace.transfer).sum() / trace.transfer.sum()])
            group = trace.groupby(["eliminated","basis"]).transfer
            source = group.agg(rounds="size", transferred_share="sum").reset_index()
            source["all_rounds_pct"] = 100 * source.rounds / source.rounds.sum()
            source["all_transferred_pct"] = 100 * source.transferred_share / source.transferred_share.sum()
            source["within_origin_transferred_pct"] = (
                100 * source.transferred_share / source.groupby("eliminated").transferred_share.transform("sum")
            )
            sources.append(source.assign(scenario=scenario, stage=name))
            for row in trace.itertuples():
                alive = "+".join(sorted(set(row.alive_after.split("+"))))
                if row.is_deciding:
                    finals.append([name,scenario,row.division_key,row.eliminated,alive,row.basis])
                for party in PARTIES:
                    if party not in alive.split("+"):
                        continue
                    flow = getattr(row, f"{party}_flow")
                    # A junior exclusion with the senior still alive is not a category exit.
                    field = (row.eliminated, alive, party)
                    status = "no comparable field"
                    if row.eliminated not in alive.split("+") and field in ranges.index:
                        low,high = ranges.loc[field]
                        status = "inside" if low-1e-9 <= flow <= high+1e-9 else "outside"
                    cells.append([name,scenario,row.division_key,row.is_deciding,*field,flow,status])
    pd.DataFrame(prior_shares, columns=["stage","scenario","rounds_with_prior_pct",
                                       "estimated_prior_transferred_pct"]).to_csv(
                                           OUT / "ideology_provenance_shares.csv", index=False)
    pd.concat(sources).to_csv(OUT / "provenance_shares.csv", index=False)
    detail = pd.DataFrame(cells, columns=["stage","scenario","seat","deciding","origin","field","recipient","flow","status"])
    detail.groupby(["stage","scenario","deciding","status"]).size().rename("flow_cells").to_csv(
        OUT / "runtime_observed_range_check.csv")
    pd.DataFrame(finals,columns=["stage","scenario","seat","origin","field","basis"]).to_csv(
        OUT / "deciding_transfers.csv", index=False)


if __name__ == "__main__":
    main()
