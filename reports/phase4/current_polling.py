"""Read the release receipt and refresh its aggregate using a read-only poll extract."""
from datetime import date
import importlib.util
import json

from history import OUT, ROOT

WEBSITE = ROOT.parents[1]/"State Model/election-website"
spec = importlib.util.spec_from_file_location("website_polling",WEBSITE/"scripts/polling.py")
polling = importlib.util.module_from_spec(spec)
spec.loader.exec_module(polling)
snapshot = json.loads((OUT/"data/live_federal_polls.json").read_text())
polls = polling.records(snapshot)
now = polling.aggregate(polls,date.fromisoformat(snapshot["captured_at"]),federal=True)
vals = now["values"]
weights = {row["id"]: row["weight"] for row in now["weights"]}
splits = []
for poll in polls:
    raw = poll["raw"]
    if poll["id"] in weights and raw["IND"] is not None and raw["OTH"] is not None:
        remainder = raw["IND"]+raw["OTH"]
        if remainder > 0:
            splits.append((weights[poll["id"]],raw["IND"]/remainder))
share = sum(w*p for w,p in splits)/sum(w for w,p in splits) if splits else .5
targets = {p:round(vals[p],2) for p in ("ALP","LNP","GRN")}
targets["ON"] = round(vals["ONP"],2)
targets["IND"] = round(vals["RES"]*share,2)
targets["OTH"] = round(100-sum(targets.values()),2)
frozen = json.loads((WEBSITE/"data/federal-model/aggregate.json").read_text())
result = {"as_of":now["as_of"],"latest_fieldwork":now["latest_fieldwork"],"poll_count":now["poll_count"],
          "pollster_count":now["pollster_count"],"split_donors":len(splits),"ind_fraction":share,
          "targets":targets,"horizon_months":16,"frozen_targets":frozen["targets"],
          "frozen_manifest":json.loads((WEBSITE/"data/federal-model/manifest.json").read_text())}
(OUT/"current_polling.json").write_text(json.dumps(result,indent=2)+"\n")
print(result)
