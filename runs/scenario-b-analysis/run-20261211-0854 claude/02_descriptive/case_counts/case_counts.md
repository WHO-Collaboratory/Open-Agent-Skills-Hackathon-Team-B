# Case counts (skill B2_epi_case-counts)

Input: `data-scenario-B/processed/outbreak_data_processed_2026-04-29.xlsx`, sheets `linelist`, `alerts`
(Stage 1 outputs not available; see ../DATA_SOURCE_LOG.md). No `B2_epi_confirmed-count` de-duplicated file existed,
so the line list was **de-duplicated in memory** with the fixed procedure of the bundled onset-to-outcome
script (exact duplicates, same id, id-missing compatible matches; see `../dedup_audit.csv` and `../scripts/dedup.py`).
Last day included: 2026-04-28. No names or ids copied.

Definitions (data dictionary): **Confirmed case** = tested positive; **Not a case** = tested negative;
**Suspected case** = not tested yet (no result). Proportion confirmed = confirmed / (confirmed + Not a case),
Clopper-Pearson exact 95% CI (scipy beta quantiles, equivalent to R `binom.test`). Suspected cases are not in the denominator.

## Overall

| | processed-sheet rows | de-duplicated | briefing anchor |
|---|---:|---:|---:|
| Records | 52,957 | 51,684 | 51,673 |
| Confirmed | 8,852 | 8,642 | 8,642 |
| Suspected | 1,972 | 1,928 | 1,928 |
| Not a case | 42,133 | 41,114 | 41,103 |
| Deaths among confirmed+suspected | 122 | 120 | 122 |

- Proportion confirmed among tested: **0.1737 (95% CI 0.1704-0.1770)**,
  n tested = 49,756; 1,928 suspected (untested) reported beside it.
- Deaths: confirmed 116, suspected 4; Not a case 46 (other illnesses, excluded from disease numerators). No CFR is estimated here.
- Reconciliation: confirmed and suspected match the briefing exactly after de-duplication; Not a case is +11
  (41,114 vs 41,103), i.e. 11 residual ruled-out records that the fixed rule could not merge (id-missing rows with
  no unique compatible partner, 1 ambiguous). Deaths: the 122 anchor equals the count of death **rows** in the
  processed sheet; 2 of those rows are duplicate records of persons already listed, giving 120 de-duplicated deaths.

## Alerts sheet comparison

Alerts 118,543; investigated 110,704; validated 64,182 (by date of alert, up to 2026-04-28).
Validated alerts (64,182) exceed line-list records (51,684); they need not match because the alerts sheet counts by
**date of alert**, the line list by entry (investigation/reporting), and validated alerts awaiting entry are not yet listed
(see ../surveillance/ for the cascade by ward).

## Limitations
- Proportion confirmed is not a positivity rate over time/place and not an attack rate.
- 'Not a case' is kept out of all later disease numerators (checked in attack_rate/ and epi_curve/).
