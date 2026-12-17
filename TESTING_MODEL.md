# Federal Model — testing

Created 14 October 2026 by copying `combined_model_dev`. Original app and source workbook are unchanged. House, Senate and Dashboard remain available; Forecast covers the House only.

## Open the app

From this folder: `python3 -m streamlit run app.py`. Choose **Forecast**, enter national primaries and select **Run House forecast**. Opening Forecast does not run simulations. Results disappear when calculation inputs or source code change.

The isolated testing workbook is https://docs.google.com/spreadsheets/d/11Iu9neJkvUDN0VZioO57BzzmkuGUbXqF-_ghWi2gwxE/edit

- `PARAMS`: existing central federal calculation settings.
- `FORECAST PARAMS`: strict uncertainty/run controls; edit Value in column C.
- `DISPLAY PARAMS`: forecast title, probability decimals, seat-table visibility and party chart colours; edit column C. Invalid presentation values warn and default.

The app reads the testing workbook ID from `sheet_id.txt`; production sheet-ID environment variables cannot redirect it. An explicit `FEDERAL_TESTING_SHEET_ID` override is supported. Live refresh requires the existing service-account credential configuration (`gcp_service_account` in Streamlit secrets or `FEDERAL_IRV_GOOGLE_CREDENTIALS_JSON`) and read access to the new workbook. No secrets were copied. Without credentials the app explicitly uses the committed 14 October connected-workbook snapshot. The Drive connector used during development is not a credential available to a hosted Streamlit process. To host separately, use `testing/app.py` as the entry point and configure those credentials on that deployment.

## Method

Uses the existing production primary builder, partisan strengths, independent presence rules and full candidate-aware IRV count. No simplified simulation-only count, Victorian ON siphoning or Senate probabilities were introduced. Central model parameters remain fixed; no unsupported parameter uncertainty controls are exposed.

National party errors use independent provisional SDs before projection to 100%. State/territory shared errors and seat residuals are rebalanced to preserve each production draw's equal-seat aggregation and structural zeros. These totals need not equal the entered national target because the existing primary builder preserves PVI-anchored GRN/IND geography. Zero support in a production draw remains zero under local noise; candidate eligibility itself is fixed by the existing builder.

Preference perturbation occurs after the federal engine selects central flows. Exact-seat/perfect AEC/exact candidate transfers use exact-source SD; posterior, shrunk and projected candidate evidence use pooled-source SD; other evidence/matrix/ideology/special assumptions use generic SD. One origin/recipient shock is shared across seats and continuing fields, plus a shared classification-specific ON-recipient shock. Candidate transfers are perturbed once, preserving structural zeros. Widths are provisional transport assumptions, not sample-size estimates.

LNP is the Liberal–National Coalition. Majority is derived from the loaded electorate roster (currently 150 seats, majority 76). Formation events overlap and represent arithmetic only. ALP+GRN or ALP+IND routes are counted once; LNP+ON includes an explicit tied-leadership result. Neither bloc reaching majority is reported as arithmetic, not a claim that government cannot form. Independent support is not predicted.

All draw allocations must be complete. Balancing failure aborts the run. Means sum to House size; medians and quantiles need not. A winning margin means winner share above 50%. Monte Carlo errors measure simulation noise only. More draws do not calibrate assumptions; zero simulated wins does not mean impossible.

## Reproduction and outputs

`python3 run_forecast.py` regenerates `reports/forecast/` from the committed snapshot, 200 draws and seed 20261014 using the app's default central scenario: ALP 34.56, LNP 31.82, GRN 12.20, ON 6.40, IND 7.27, OTH 7.75. These are inherited scenario inputs, not current polling estimates.

Downloads include seat probabilities and MCSEs, party seat counts by draw, national primary targets by draw, seat winners by draw and a manifest. The source hash covers every SRC Python file. The calculation fingerprint includes primary/evidence data, model parameters, candidate evidence, central primaries, uncertainty settings and calibration. The UI additionally includes sync status when invalidating cached results. Narrower/wider runs scale SDs only and never edit the workbook.

`python3 -m pytest tests` checks zero-SD full-House winner/margin/2PP parity, reproducibility, immutability, totals, probabilities, structural zeros, government boundaries, strict validation and source-specific preference effects. The full production count is reused without optimisation, so there is no alternate fast-count implementation requiring separate parity.

