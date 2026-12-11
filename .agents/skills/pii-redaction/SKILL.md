---
name: pii-redaction
description: Pipeline Step 5 (and cross-file link token generation for Step 6). Scans a folder of CSV datasets (in pipeline mode, deduplicated tables staged in outputs/09_pii/; standalone, extracted CSVs copied from outputs/02_extract/<dataset>/ to outputs/09_pii/<dataset>/; never redacted in place) for columns that hold personally identifiable information, replaces them with deterministic keyed pseudonyms (PER-, REC-, etc.) or blanks, adds a unique row key, and stores the original values in an encrypted vault, with a report, a run log and a wiki entry listing the redacted fields. Identical names receive the same token across all files so cross-table links survive pseudonymisation. Geography, facility names, and pipeline provenance keys are kept. Language-agnostic: the agent writes the script in R, Python or the user's preferred language from a bundled specification. Use when asked to find, flag, redact, mask, de-identify, pseudonymise or anonymise personal data, PII, names, phone numbers, addresses or IDs in data files, or to verify or decrypt a PII vault.
---

# PII redaction

Find the columns that hold personal data, replace their values so the files can be shared inside the team, and keep the originals in an encrypted vault that only the key holder can open. Names become tokens such as `PER-` plus 12 hex characters. The same name gets the same token in every file, so links between files (contacts named by cases, for example) still work.

The skill ships no code. [references/pii-spec.md](references/pii-spec.md) is the contract. You write the script from it in the language chosen in step 2, so that any language gives the same redacted files and tokens.

## Inputs
- Required: a folder of CSV dataset files.
  - **In `data-management-pipeline` (Step 5, after Step 3 cleaning & Step 4 deduplication):** copy the complete set of deduplicated and reference CSVs (from `outputs/08_dedup/` plus `data_dictionary.csv`) into a new staging folder `outputs/09_pii/` and run redaction on `outputs/09_pii/` so upstream folders are never mutated in place. Running after deduplication ensures Tier 3 fuzzy name matching has already resolved spelling variants before tokenisation.
  - **Standalone (immediately after extraction):** copy each dataset folder of `outputs/02_extract/` to `outputs/09_pii/<dataset>/` and redact the copy. Run `data-extraction-skill` first if missing. Never redact `outputs/02_extract/` or `data-scenario-B/` in place: the extraction stage's gate has recorded those files' checksums, and the harness reports any change to them as an integrity failure.
- Optional: confirmed mapping configs in `outputs/03_mapping/*.json` (from `data-mapping-configs`, seeding confirmed `contains_pii` flags); `outputs/00_pipeline/settings.json` (`language`); the language for the script; a key file path (default `~/.pii-vault/<project folder name>.key`); a person's decisions in `_pii_columns.csv`.

## Tools and resources
- [references/pii-spec.md](references/pii-spec.md): classes, detection rules, tokens, row key, vault format, outputs and conformance. **Read all of it before writing or changing a script.**
- [references/language-notes.md](references/language-notes.md): libraries and traps, including cryptography traps. Read the part for the chosen language.
- [references/wiki-rules.md](references/wiki-rules.md): how to write to the project wiki.
- A language runtime with HMAC-SHA256, AES-256-CBC, zlib, base64, JSON and a secure random generator. Install nothing without the user's agreement.

## Instructions
1. **Locate the project root and target folder.** Work from the project root.
   - In pipeline mode, copy the Step 4 deduplicated CSVs (normalising filenames to `<sheet>.csv` if needed) plus any unchanged reference sheets and `data_dictionary.csv` into `outputs/09_pii/` so upstream outputs are never overwritten in place.
   - In standalone mode, check that `outputs/02_extract/` exists (otherwise tell the user to run `data-extraction-skill` first), and copy each dataset folder to `outputs/09_pii/<dataset>/`.
2. **Choose the language.** First match wins:
   1. the language the user named;
   2. `outputs/00_pipeline/settings.json` (key `language`), if it exists;
   3. the language of an existing `scripts/redact_pii.*`;
   4. the language of an existing `scripts/extract_workbook.*`, so the pipeline stays in one language;
   5. a language whose libraries are installed (see the language notes);
   6. otherwise ask the user, saying what is installed.
3. **Check the runtime and libraries.** If something is missing, stop and tell the user what to install.
4. **Create or reuse the script** at `scripts/redact_pii.<ext>`. Reuse it unchanged if its header names spec version 1.0. Otherwise write it from the specification, with the header of spec section 15.
5. **Scan first:** run the `scan` mode. Read `_pii_columns.csv` and the report yourself. If `outputs/03_mapping/*.json` exists from Step 2 (`data-mapping-configs`), cross-check its user-confirmed `contains_pii` flags against `_pii_columns.csv` and surface any discrepancy to the user. You may look at values to judge a column, but never quote them to the user. Show the user the columns to redact and anything of low confidence, as names and counts.
   - Geography and facility (country, province, district, health zone, ward, hospital, facility coordinates) are kept.
   - Pipeline provenance columns added by earlier steps (`row_id`, `record_uid`, `source_excel_rows`, `n_source_rows`) are non-PII technical keys: keep them (`class: other`, `action: keep`) in `_pii_columns.csv` so they are not pseudonymised as `record_identifier`.
   - Personal addresses, phone numbers, e-mails, names and ID numbers are redacted. Identical names across every file in the dataset folder receive the exact same deterministic `PER-` token, preserving cross-table links (Step 6: Linked data).
   - If the user changes a decision, write it into `_pii_columns.csv` (class, action, and their name in `decided_by`), then scan again. If `outputs/00_pipeline/settings.json` sets `decision_mode: "batch_in_handover"`, proceed using conservative default redaction (redacting all detected PII + `contains_pii` columns while keeping geography, facilities, and pipeline provenance keys) and record all low-confidence/open items in `pipeline_summary.md` as *Pending human sign-off*.
