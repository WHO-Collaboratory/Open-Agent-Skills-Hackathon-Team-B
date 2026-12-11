# Analyses

> [!NOTE]
> **Status:** Living section maintained by `wiki-publisher`. Last updated **2026-12-10**. Re-running any analytical skill and publishing via `wiki-publisher` refreshes pages, figures, and aggregate tables in place.

[[_TOC_]]

## Published Analyses

<!-- wiki-publisher:start -->
| Page | Originating Skill | Status | Data Cut-Off | Summary |
|---|---|---|---|---|
| [Real-Time Outbreak Nowcast](Analyses/Outbreak-Nowcast.md) | `outbreak-nowcast` | **Completed** | 2026-04-28 | NB-GAM & Mack Chain-Ladder real-time nowcast (7d=8,969 vs raw 1,908; alerts Spearman 0.981; retrospective WIS 13.3 vs raw 117.1 [relWIS 0.113]; EpiNow2 Rt 1.39, Cori Rt 1.38 vs naive raw 0.63; 12/12 audit). |
| [Outbreak Forecast (4-Week Projection)](Analyses/Outbreak-Forecast.md) | `outbreak-forecast` | **Completed** | 2026-04-28 | Zero-leakage modular SEIRV 4-week forecast (peak 14 May at 4,736/d; 103,410 cases; 14d WIS=32.2 vs Persistence 677.5; SEIRV Rt 1.36 vs EpiNow2 1.24 & Cori 1.36; ward Spearman 0.956; 15 assumptions logged; 12/12 audit). |
| [Clinical Severity Estimates](Analyses/Clinical-Severity.md) | `outbreak-severity` | **Completed** | 2026-04-28 | Delay- and blanking-adjusted severity pyramid (CFR 3.19% vs naive 1.34%/2.38%, IFR 1.09%, CHR 15.48%, HFR 16.84%, Hosp TND VE 54.6% vs crude 25.8%, U-shaped GAM dAIC=-174; 12 assumptions logged; 12/12 audit). |
| [Modeling Assumptions Register (Cross-Skill)](Analyses/Modeling-Assumptions-Register.md) | `outbreak-nowcast` / `outbreak-forecast` / `outbreak-severity` | **Completed** | 2026-04-28 | Consolidated register of all 37 explicit modeling assumptions (7 flagged `Requires-Human-Review`) with exact values/priors, sensitivity & naive-baseline checks, failure modes, and reviewer actions. |
| [Modeling Integrity, Adaptability & Multi-Format Audit](Analyses/Modeling-Integrity-Audit.md) | `modeling-audit` | **Completed** | 2026-04-28 | Cross-skill verification: 12-gate integrity audits (M1–M12) across nowcast, forecast & severity, zero-leakage hindcasts, dual Cori + EpiNow2 Rt, 4-tier parsimony, and multi-format parity. |
<!-- wiki-publisher:end -->

## How Analytical Skills Populate This Section

Analytical skills (`nowcasting`, `rt-estimation`, `forecasting`, `severity-estimation`, `intervention-effectiveness`, and other domain skills) remain standalone and repo-agnostic. The `modeling-audit` meta-skill verifies integrity, anti-leakage, calibration, and parsimony (`M1–M12`), `human-review-report` provides substantive crude back-of-envelope checks and human decision verdicts, and the separate `wiki-publisher` skill handles wiki formatting, `.attachments/` routing, `.order` maintenance, formal registration (`_tools/wiki_registry.json`), PII gating, and 12-criterion link verification.

::: mermaid
flowchart LR
  D["Processed Surveillance Data (Any Format)"] --> N["nowcasting"]
  N --> RT["rt-estimation"]
  D --> S["severity-estimation"]
  RT --> IE["intervention-effectiveness"]
  N --> F["forecasting"]
  RT --> F
  S --> F
  IE --> F
  F --> A["modeling-audit (M1-M12) + human-review-report"]
  S --> A
  IE --> A
  A --> P["wiki-publisher (--mode register)"]
  P --> W["Living Wiki (Analyses + .attachments/ + wiki_registry.json)"]
  P --> V["check_wiki.mjs (12/12 Gates)"]
:::