Live native Sheet values and formatting were read back after creation. The Forecast and DISPLAY PARAMS tabs were also inspected in the browser. Hosted deployment has not been performed.

## Hosted testing deployment

The hosted branch retains the model input data already committed in the existing federal repository. Only app code and non-sensitive forecast/display defaults are newly published. The local connected-workbook snapshot and example-run outputs are not published to GitHub. Live refresh uses the isolated testing workbook once service-account credentials are configured.

## Expanded display controls — 14 October 2026

DISPLAY PARAMS now contains 74 presentation controls in the same seven-column schema as the state model: Section, Parameter, Value, Default, Type, Allowed values, Explanation. Edit Value in column C; choose Refresh Google Sheet inputs. Existing title, precision, visibility and party colours were preserved during migration. Old COLOUR_ALP-style aliases remain readable; canonical colours now use ALP_COLOUR-style names.

Theme presets/custom palette, fonts and sizes, page width and spacing, card styling, view/navigation labels, party names/order/colours/text colours, table height/index/precision, interval/histogram/table modes, outcome bars/tables, chart labels/size/opacity/grid/value/majority toggles, zero-seat-party visibility and Dashboard chamber layout/formation visibility are supported. Controls without a federal counterpart were omitted. The majority line derives from the House roster; SEAT_AXIS_MAX is presentation only. Invalid values warn and use defaults. Display labels and order do not modify internal party codes or counts.

All views share one cached input refresh before reading presentation settings, so a single refresh applies newly downloaded colours, labels and navigation without needing another view switch. The hosted testing app now has an authorised existing Google service-account connection; successful refresh of all 27 runtime tabs was verified. No private keys are stored in the repository.

Validation: 94 tests passed; House, Forecast, Senate and Dashboard smoke tests passed. Histogram, interval and event-chart rendering, validation fallback and display/input immutability are covered.

## Labor low-baseline taper (review switch) — 8 November 2026

**Update 11 December 2026: on by default** (owner approval). `load_params()` adds the taper config (`DEFAULT_ALP_LOW_BASE_TAPER` in `SRC/constants.py`), so the app, forecast exports, the website release script and the browser calculator all use it. The sidebar checkbox **Labor low-baseline taper** starts on and can switch it off; the legacy builder has none. Evidence: Victoria 2026 and the federal AEC backtest below support it; SA 2026 does not (two of three). At the 3 Dec targets the central count moves ALP 67→64, ON 42→45, LNP 32→29, IND 5→7, GRN 2→3 (Mackellar and Curtin LNP→IND, Dunkley ALP→ON, Griffith ALP→GRN, Bonner ALP→LNP, Fisher and Forrest LNP→ON): Labor rises in low-Labor seats and, with national totals held, falls slightly elsewhere.

Original note (8 November): the sidebar checkbox was off by default, and with it off results matched `db7ab5f`.

When on, it changes only Labor in divisions whose baseline Labor share, `B = national 2025 ALP + ALP PVI`, is below K = 0.30:

- **Swing:** `ALP = B + (target − national 2025 ALP) × min(1, B / 0.30)` replaces `target + PVI`. Divisions at or above 30% are unchanged. The zero clip remains, and there is no floor.
- **Forecast local error:** Labor's state and seat shocks are multiplied by `min(1, share / 0.30)` in every geography mode. The structured concentration term is already proportional to share, so it is left as is. RNG streams are unchanged.

The House, Forecast and Dashboard views share the switch, and the Senate is unaffected. The forecast fingerprint and manifest record the setting. Code is in `SRC/low_base_taper.py`, with hooks in `SRC/irv.py` and `SRC/forecast_engine.py`. Tests are in `tests/test_low_base_taper.py`. The review and AEC 2007–2025 backtest are in `reports/alp_low_base_taper_2026_11_08/`.

**Why.** At the late-October 2026 Newspoll level (ALP 27, ON 28, LNP 21), additive swing put Indi at 1.3% Labor centrally and below 1% in about half of draws. In the 2010 and 2013 Labor falls, additive swing under-predicted low-Labor divisions by 3–4 points, and the taper roughly halved that bias. K is carried over from Victoria, not fitted.

**Effect at ALP 27 / ON 28** (200 draws, default settings): average seats ALP 65.5 → 65.4, LNP 33.9 → 32.1, IND 9.9 → 11.6. Labor's average across divisions sits about 0.6pp higher than with the switch off. Groom and Grey are sensitive to exclusion order and can change winner on small Labor movements.