6. **Redact:** run the `redact` mode. On the first run it creates the key outside the project. Tell the user where it is, its key id, and that **without the key the vault cannot be opened**, so it must be backed up and never committed or shared with the data.
7. **Verify:** run the `verify` mode. It must pass. If you wrote or changed the script in this run, also run the conformance checks of spec section 16. Fix the script, not the outputs, and rerun.
8. **Update the handover document and the wiki (decisions and caveats).**
   - Append a concise, PII-free entry to `outputs/00_pipeline/transformation_log.md` (and carry forward into the handover report `outputs/00_pipeline/pipeline_summary.md`) recording redaction **decisions** (confirmed `_pii_columns.csv` classifications, columns pseudonymised vs removed vs kept as geography/facility/provenance keys, vault key id and backup location outside the repo) and **caveats** (pseudonymisation vs anonymisation re-identification risk on kept quasi-identifiers, low-confidence classifications or "Needs attention" items, and exact-match-only cross-file token limits for misspelt names). Never paste raw values, tokens, or key contents.
   - If `Documentation/Wiki-Guide.md` exists, follow [references/wiki-rules.md](references/wiki-rules.md): paste each new `_pii_wiki_entry.md` as the first subsection of the "PII redaction log" section, listing the redacted fields along with explicit **Decisions** and **Caveats** bullets. If absent, skip and say so.
9. **Report to the user**, briefly:
   - one line per dataset: status, files and columns redacted, cells, vault entries;
   - the redacted fields, and the fields kept as geography, facility or quasi-identifiers;
   - everything under "Needs attention" in the report, in plain words;
   - where the redacted files, vault, report, key and script are, and the commands to verify and decrypt.

   Counts and names of files and columns only. Never quote a cell value or a token.

## Outputs
In `outputs/09_pii/` (pipeline mode) or `outputs/09_pii/<dataset>/` (standalone), never in the source folder:
- the redacted copies of the data files, each with a `pii_key` first column if it had a redacted column;
- `_pii_vault.enc.json`: the encrypted originals, with the row key of each value;
- `_pii_columns.csv`: one row per column with its class, action and evidence (no values);
- `_pii_report.md`: what was found, what was redacted, and what needs a person;
- `_pii_wiki_entry.md`: the entry pasted into the wiki.

Also `_pii_redaction_log.csv` in `outputs/09_pii/`, the script in `scripts/`, the key in `~/.pii-vault/`, and the wiki entry in `Documentation/Wiki-Guide.md`.

## Success criteria
- `verify` passes, and `decrypt` restores files byte-identical to the extracted CSVs.
- No original value of a redacted column remains in the dataset folder outside the vault. In a pipeline run, `harness.py gate pii` checks this independently: it scans every output for fingerprints of the identifying values in the raw workbook, and fails if a vault or `pii_key` column turns up anywhere outside `outputs/09_pii/`.
- The same name gets the same token in every file, so name links between files still join.
- Running `redact` again on a redacted folder reports `unchanged` and rewrites nothing.
- No cell value or token appears in the report, columns file, run log, wiki entry or summary.

## Limitations and human review
- **This is pseudonymisation, not anonymisation.** Anyone with the key can reverse it, and the kept quasi-identifiers (age, sex, ward, dates) can still single out a person. Do not share row-level redacted files outside the team without a person checking the risk.
- Detection works on column headers, the data dictionary and value patterns. A name typed into an unexpected column is caught only when it matches a value from a redacted column (leak check). Free text inside kept columns is not scrubbed: hits are reported, not removed.
- Tokens match only exact values after normalisation (spacing and case). Misspelt names get different tokens, so fuzzy matching between files must be done before redaction or by the key holder.
- Re-extracting with `--force` rewrites the CSVs with personal data. Run `redact` again straight after.
- The raw workbook in `data-scenario-B/raw/` is not changed and still holds the personal data.
- **Before the redacted files are used or shared, a person must review** the report's "Needs attention" list, every low-confidence classification and the decision on record identifiers, and must decide who holds the key.


## Assumptions Checklist
Record all redaction assumptions (with `origin`, `handling`, `impact_if_violated`, `reviewer_check`, and `status`) in `_pii_report.md` / `_pii_columns.csv` and verify:
- [ ] **Pseudonymisation vs anonymisation (`origin: Operational`)**: Keyed HMAC tokens are *reversible* with the encrypted vault key — not irreversible anonymisation (`handling: Limitation`).
- [ ] **Quasi-identifier re-identification risk (`origin: Data-dictated`)**: Retained fields (age, sex, ward, exact dates) carry residual re-identification risk in small strata (`handling: Bias-Analysis`).
- [ ] **Pre-redaction harmonisation (`origin: Data-dictated`)**: Spelling harmonisation and deduplication occurred *before* deterministic HMAC tokenisation so misspellings do not break cross-table links (`handling: Sensitivity`).
- [ ] **Key custody & free-text fields (`origin: Operational`)**: Vault key is stored outside the repository and any free-text notes columns are audited or excluded (`handling: Limitation`).
