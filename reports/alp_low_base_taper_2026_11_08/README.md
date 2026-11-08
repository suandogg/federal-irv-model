# Federal review: Labor low-baseline taper

Prepared 8 November 2026. This is an investigation only. No model code, Sheet or hosted app was changed.

Checked against the hosted testing app's branch, `suandogg/federal-irv-model` `codex/testing-forecast-2026-10-14` at `db7ab5f`. Its primary builder (`SRC/irv.py`), loaders, PVI and Forecast params match the local `testing/` folder. Only the newer structured-trial code in `forecast_engine.py` differs, and the default state-shock path used here is unchanged.

## Short answer

A taper is more justified federally than it was in Victoria. Federal Labor is now polling close to where the federal model breaks down, and federal history supports the taper's direction more clearly than the Victorian evidence did. It should go in as an opt-in Testing switch first, as in Victoria.

## Same mechanism as Victoria

1. **Additive step.** `apply_statewide_primary_adjustment` sets Labor to `max(target + 1.0 × ALP PVI, 0)`. ALP is not logit-transformed or anchored, so this is the same additive-then-clip step. The lowest ALP PVI is Indi at −0.257, so the central value clips at zero once the national target falls below about 25.7%.
2. **Simulation error.** `perturb_local_primaries` adds the same state shock (0.75pp) and seat residual (1.5pp) to Labor in every seat, floors the result at 1e-12, then rakes. A 1.3% Labor seat gets the same absolute error as a 40% one.

## Where federal Labor is now

The late-October Newspoll (26–29 Oct) had ALP 27, ON 28, Coalition 21 and Greens 13. The early-October Newspoll had ALP 29 and ON 28. The app's default scenario is still the 2025 result (ALP 34.56).

| Scenario | Lowest central ALP | Seats under 5% | Draws with any seat under 1% ALP |
|---|---|---|---|
| 2025 default (ALP 34.56) | Indi 8.9 | 0 | 0.2% |
| ALP 29, ON 28, LNP 20 | Indi 3.2 | 1 | 19.8% |
| ALP 27, ON 28, LNP 21 | Indi 1.3 | 3 | 52.7% |

At 27%, Indi's Labor vote is below 1% in half of all draws. Calare, Mackellar, Cowper and Kooyong are each below 1% in 4–10% of draws.

Draw counts use 1,000 draws, seed 20261014, the committed FORECAST PARAMS, and national and local primary perturbation only. They don't run counts.

## Historical check (AEC division first preferences, 2007–2025)

For each pair of consecutive elections, the check predicts each division's Labor primary from the earlier result plus the equal-seat national change. Divisions are matched by name across redistributions. Seats where Labor did not stand are dropped. The taper version restores the national mean through the seats at or above K.

Bias (predicted minus actual, pp) in seats where Labor started below 20%:

| Change | National ALP swing | n | Additive | Taper K=0.30 | Proportional |
|---|---|---|---|---|---|
| 2007→2010 | −5.6 | 2 | −3.1 | −0.2 | +0.5 |
| 2010→2013 | −4.4 | 8 | −4.0 | −2.0 | −1.6 |
| 2016→2019 | −1.7 | 19 | −2.5 | −1.7 | −1.7 |
| 2019→2022 | −0.6 | 23 | −1.0 | −0.7 | −0.7 |
| 2013→2016 | +1.5 | 24 | +0.3 | −0.3 | −0.3 |
| 2022→2025 | +1.8 | 29 | +0.4 | −0.5 | −0.5 |

- In every Labor fall, additive under-predicts Labor in low seats, by 3–4 points in the two large falls. The taper at K = 0.30 roughly halves that bias. Among seats below 30%, it cuts MAE from 2.65 to 2.23 in 2010 and from 2.73 to 2.10 in 2013. Fully proportional scaling does about as well (2.54 and 2.06), but it would also shrink swings in mid-range seats.
- In Labor gains, additive is slightly better (by 0.1–0.2pp MAE). The current scenario is a fall, so this costs little.
- **Robustness.** Dropping New England and Lyne, the Windsor and Oakeshott seats, leaves the conclusion unchanged: 2010→2013 low-seat bias is −2.3 additive vs −0.5 taper.
- **Limits.** Sample sizes below 20% are small. The largest historical fall is 5.6 points, while 2025→27% would be about 7.5. Redistributions are ignored. K = 0.30 is carried over from Victoria, not fitted here, although K = 0.20 and 0.25 both do worse in the falls.

## Prototype result (scratch only)

The same formula as Victoria's `cada488`: `ALP = B + swing × min(1, B / 0.30)` with `B = 0.3456 + ALP PVI`, and Labor's local shock multiplied by `min(1, share / 0.30)`. Because federal ALP `a` = 1.0, this maps exactly onto the existing step. Seats with B ≥ 30% are unchanged.

| Scenario | Indi central off → on | Draws with any seat <1% off → on | Equal-seat ALP mean off → on |
|---|---|---|---|
| 2025 default | 8.9 → 8.9 | 0.2% → 0% | 34.87 → 34.87 |
| ALP 29 / ON 28 | 3.2 → 6.6 | 19.8% → 0% | 29.51 → 29.95 |
| ALP 27 / ON 28 | 1.3 → 5.9 | 52.7% → 0% | 27.60 → 28.23 |

Central winners (single deterministic count):

- **ALP 27 / ON 28:** ALP 62 → 62, ON 40 → 40, LNP 32 → 29, IND 11 → 13, GRN 3 → 4, OTH 2 → 2. Changes: Ryan LNP → GRN, Groom LNP → ON, Grey ON → LNP, Cowper LNP → IND.
- **ALP 29 / ON 28:** ALP 77 → 77, LNP 29 → 26, ON 28 → 30, IND 11 → 12. Changes: Riverina ON → LNP, Goldstein LNP → IND, Groom, McPherson and Fairfax LNP → ON.

Labor's own seat count does not move. The taper matters through Labor preferences in non-Labor contests. Groom and Grey change by about 8–11 points of margin because a 1–2pp Labor gain flips which of IND and LNP is excluded third. That is existing knife-edge sensitivity in three-way contests, not an error in the taper, but it should be read before publishing.

## If it goes ahead

- Port `low_base_taper.py` from the Victorian branch. Apply it to the ALP additive branch in `apply_statewide_primary_adjustment` and to the ALP column of the shock in `perturb_local_primaries`, including the concentration and structured paths. Keep it off by default and add it to the forecast fingerprint.
- Use the stored national ALP baseline (`BASELINE_PRIMARY_BY_STATE` National, 34.56) as the B reference, not a hard-coded value.
- No floor.
- Decide whether the ~0.6pp equal-seat Labor overshoot is acceptable, as Victoria did, or should be removed with a small uniform offset on seats at or above K.
- Add tests: off equals current, on raises no seat above B ≥ K, no negatives, and zero-ALP seats stay zero.

## Files

`scripts/` contains the scripts used. AEC files were downloaded to a scratch folder, not committed. Run `backtest.py <dir with HouseFirstPrefsByCandidateByVoteTypeDownload CSVs named c_<eventid>.csv>`. Run the others from the federal repo root.
