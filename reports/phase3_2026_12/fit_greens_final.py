"""Fit the Greens-to-ON final-pair prior from direct and wider-field counts."""
from pathlib import Path
import pandas as pd

folder = Path(__file__).resolve().parent
evidence = pd.read_csv(folder/"coalition_on_evidence.csv")
green = evidence[evidence.coalition_party.eq("GRN")]
groups = []
for jurisdiction, field, weight in [("SA","ALP+ON",.65),("federal","wider",.25),("WA","wider",.10)]:
    observed = green[green.jurisdiction.eq(jurisdiction) & green.field_group.eq(field)]
    groups.append(dict(jurisdiction=jurisdiction, field=field, weight=weight,
                       exclusions=len(observed), mean_on=observed.share_to_on.mean()))
summary = pd.DataFrame(groups)
summary.to_csv(folder/"greens_final_evidence_summary.csv",index=False)
pd.DataFrame([dict(Field="ALP+ON", ShareToON=(summary.weight*summary.mean_on).sum())]).to_csv(
    folder.parents[1]/"data/raw/GREENS_ON_FINAL.csv",index=False)