## Central PARAMS validation

The runtime requires all active scalar keys and complete primary strength and UseLogit blocks. It rejects unknown and duplicate scalar keys and invalid values. Rows marked legacy are recognised for workbook compatibility and have no runtime effect. Conditional rows may be inactive under the committed switches. The legacy preference matrix, minor-party uplift and geography blocks at the top of PARAMS are unused by the Python count.

## National House targets and One Nation geography

The House national primary adjustment balances averages weighted by 2025 formal votes to the entered national targets after constructing seat primaries. The separately labelled supported-AEC calibration switch concerns preferences. The local forecast perturbations preserve the adjusted equal-seat averages.

`One Nation contests` in SEAT_HELPER accepts Yes or No. Blank inherits the 2025 candidate roster. An explicitly enabled new seat starts from the national ON share before national calibration. `ON_GEOGRAPHY_B` in FORECAST PARAMS controls the logit slope of 2025 ON seat geography and defaults to 0.9. If a refreshed Sheet tab omits the row, the app uses 0.9 and reports that fallback in the forecast settings caption. The 2025 replay sets the slope to 1.0 explicitly. The ON entries in the legacy A and UseLogit columns are retained for scenarios without historical anchor inputs.

## Metro error widths and reported two-party figures — 11 December 2026

- **Metro widths (bug fix):** seat classes are written "Inner metro" and the fitted tables "InnerMetro", so 88 metro seats used the party-wide width and an independent-wave weight of 0.75. They now use their fitted values. Cells that were never fitted still use the party-wide width. Central counts and random streams are unchanged.
- **Reported pairs:** `ALP_2PP`, `ALP_ON_2CP` and the three-party shares now come from the candidate count, not a separate six-category count. Each follows the real count until that count would exclude the last candidate of a reported party, then protects that candidate. Where the real final two are the reported pair, the figures are equal. Winners, finalists, traces and seat counts are unchanged.
- **Tests:** `tests/test_metro_error_widths.py`, `tests/test_reported_pairs.py`.

## Retirement and first re-election effects — 10 December 2026

Ported from the Victorian model's `LOWER_SEAT_ADJUSTMENTS` (owner request, 10 Dec). Before this, the federal model had no retirement or sophomore effect: a retiring member's personal vote stayed in the 75/25 lean, first-term members got no bonus, and the roster's `retiring` flag only widened the seat's error (uncertainty stratum).

- **Inputs:** `data/raw/SEAT_ADJUSTMENTS.csv`, seeded by `tools/build_seat_adjustments.py` and editable in the workbook's SEAT_ADJUSTMENTS tab, which the app syncs like ROSTER_2028. Rules:
  - *First re-election:* every 2025 winner who was not the sitting member (AEC `HistoricElected = N`) and had never been elected to the House (31 rows), plus Farrer's 2026 by-election winner (ON). Same-party successors count, as in Victoria. Excluded: Goldstein (Tim Wilson, member 2016–2022) and Bradfield (independent).
  - *Retirement:* the holder's party where `ROSTER_2028.retiring = yes` (Capricornia); and the party that held the seat in 2025 when its member has since left it: Farrer (Ley resigned) and New England (Joyce joined One Nation). Joyce's personal vote moving to One Nation is not modelled.
  - *Independents:* excluded; `ind_candidate_status` already carries their personal vote.
- **Mechanism (`SRC/seat_adjustments.py`):** additive percentage points in the party's seat primary (−retirement, +bonus, +manual; row values override the defaults). All effects in a division apply at once; the opposite movement is shared proportionally across the other contesting parties; a party with no vote is never introduced. The national calibration that follows restores the poll targets, so the effect is redistribution between seats. The legacy builder and the 2025 replay have no adjustments.
- **Sizes:** Victorian defaults, 1 pp each (`DEFAULT_RETIREMENT_PENALTY_PP`, `DEFAULT_SOPHOMORE_BONUS_PP` in `SRC/constants.py`). They were not refitted on federal results (owner decision: not chosen by comparing outcomes).
- **Uncertainty:** each draw shifts both defaults by a shared normal shock, SD `RETIREMENT_EFFECT_SD_PP` and `SOPHOMORE_EFFECT_SD_PP` (0.3 pp, the Victorian values; clipped to 0–10). They use their own random stream (seed sequence [SEED, 11]), so every other draw is unchanged. If the FORECAST PARAMS tab omits them, the defaults apply.
- **Effect at the 3 December targets (central count):** ALP 63→65, LNP 33→32, GRN 3→2; Griffith (GRN→ALP) and Bonner (LNP→ALP) change. The national calibration moves other seats by at most 0.21 pp.
- **Tests:** `tests/test_seat_adjustments.py`.


