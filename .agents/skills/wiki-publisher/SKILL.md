---
name: wiki-publisher
description: Dump and publish outputs from any outbreak analytical skill (forecast, clinical severity, SitRep, spatial, or future domain skills) into an Azure DevOps-style markdown living wiki, sync the installed skills catalogue into the wiki, and verify links, attachments, viewer compatibility, and zero PII leakage. Use when asked to publish, dump, sync, or populate analysis results, reports, figures, CSVs, or skills documentation into the wiki (e.g., Documentation/).
---

# Wiki Publisher

Publish verified outputs from any analytical skill—markdown reports, figures (`.png`/`.svg`/`.pdf`), and aggregate CSV tables—into an Azure DevOps–style markdown wiki (`Documentation/` by default, or any `--wiki-root`), keep parent hub pages, `.order` files, `Home.md`, and `Skill/Available-Skills.md` synchronized, and verify the entire wiki against 12 objective pass/fail criteria.

This skill forms a **separate publishing layer** from analytical skills (`nowcasting`, `rt-estimation`, `forecasting`, `severity-estimation`, `intervention-effectiveness`, etc.): analytical skills remain standalone and focused on scientific rigor, while `wiki-publisher` owns all wiki conventions, attachment routing, LaTeX-to-Unicode sanitization, PII gating, and link validation.

---

## Inputs & Prerequisites

- **Target wiki root**: Any Azure DevOps–style markdown wiki directory containing `Home.md` and `.order` (default: `Documentation`).
- **Source analysis folder** (for `--mode analysis`): A completed analytical output directory containing a markdown report (`*.md`), optional `figures/` (`.png`, `.svg`, `.jpg`, `.pdf`), and optional `outputs/` (aggregate `.csv` files).
- **Skills directory** (for `--mode sync-skills`): Directory containing skill folders with `SKILL.md` (default: `.agents/skills`).
- **Runtime**: Zero-dependency **Node.js** (`node >= 18`, using only `node:fs` and `node:path` — works 100% offline with no `npm install`).
- **Privacy invariant**: Never copy or publish raw line lists, contacts, serosurvey rows, personal names (`case_name`, `contact_name`, `named_by`, `from`, `to`), or record `id` values into any wiki page or `.attachments/` file.

---

## Phase 1: Mandatory Pre-Flight Checks

Before writing anything to the wiki:
1. Verify `<wiki-root>/Home.md` and `<wiki-root>/.order` exist.
2. Verify the source analysis report and figures/CSVs exist and passed their originating skill's verification checks.
3. Confirm the target `--page` name follows Azure DevOps hyphenated naming (e.g., `Outbreak-Forecast`, `Clinical-Severity` — no spaces or underscores).
4. Read [`references/wiki_conventions_and_traps.md`](references/wiki_conventions_and_traps.md) for the exact viewer rules (no MathJax, `.attachments/` depth resolution, idempotent markers, PII guardrails).

---

## Phase 2: Publish Analysis Outputs (`--mode analysis`)

Run the bundled zero-dependency publisher script for any completed skill run:

```bash
node .agents/skills/wiki-publisher/scripts/publish_to_wiki.mjs \
  --mode analysis \
  --wiki-root Documentation \
  --section Analyses \
  --page Outbreak-Forecast \
  --title "Outbreak Forecast (4-Week Projection)" \
  --source-dir forecast_4weeks \
  --report forecast_4weeks/forecast_report_2026-04-29.md \
  --skill forecasting \
  --status "Completed" \
  --cutoff 2026-04-28 \
  --summary "One-line headline summary for the parent hub table."
```

What this script does deterministically and idempotently:
1. **Hard PII gate**: Scans all CSV headers in `<source-dir>/outputs/` and the report text for forbidden personal identifier columns (`case_name`, `contact_name`, `named_by`, `from`, `to`, `id`, `patient_name`). Aborts non-zero before touching the wiki if any hit occurs.
2. **Attachment routing**: Copies figures and aggregate CSVs into `<wiki-root>/.attachments/<slug>/` and rewrites local `figures/...` and `outputs/...` markdown links to relative `../.attachments/<slug>/...` paths.
3. **Viewer-safe formatting & inline audit tables**: Injects a `> [!NOTE]` metadata banner (status, cut-off date, publish date, originating skill) and `[[_TOC_]]`; converts inline LaTeX (`$\rho$`, `$\ge$`, `$R_t$`, `$p=0.05$`, etc.) outside code blocks/spans into clean Unicode (`ρ`, `≥`, `Rt`, `*p* = 0.05`) because the local wiki viewer has no MathJax/KaTeX; automatically renders inline **Probabilistic & Naive Baseline Benchmarks**, **Data Capabilities & Modeling Choices**, **Rt Method Cross-Check (`rt_comparison.csv`)**, **Modeling Assumptions Register (`modeling_assumptions.csv`)**, and **Modeling Integrity Audit (`modeling_audit_summary.csv`)** tables when present; appends an **Attached Data & Figures** index so zero attachments are orphaned.
4. **Navigation & hub sync**: Updates `<wiki-root>/.order`, `<wiki-root>/<Section>/.order`, `<wiki-root>/<Section>.md` (via `<!-- wiki-publisher:start -->` ... `<!-- wiki-publisher:end -->` markers), and non-destructively registers `<Section>` in `<wiki-root>/Home.md` if not yet linked.

---

