---
name: teamb4-sitrep
description: Write outbreak reports as one self-contained HTML page with tabs, bringing together line-list counts and the outputs of any other analyses already run (data quality, descriptive epidemiology, nowcast, reproduction number, forecast, severity, vaccine effectiveness, reviews). Situation report and area-switching dashboard by default, plus Disease Outbreak News, rapid risk assessment, external sitrep or EIS posting.
---

# Outbreak situation report (SitRep) and related products

Produces **one HTML file** for decision-makers that opens offline. The products are tabs across the top of that one page. Do not hand over a separate file for each product: the page is the only report.

This skill is the last step of an analysis. It **reports what the session found**: its own counts from the line list, and the figures, tables and estimates that other analyses produced. Where a specialised analysis exists, the report uses it. Where none exists, the report still stands on this skill's own counts.

## Choose the tabs

| The user asks for | Tabs in the page | Follow |
|---|---|---|
| A situation report, sitrep, outbreak update or epi bulletin (**default**) | Situation report, Dashboard | This file, steps 1–9 |
| A Disease Outbreak News (DON) or public outbreak notice | the default tabs, and Disease Outbreak News | also `references/workflows.md`, "Disease Outbreak News" |
| A rapid risk assessment | the default tabs, and Rapid risk assessment | also `references/workflows.md`, "Rapid risk assessment" |
| A sitrep in the fixed external format | the default tabs, and External situation report | also `references/workflows.md`, "External situation report" |
| An EIS posting or IHR event notice | the default tabs, and EIS posting | also `references/workflows.md`, "EIS event posting" |
| "All products", "the full pack" or similar | all of the above. Leave out the EIS posting unless the user gave its core details | all of the above |

If the request is ambiguous, make the default tabs. A tab appears when its product exists in the work folder, so you choose the tabs by what you prepare in step 5.

## How the work is split

- **You compose the Situation report tab.** You choose its sections, what goes in them and in what order, from what you know of this outbreak and of the analyses run in this session. Nothing fixes the layout. `references/composing.md` says how.
- **Scripts do what cannot be typed.** They count from the line list, draw this skill's own charts, take the files you point at into the page, build the Dashboard tab, and check the result.
- **The Dashboard tab is built by scripts, always.** Its reader can switch between areas, and every figure in it follows the selection. You add panels to it from other analyses; you do not rewrite it.

`scripts/` and `assets/` below are inside this skill's folder, the folder that holds this file. Put that folder's path in front of them in every command. Run the commands from the user's project folder.

## Inputs

- **Required:** the processed outbreak workbook (`.xlsx`) with the sheets `linelist`, `contacts`, `vaccinations`, `serosurvey`, `alerts`, `facilities` and `population`. If there is a raw and a processed workbook, use the processed one. The scripts do not clean raw data.
- **The outputs of other analyses, wherever this session wrote them.** Figures (PNG), tables (CSV), reports and logs (Markdown, text, JSON) from any skill: data management and quality, descriptive epidemiology, delays, nowcast, reproduction number, forecast, severity, vaccine effectiveness, uncertainty, audit, review. There is no required layout or file name. You ran them or were told where they are: use what you know. If you did not run them yourself, read each analysis's own report or summary file before using its figures.
- **Optional:** ward boundaries as GeoJSON, one feature per ward, each with a `ward` property (for the maps). If there are several GeoJSON files, use the ward one, not health zones or other areas; if there is a raw and a processed copy, use the processed one.
- **Optional, from the user's request:** title, place name, issuing organisation, report number, issue date, data extract date, length of the reporting period in days (default 7). Do not invent any of these. Leave out what was not given. "For the Ministry" names the reader, not the issuer.

If you cannot find the workbook, ask for it. Do not ask about anything else before starting.

## Tools and resources

