# Writing mapping runs to the project wiki

The project keeps a living wiki in `Documentation/`. Its rules are in `Documentation/Wiki-Guide.md`. These rules apply to the `data-mapping-configs` step.

## Where the entry goes

- File: `Documentation/Wiki-Guide.md`, section `## Data mapping log`.
- Each run is a `###` subsection titled with the run timestamp and source folder (or action), for example:
  `### 2026-12-10 15:40 UTC: outbreak_data_2026-04-29`
- Insert the new subsection as the **first** subsection under `## Data mapping log`, so the newest run is at the top. Do not edit or delete earlier entries.
- Include concise bullet points only:
  - **Source:** relative path to the extracted CSV folder (or config edited).
  - **Configs written/updated:** count and list of files in `outputs/03_mapping/`.
  - **Decisions:** count and summary of ambiguities resolved with the user (by dataset/column/topic, without any cell values).
  - **Caveats:** any open `needs_review` columns (marked **Open**), missing recommended reference tables/code lists, and fragile join warnings (e.g., person-name links), or `none`.
  - **Reference datasets:** count present in workspace vs count recommended to create/source, linking to `outputs/03_mapping/_reference_datasets.json` if written.
- Do not change the "Creating and maintaining column mapping configs" how-to section unless the procedure itself has changed.
- If `## Data mapping log` is missing from `Documentation/Wiki-Guide.md`, add it at the end of the page with a one-line introduction, then the entry.

## Rules from the Wiki Guide

- **No personal data.** Never paste rows, cell values, names, or record identifiers. Counts, dataset names, column names, and schema decisions only.
- **Date everything.** Carry the UTC timestamp of the run and the date of the source extract.
- **Mark status.** Unresolved ambiguities or missing reference datasets that need a person are **Open**.
- **Decisions belong in the Decision Log too.** When the user resolves an important cross-dataset naming or reference-data decision, ask whether to also add a row to `Documentation/Project/Decision-Log.md`.
- **Links** are relative and include `.md` for wiki pages.

## What not to do

- Do not commit the wiki automatically unless the user asks.
- Do not create new wiki pages or edit `.order` for routine mapping runs; log entries live in `Documentation/Wiki-Guide.md`.
