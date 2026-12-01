# Federal website compatibility

Both exact draw-observer anchors in the website preparation script still match the engine. The unchanged website bridge accepts the Phase 2 runtime. The only new runtime CSV is `data/raw/ROSTER_2028.csv`. The snapshot also needs the new `SRC/roster.py` module and the updated PARAMS, candidate classification, baseline, PVI and flow tables. The existing open-file audit captures the roster and module. Rebuild source files in `data/phase2/`, research outputs and the Streamlit sync manifest are outside the browser runtime dependency set.

To verify the release candidate from the same committed snapshot, run the Task H script with the Phase 2 worktree as `--repo` and the same full commit on both sides:

```sh
python3 parity.py --repo '../../federal_irv_model_phase2' \
  --streamlit-commit <commit> --website-commit <commit> --label phase2_matched
```

The audited website preparation command was also exercised with all output in temporary storage. The release should apply the owner-approved federal polling IND/OTH split during website relaunch, then recheck the frozen bundle and app deployment from the chosen SHA.