## Phase 3: Formal Wiki Registration & Skills Sync (`--mode register` / `--mode sync-skills`)

Whenever skills or analysis pages are added or updated, formally register everything across the wiki:

```bash
node .agents/skills/wiki-publisher/scripts/publish_to_wiki.mjs \
  --mode register \
  --wiki-root Documentation \
  --skills-dir .agents/skills
```

This parses every `<skills-dir>/*/SKILL.md` frontmatter and file inventory, updates `<wiki-root>/Skill/Available-Skills.md`, `<wiki-root>/Skill/.order`, `<wiki-root>/Skill.md`, `<wiki-root>/.order`, `<wiki-root>/<Section>/.order`, and `<wiki-root>/Home.md`, and emits a deterministic machine-readable manifest at `<wiki-root>/_tools/wiki_registry.json` (automatically excluded as a page by `_viewer/server.mjs` and verified by `check_wiki.mjs` `W10`). Use `--mode sync-skills` if you only want to refresh `Skill/Available-Skills.md`.

---

## Phase 4: Objective Success Criteria (12 Pass/Fail Gates)

Wiki publication is **complete and accepted** ONLY when **all 12 criteria** pass via:

```bash
node .agents/skills/wiki-publisher/scripts/check_wiki.mjs \
  --wiki-root Documentation \
  --managed-sections Analyses \
  --skills-dir .agents/skills
```

Optional: pass `--pii-wordlist /tmp/pii_sample.txt` (newline-delimited names/IDs sampled from raw/processed data, deleted immediately after verification) to verify zero literal personal identifiers appear anywhere in the published pages or `.attachments/`.

| # | Criterion | Pass Condition |
|---|---|---|
| **W1** | **Structure & Hyphenated Naming** | `Home.md` and `.order` exist at wiki root; every page `.md` (excluding `README.md`) uses hyphenated naming; every subfolder with pages has a sibling `<Folder>.md` parent page. |
| **W2** | **`.order` Integrity** | Every folder with wiki pages has a `.order` file with zero duplicate entries and zero ghost/missing page references. |
| **W3** | **Zero Broken Internal Links** | Every relative `.md` link across all wiki pages resolves to an existing page (matching `_viewer/index.html` resolution; zero red dotted links). |
| **W4** | **Zero Broken Attachments & Valid Figures** | Every image and attachment link (`.png/.jpg/.svg/.pdf/.csv`) resolves inside the wiki root to an existing non-empty file (images `> 20 KB`, CSVs `> 20 bytes`). |
| **W5** | **Zero Orphaned Attachments** | Every file under `.attachments/` is referenced by at least one wiki page. |
| **W6** | **Zero Raw LaTeX Leaks** | Published pages in managed sections (`Analyses/`, `Analyses.md`, `Skill/Available-Skills.md`) contain zero unrendered `$...$` LaTeX math outside code blocks/spans. |
| **W7** | **Zero Personal Data (PII Guardrail)** | Zero forbidden PII columns (`case_name`, `contact_name`, `named_by`, `from`, `to`, `id`, `patient_name`) in any `.attachments/*.csv`, zero PII column leaks in managed `.md` pages, and zero hits against `--pii-wordlist` if supplied. |
| **W8** | **Metadata, TOC & Living-Wiki Hygiene** | Every published analysis sub-page has an H1 title, `[[_TOC_]]`, a metadata callout (`> [!NOTE]`/`> [!IMPORTANT]`), a date, and at least one `.attachments/` link. |
| **W9** | **Hub & Navigation Reachability** | Every managed section is linked from `Home.md`, and every published sub-page is linked from `<Section>.md` and listed in `<Section>/.order`. |
| **W10** | **Viewer Tree, Mermaid & Skill Sync** | Sidebar tree builds cleanly (identical logic to `_viewer/server.mjs`), every Mermaid block has balanced delimiters and a valid diagram header, and `Skill/Available-Skills.md` lists every skill folder in `--skills-dir`. |
| **W11** | **Zero Placeholders / NaN / Inf Leaks** | Managed wiki pages contain zero unresolved `{{...}}` placeholders, `TODO`/`TBD` markers, or `NaN`/`Inf` cells in markdown tables. |
| **W12** | **Benchmark Coverage & Idempotency** | Every published analysis page documents baseline/naive comparisons (auto-rendering `forecast_benchmarks.csv` / `severity_benchmarks.csv` if not already in the report) and has zero duplicate H2 headings. |

## Assumptions Checklist
Before finalizing any wiki sync or publication, verify:
- [ ] **PII pre-flight coverage (`origin: Operational`)**: Hard PII header scan covers all exported CSVs and markdown pages; pass `--pii-wordlist` for literal token verification on sensitive releases (`handling: Sensitivity`).
- [ ] **LaTeX-to-Unicode fidelity (`origin: Analyst choice`)**: Inline `$...$` expressions outside code blocks convert cleanly without altering numerical values or formulas (`handling: Sensitivity`).
- [ ] **Idempotent hub & `.order` sync (`origin: Operational`)**: `<!-- wiki-publisher:start/end -->` markers and `.order` files remain duplicate-free across repeated runs (`handling: Sensitivity`).
- [ ] **Live skills catalogue parity (`origin: Data-dictated`)**: `Skill/Available-Skills.md` and `_tools/wiki_registry.json` reflect every folder in `.agents/skills/` and pass `check_wiki.mjs` Gate `W10` (`handling: Sensitivity`).
