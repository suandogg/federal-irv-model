# Phase 2 rebuild inputs

- `task_e_proposal.csv` is the Task E proposed classification, with source and rationale fields for each candidate. The rebuild explicitly applies the approved Goodenough override.
- `HouseDopByDivisionDownload-31496.csv.gz` is the compressed [AEC 2025 House distribution](https://results.aec.gov.au/31496/Website/HouseDownloadsMenu-31496-Csv.htm) from Task D. It supplies observed 3CP and 2CP rounds and preference recompilation.
- `legacy_baseline.csv` is the baseline from commit `0ab1e1b` and supplies the existing ALP–Coalition 2PP reference.
