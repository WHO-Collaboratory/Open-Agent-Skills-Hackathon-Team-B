---
name: forecast-evaluation
description: >-
  Guides method- and tool-neutral probabilistic forecast and nowcast evaluation from vintage scoping and multi-scale visual criticism through canonical verification, multivariate trajectory scoring, collective relative scores, and checklist reporting.
  Use when evaluating, comparing, or visualising epidemiological forecasts or nowcasts in any language, directly or after nowcasting, rt-estimation, or forecasting.
  Do not use for fitting delay distributions, estimating Rt, or building nowcast/forecast models.
license: MIT
---

# Forecast Evaluation

Follow stages 1 to 5 in order and append each exit gate to `evaluation-analysis-log.md` in the user's project before reading the next stage.
Read only one reference file at a time.

## Session Setup & Workflow Selection (First-Invocation Intake)

Before writing any scoring or visualisation code:
1. **Check for an active session profile**: Check conversation context and `outputs/00_modeling_session.json`. If active (`"persist_for_session": true`), display a 1-line summary (language, compute, time budget, implementation style), allow per-skill overrides, and skip re-asking. Pre-fill any answers already stated in the prompt.
2. **If unset, ask these 5 questions in one concise exchange** (never force a language or package; never install packages without consent):
   - **Language**: Which programming language should scripts be written in? (e.g., Python, R, Julia, or other.)
   - **Compute available**: `laptop` (<=4 cores / <=16 GB RAM), `workstation` (8–32 cores), `hpc` (cluster), or `gpu`?
   - **Time budget**: `rapid` (<15 min), `standard` (15–60 min), or `deep` (>1 hr / publication-grade)?
   - **Implementation style**: `from_scratch` (minimal/standard libraries), `existing_packages` (established scoring packages in your language), or `hybrid`?
   - **Session persistence**: Save these choices to `outputs/00_modeling_session.json` for this session/project so other modelling skills inherit them automatically?
3. **Recommend an evaluation workflow & confirm**:
   - `from_scratch`: vectorised proper scoring kernels (exact WIS, fair/EDF CRPS, Energy Score, Variogram Score, `log1p` CRPS, Funk bias, Czado non-randomised PIT, origin-clustered block bootstrap).
   - `existing_packages` / `hybrid`: R (`scoringutils`, `scoringRules`), Python (`scoringrules`, `properscoring`), Julia (`ScoringRules.jl` via `epiaware-packages`).
   - Adjust bootstrap replicates (`200` for `rapid`, `1,000+` for `standard`/`deep`) and multi-scale visual panels to fit compute and time budget.
4. **Persist & implement**: Write `outputs/00_modeling_session.json` (`schema_version`, `language`, `compute`, `cpu_cores`, `time_budget`, `implementation_style`, `preferred_packages`, `persist_for_session`, `confirmed_on`, `overrides`) if opted in, then generate relative-path, seeded evaluation scripts in the user's chosen language.

## Sequential Stages

- Stage 1 (start here): [references/01-scope-and-audit.md](references/01-scope-and-audit.md)
- Stage 2 (after Stage 1 log entry): [references/02-visual-criticism.md](references/02-visual-criticism.md)
- Stage 3 (after Stage 2 visual findings): [references/03-verify-canonical.md](references/03-verify-canonical.md)
- Stage 4 (after Stage 3 commit-before-reveal pass): [references/04-score-and-compare.md](references/04-score-and-compare.md)
- Stage 5 (after Stage 4 scoring and calibration): [references/05-report-and-handoff.md](references/05-report-and-handoff.md)

## On-Demand References

- Visualisation gallery and plot checks: [references/visualisation-checklist.md](references/visualisation-checklist.md) (read during Stage 2)
- Scoring formulae and pitfalls: [references/scoring-guide.md](references/scoring-guide.md) (read during Stages 3 and 4)
- Evaluation reporting checklist: [references/evaluation-checklist.md](references/evaluation-checklist.md) (read during Stages 1 and 5)
- Canonical static fixtures: [assets/fixtures/README.md](assets/fixtures/README.md) (read during Stage 3, verify `assets/fixtures/SHA256SUMS` digest `95d7386f0a2d6494cbf81d9bce405c803e41636b42cf236a20f49c681c522eb7`, then run `shasum -a 256 -c assets/fixtures/SHA256SUMS`)

## Fast-Entry Rule

If the user asks only to verify scoring code (Stage 3) or audit an evaluation report (Stage 5), record the Stage 1 target schema, truth cutoff, and baseline in `evaluation-analysis-log.md` first.
Never inspect `assets/fixtures/reference/tier2/` before committing blind fixture outputs to `evaluation-analysis-log.md`.

## Assumptions Checklist
Alongside the 12-item evaluation checklist (`references/evaluation-checklist.md`) in `evaluation-analysis-log.md`, verify and log:
- [ ] **Prospective vintage hygiene (`origin: Data-dictated`)**: Actual data-filtering code audited for `data_vintage_used <= origin_date` across every scored origin (`handling: Bias-Analysis`).
- [ ] **Model-independent matured truth (`origin: Data-dictated`)**: Evaluation truth uses matured counts after declared `truth_delay` or a common later vintage — never model-mapped interim counts (`handling: Bias-Analysis`).
- [ ] **Fair vs EDF estimator (`origin: Analyst choice`)**: Fair estimator (`1/(m(m-1))`) used whenever ensemble draw counts `m` differ across models (`handling: Sensitivity`).
- [ ] **Scale transform & collective relative scores (`origin: Analyst choice`)**: Transform applied *before* scoring (`CRPS(log(1+X), log(1+y))`), and relative scores computed strictly as ratio of means on matched target intersections (`handling: Sensitivity`).
- [ ] **No forecaster's dilemma (`origin: Analyst choice`)**: Stratified scoring slices only by origin-defined regimes, never by realised peaks; extremes scored with threshold-weighted proper rules (`handling: Bias-Analysis`).
- [ ] **Origin-clustered uncertainty (`origin: Analyst choice`)**: Paired score differences quantified via block bootstrap over forecast origins (`handling: Propagate`).