- Python 3 with `pandas`, `openpyxl`, `matplotlib` and `Pillow` (listed in `requirements.txt`). Check first: `python3 -c "import pandas, openpyxl"`. If they are missing, install them, in a virtual environment at `.venv/` if the system Python refuses, and use that Python in every command below. If they cannot be installed, stop and tell the user. Without Pillow the page still builds, with larger figures. Nothing else needs the network.
- `scripts/compute_indicators.py`: removes duplicate records and computes this skill's own indicators.
- `scripts/data_brief.py`: lists every figure of this skill's own that you may cite, with its placeholder.
- `scripts/build_report.py`: puts your report into the page with every tab, and writes a text summary. `--list-parts` lists the charts and tables it can draw.
- `scripts/check_report.py`: checks the finished page.
- `assets/report-starter.html`: a starting point for the Situation report tab. `references/composing.md`: how to compose it and how to bring in the other analyses. **Read it before step 3.**
- `assets/report-template.html`, `assets/tabs.css`, `assets/tabs.js`: the page and its tabs. Do not edit them.
- For the Dashboard tab (step 4): `scripts/inspect_data.py`, `prepare_data.py`, `epi_indicators.py`, `build_actions.py`, `suggest_risks.py`, `render_risks.py`, `build_interactive.py`.
- For the other tabs (`references/workflows.md`): also `make_figures.py`, `fill_template.py`, `draft_don.py`, `check_numbers.py`; templates in `assets/`; schema, scales, pillars, disease library and style notes per product in `references/`.

Do not edit the scripts, and do not open the workbook yourself. The line list holds names; the scripts never output them.

## Instructions

Write everything to `outputs/sitrep/` in the project folder, unless the user names another place or the session already has a reporting folder. `W` below is the work folder `outputs/sitrep/work`.

1. **Compute this skill's own indicators.**

   ```
   python3 scripts/compute_indicators.py --workbook <workbook.xlsx> --out outputs/sitrep/indicators.json
   ```

   Add `--period-days N` only if the user asked for a different period. If the script stops with an error, stop too and tell the user what it said. Do not work around it.

2. **Write the data brief and read all of it.**

   ```
   python3 scripts/data_brief.py --indicators outputs/sitrep/indicators.json --out outputs/sitrep/data-brief.md
   ```

   The brief is the source of this skill's own figures. Do not calculate anything yourself.

3. **Compose the Situation report tab.** Read `references/composing.md`. Copy `assets/report-starter.html` to `outputs/sitrep/report.html` and make it the report for this outbreak: decide the sections, bring in the figures, tables and estimates of the other analyses, and write the text. Write the highlights last. The rules that matter most:
   - **Use what the session produced.** Where a specialised analysis answers a question, show its output in place of this skill's simpler view. Use each analysis's main result, not its sensitivity runs, reference copies or logs.
   - **A reproduction number, a projection, an adjusted severity figure or a vaccine effect appears only when an analysis estimated it,** with its interval, what it refers to, its stated limits, and what any review of it concluded. If no analysis supplied one, say so and give none.
   - **Every figure can be traced.** Use the brief's placeholders for this skill's own counts. Type a figure from another analysis exactly as its file gives it, and cite the file with `data-source`. Never give a figure that no file holds.
   - **Never call the most recent counts a fall, a slowdown or a peak.** Recent onset-date and reporting-date counts are incomplete and will rise.
   - **Never give a fatality figure without the reason it is uncertain** in the same paragraph.
   - **Aggregates only. Never name or describe an individual.** Never point the page at a file with one row per person or record.
   - Keep what the data shows apart from what it may mean. Word actions as suggestions for the incident team.