## New MRP release

**OTM-027.** Latest publication only. No expiry, averaging, vendor discount or automatic ramp. Review the interim 25% in the final three months. Only primary patterns for ALP, Coalition and Greens enter. PRISM retains ON, roster independents, Other, preference transfers and uncertainty settings.

1. Save the original and check the vendor, dates, sample, boundaries and a few divisions. Use primary percentages with headers division, ALP, LNP, GRN, ON, IND, OTH. Labor, Coalition, Greens, One Nation, Independents and Other are also recognised. Aggregate Coalition affiliates exactly once first. Omit ON if unpublished. Omit IND if pooled in Other. Never paste projected winners or 2CP as primaries. For a previous map supply an audited old,new,weight CSV via `--crosswalk` with each new division's origin weights summing to one. Use the true old vintage in `--boundaries`. The current model uses FED_2025 with Grey renamed O'Donoghue.
2. From the model root, stage a new file and validate. This replay uses December's Table 5 extract. Substitute your source and metadata. To retain multiple releases add `--append-to data/raw/MRP_SEAT_PRIMARIES.csv` to convert. It will refuse older dates. A single replacement file should also be newer than the last log entry.

```sh
python3 tools/mrp_release.py convert \
  ../otm-docs/reference/redbridge_compare_2026-12-16/prism_vs_redbridge_seats.csv \
  data/raw/MRP_NEXT.csv --vendor Accent/RedBridge --release 2026-12-16 \
  --start 2026-11-16 --end 2026-12-03 --sample 4461 --boundaries FED_2025
python3 tools/mrp_release.py validate data/raw/MRP_NEXT.csv
```

3. Use the intended national targets in ALP LNP GRN ON IND OTH order. The example holds the 3 Dec vector fixed. Use a fresh output folder. Start with 50 draws for a quick check and use 1,000 for the recorded comparison. For a previous-release comparison rerun the same command with the old filename and a different output folder.

```sh
python3 tools/mrp_compare.py /tmp/mrp-review-20261216 --source MRP_NEXT.csv \
  --weight .25 --draws 1000 --targets 25.77 23.05 13.65 25.95 5.50 6.08
```

4. Review expected.csv, changes.csv, probabilities.csv, the two manifests and maximum national errors. Inspect close favourite switches and independent contests. Replace the tracked CSV only after checks pass, run `python3 tools/mrp_release.py validate` and record source, dates, n, boundary map, category caveats, hash and comparison path in [MRP_RELEASES.md](MRP_RELEASES.md). Commit input and log together.
5. In FORECAST PARAMS set MRP_SOURCE_FILE to MRP_SEAT_PRIMARIES.csv, MRP_PARTIES to the single cell `ALP,LNP,GRN` and MRP_WEIGHT to `0.25` when authorised. Zero disables it. Missing rows default to those file and party settings with weight zero. Check the active settings after any input refresh, which can replace local parameters. A historical run must use an input frozen at that cutoff.

The standard file has vendor, release_date, fieldwork_start, fieldwork_end, sample_size, boundaries, categories, division and the six shares. Dates use YYYY-MM-DD. Validate all current divisions exactly once per release, a unique publication per date and seat sums within 2 points of 100. Categories are six, pooled, no_on or no_on_pooled. Pooled IND stays blank in the file. The loader splits that residual using the division's 2025 IND share of IND plus OTH, assigning it to OTH when both were zero. Missing ON stays unknown. In pooled releases the residual can include ON, so these minor estimates are for input reconciliation only.

The model divides each selected pattern by its turnout-weighted mean and alternates column and seat scaling to match PRISM margins and the seat's available three-party mass. Each draw carries the calibrated mean change into the shocked PRISM matrix. Both comparison arms account for any missing junior Coalition candidate once and restore turnout-weighted targets before that change. The disabled ordinary engine keeps its original equal-seat shock balance and subsequent candidate adjustment. The matched control therefore isolates geography. Source hash and settings enter the forecast fingerprint.