4. **Prepare the work folder and the Dashboard tab.** Scripts build it.

   ```
   python3 scripts/inspect_data.py <workbook.xlsx> <areas.geojson> --out W/mapping.json
   ```

   The script prints a profile of every column (names and record ids are hidden) and writes a suggested mapping. Open `W/mapping.json` and set `place` and `disease`, in the user's own words. Set `issuer` and `country` only if the user named them; they may stay empty. Check each column in the mapping against the profile. Then:

   ```
   python3 scripts/prepare_data.py --mapping W/mapping.json --out W
   python3 scripts/epi_indicators.py --workdir W --align-with outputs/sitrep/indicators.json
   python3 scripts/build_actions.py --workdir W
   python3 scripts/suggest_risks.py --workdir W
   ```

   Copy `W/risk/risks.draft.json` to `W/risk/risks.json` without changing it, unless the user has given their own scores. Then:

   ```
   python3 scripts/render_risks.py --workdir W
   python3 scripts/build_interactive.py --workdir W --out W/report/dashboard.html --title "<disease>, <place>" \
     [--extras outputs/sitrep/dashboard-extras.html] [--extract-date YYYY-MM-DD] [--issued YYYY-MM-DD]
   ```

   Give this title without "Situation Report": the dashboard adds those words itself.

   **Add panels from other analyses with `--extras`.** When another analysis produced a table with one row per area (a forecast, rates or estimates by ward, zone or district), write `outputs/sitrep/dashboard-extras.html` as described in `references/composing.md`, "Extra panels for the Dashboard tab", and pass it. Mark each such table with `data-area`, so that it follows the area the reader selects. When a real forecast was made, let it replace the dashboard's illustrative scenarios (`data-replaces="sScen"`). Read what the build prints: it says how many rows of each panel matched the dashboard's areas. With no other analyses, leave `--extras` out.

   Always pass `--align-with`: it makes the work folder use the same windows as step 1, so that every tab gives the same figures. If you used `--period-days` in step 1, pass it to `epi_indicators.py` too. Pass `--extract-date` and `--issued` only if the user gave those dates. If `prepare_data.py` or `epi_indicators.py` prints a `FLAG`, read it; `references/workflows.md` section 1 says when to stop.

5. **Prepare any other tab the user asked for,** following `references/workflows.md`. Skip this step for the default tabs.

6. **Build the page.** Name the file after the cut-off date printed in step 1, written as `YYYY-MM-DD`. It is the last day of data, not the date in the workbook's file name.

   ```
   python3 scripts/build_report.py --indicators outputs/sitrep/indicators.json \
     --body outputs/sitrep/report.html --geo <areas.geojson> --workdir W \
     --out outputs/sitrep/sitrep_<cut-off>.html --summary-out outputs/sitrep/sitrep_<cut-off>_summary.md \
     --title "<disease>, <place>: Situation Report" --place "<place>"
   ```

   Paths in your report may start from the folder of `report.html` or from the project folder; add `--root <folder>` if the other analyses' outputs sit under another folder. Every file in `W/report/` becomes a tab, so that folder must hold only what the user asked for this time. Add `--issuer`, `--report-number` and `--issue-date YYYY-MM-DD` only if the user gave them. Leave `--status` alone: the report is a draft until a person has checked it. If the build stops, read what it says and correct your report: it names the placeholder, file or column it could not use. If it stops because two tabs give different values for a figure, rerun step 4 with `--align-with`; never edit a figure by hand.

7. **Check the page.**

   ```
   python3 scripts/check_report.py --html outputs/sitrep/sitrep_<cut-off>.html \
     --indicators outputs/sitrep/indicators.json --workbook <workbook.xlsx>
   ```

   No line may say FAIL. If a typed figure cannot be traced, correct it from its file, cite the file that holds it, or remove it; then rebuild and check again. Read every NOTE line and pass it on in your reply. If you cannot clear a FAIL, tell the user which check failed.

8. **Read your report once more against its sources.** The check cannot tell whether a sentence is true. For each sentence about a trend, a comparison or an estimate, find the figures that support it, in the brief or in the analysis's file. Check that each estimate carries its interval and its limits. Correct or remove what is not supported, then rebuild and check. One careful pass is enough; do not keep polishing.

9. **Reply to the user** with:
   - where the page and the other files are, and which tabs it has;
   - the highlights, copied from the summary file, not from memory;
   - which other analyses the report draws on, and any it left out and why;
   - how many duplicate rows were removed, and the cut-off date;
   - any tab the build marked as incomplete, and what is still needed for it;
   - that the report is a draft, and the list under "A person must check" below.

## Outputs

In `outputs/sitrep/`:

| File | What it is |
|---|---|
| `sitrep_<cut-off>.html` | **The report: one file with every product as a tab.** Opens offline. Each tab prints to paper or PDF |
| `sitrep_<cut-off>_summary.md` | Highlights and headline figures as text, for an email or a chat message |
| `sitrep_<cut-off>_sources.json` | The files the page shows or cites. Used by the check |
| `indicators.json` | Every figure this skill counted, with definitions and caveats. Aggregates only |
| `data-brief.md` | Those figures as you read them |
| `report.html` | The Situation report tab as you composed it |
| `dashboard-extras.html` | The panels you added to the Dashboard tab, if any |
| `work/` | Working files for the other tabs. Not a deliverable. It holds record-level rows without names, so do not share or commit it |

## Success criteria

- `check_report.py` prints no FAIL.
- There is one HTML file, and every product the user asked for is a tab in it.
- The first screen gives the cut-off date, the trend and the headline figures, and can be read in a minute.
- The report uses the main results of the analyses run in this session, each with its source, its interval and its limits. Nothing is shown twice.
- The Dashboard tab switches between areas, and the panels added to it follow the selection or say that they do not.
- No sentence describes incomplete recent counts as a fall.
- Every figure is filled from the indicators file or can be found in a file the page cites. Figures shared by two tabs agree.
- No name or record identifier appears in the page.

## Limitations and human review

This skill's own counts need the processed workbook: it does not clean raw data, expects that workbook's sheet and column names, reports on the whole extract and cannot rebuild an earlier date. It makes no estimates of its own: a reproduction number, a projection, an adjusted severity figure or a vaccine effect in the report comes from another analysis and is only as sound as that analysis. The skill does not re-run or validate other analyses; it carries their stated limits and any review verdict. It does not check figures against sources outside the session. Without a forecast from another analysis, the Dashboard tab shows illustrative scenarios, which are not forecasts; say so if the user asks about them.

**A person must check before the report is used:**

- the headline figures, against the indicators file and any totals already published;
- the trend statement in the highlights;
- every estimate taken from another analysis, against its source, and that its limits are stated;
- the hospital capacity estimate, against bed returns;
- every suggested action;
- that nothing identifies an individual, especially in small wards;
- in the Dashboard and the other tabs: every risk score and level (they are suggestions made by rules, not an agreed assessment), the scenario wording, each link to an outside page, actions taken from a log, every `<!-- REVIEW: -->` note, and disease-library text (background, advice, travel position). A DON, RRA or EIS posting needs clearance by the responsible WHO team before release.


## Assumptions Checklist
Record and verify all reporting assumptions alongside `check_report.py` / `check_numbers.py` before releasing the HTML SitRep:
- [ ] **Processed input & cut-off hygiene (`origin: Data-dictated`)**: Processed workbook is verified and the data cut-off date is stated prominently on every tab (`handling: Sensitivity`).
- [ ] **Reporting-delay decline fallacy guard (`origin: Data-dictated`)**: Incomplete recent onset days are flagged visually and textually so reporting delays are never described as an epidemic decline (`handling: Bias-Analysis`).
- [ ] **Dual CFR & pending-outcome caveats (`origin: Analyst choice`)**: Naive CFRs among all confirmed and resolved cases are clearly qualified as bounded descriptive ratios; delegate delay-adjusted CFR/IFR to `severity-estimation` (`handling: Limitation`).
- [ ] **No unverified modelling claims (`origin: Operational`)**: This skill computes no $R_t$, forecast, adjusted severity or vaccine-effectiveness figure itself. Such a figure appears only when taken from the outputs of the skills that estimate it (`rt-estimation`, `forecasting`, `severity-estimation`, `intervention-effectiveness`), cited with `data-source`, with its interval, its stated limits and any review verdict (`handling: Limitation`).
- [ ] **Bed proxy & privacy (`origin: Operational`)**: Clinical outcome-based bed proxies are qualified against live facility returns; zero PII or unsafe small-cell disclosures appear in any tab (`handling: Sensitivity`).
