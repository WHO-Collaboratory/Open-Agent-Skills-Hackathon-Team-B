# Open Questions

Things we do not know yet. When one is answered, record the answer in the [Decision Log](Decision-Log.md) and delete it here.

## For the team

| # | Question | Why it matters | Suggested default |
|---|---|---|---|
| T2 | What is the reporting period: the last 7 days to the cut-off (22 to 28 April), or the last complete ISO week (20 to 26 April)? | Every "this period versus last period" figure depends on it. | Last 7 days to the cut-off, with cumulative totals alongside. |
| T4 | Should the skill work without the MCP server? | Test runs and review start from a clean checkout with only the skill folder. | Yes, see proposal P8 in the [Decision Log](Decision-Log.md). |
| T5 | Where does the MCP server code live, and is it part of what we submit? | The pull request may contain only skill folders. | A separate folder or repository, outside `.agents/skills/`; referenced from the skill by URL. |
| T6 | Who is the main reader: the national incident manager, or zone leads? | Sets the level of geographic detail and the length. | National incident manager, with a ward table as an annex. |
| T7 | One skill or several (for example `teamb4-sitrep`, plus a chart skill, plus a checker)? | Smaller skills are easier to test and reuse; one skill is easier to explain. | Start with one. Split only if testing shows a part is reusable on its own. |
| T9 | Skill tests (`v01` onwards): the harness builds them from the last commit, which holds the wiki and the prototype. How do we base them on the original commit instead? | The baseline was built from `75ddb5c` by hand (D10). A skill test run the normal way would see the wiki, so it would not be comparable. | Create each test worktree from `75ddb5c` by hand, as for the baseline, or test from a clone at that commit. `v01` was created by hand this way on 10 December 2026 and it worked; still open is whether to make this the standing method. See [Testing and Evaluation](../Skill/Testing-and-Evaluation.md#the-wiki-is-visible-to-test-runs). |
| T12 | Seven design decisions for the HTML report: how charts are drawn, placeholders for numbers, narrative format, small-number rule, whether the baseline prompt names the format, language, display mode. | They shape the first skill version. | Each has a default in the [Specification](../SitRep/Specification.md#open-decisions) (S1 to S7). |
| T8 | Who on the team owns what? | Nothing on the roadmap has an owner yet. | Assign at the next team check-in. |
| T10 | Will Domains 2 to 4 read Domain 1's output files (`aims.json`, `dq_findings.csv`), and should they adopt the same formal check? | Decides which file formats and paths must stay stable. | Read the files where useful; adopting the check is optional. See [Formal Checks](../Data-Management/Formal-Checks.md#using-the-pattern-in-other-domains). |
| T11 | Should the Domain 1 cleaning skill use the staged de-duplication rule on [Data Quality](../Data/Data-Quality.md#proposed-rule)? | One rule across domains gives the same record counts everywhere. | Yes, unless testing on the raw file shows it needs changing. |
| T12 | Who holds the PII vault key, and where is its backup? | Without the key the vault cannot be opened. With it, every pseudonym can be linked back to a person. | One named person keeps it, with one backup outside the repository. Nobody sends it with the data. |
| T13 | Should record identifiers (`linelist.id`, `serosurvey.participant_id`) stay pseudonymised? | They are not names, but they link a row to the source system. The redaction pseudonymised them by default. | Keep them pseudonymised. Duplicates still show, because equal identifiers get equal pseudonyms. |
| T14 | The extracted CSVs were committed with names (pull request #8) before redaction. Do we remove them from git history, or git-ignore `extracted_files/`? | Committing the redacted files does not remove the names from history. | Ask the organisers (the names are fictional), and git-ignore `extracted_files/` from now on. |
| T15 | Who approves each checkpoint (`aims`, `mapping`, `clean_data`, `pii`, `validation`, `reports`)? | `approve.py` records a name; the team should agree whose. | The Domain 1 lead for the first five, the Domain 4 lead for `reports`. |
| T16 | `dq-data-clean` already merges duplicates in stages, and `deduplicate-records` runs after it. Which one owns de-duplication? | Two skills deciding the same thing can disagree; the gate checks each, not which is right. | `dq-data-clean` merges only exact and blank-filled copies; `deduplicate-records` owns fuzzy matches. Decide with T11. |
| T17 | Domain 2 to 4 skills still default to flat files in `outputs/` or folders at the project root (their own defaults lie outside the layout). Will their owners switch the defaults to the layout? | `full-pipeline` passes each skill its folder, but a skill run on its own still collides. `lint_skills.py` lists every place. | Yes: each skill takes an output folder argument, defaulting to its folder in `layout.yaml`. |
| T18 | ~~Should `data-scenario-B/raw/extracted_files/` be removed from the repository?~~ **Done in PR #26** (history: T14). | No stage reads it any more; it sits inside the read-only input folder. | Remove it with T14's decision about history. |
| T19 | Licence and creators of the RO-Crate, and whether a crate may hold the pseudonymised export. | The package skill refuses to guess them. | CC BY 4.0 for documentation and code; row-level data withheld. Ask the organisers. |
| T21 | Who maintains `roles.yaml`, and when may a role be added? | Every mapping and every adapter depends on it. | A team decision by pull request; add a role only when `other` would hide a meaning an analysis needs. |
| T22 | Where does the publisher get `pii-redaction`'s key when it must tokenise? | Without the key it stops; with it, it can link tokens back to people. | The key holder (T12) runs step 12, or the publisher reads only from `09_pii`, where tokens already exist. |
| T23 | Will the Domain 2 to 4 skills switch to reading the published dataset by role? | Until they do, `full-pipeline` points them at the published files and checks the count; their own column guesses remain. | Yes, starting with the shared loader of `nowcasting`, `forecasting` and `severity-estimation`, which already guesses roles from names. |
| T20 | Should Domains 2 to 4 keep a data dictionary of their output tables? | Without one, the crate cannot describe their columns, and the semantic check of published columns covers Domain 1 only. | Yes: one `outputs_dictionary.csv` per skill (file, column, description, unit). |

## For the organisers or the CSO

| # | Question | What we observed |
|---|---|---|
| O1 | Is it acceptable for a skill to call a remote MCP server that we host? | The submission rule says the pull request contains only skill folders. It does not say whether external services are allowed. |
| O2 | Is it acceptable to load the scenario data, or aggregates of it, onto a third-party cloud service? | Names are fictional but are to be treated as real personal data. We propose aggregates only (P7). |
| O3 | Why does the alerts sheet show 64,182 validated alerts when the line list has about 51,673 records? | The gap of about 12,500 is almost entirely in alerts dated 15 April or later. It looks like validated alerts not yet entered in the line list. See [Alerts](../Data/Alerts.md). |
| O4 | How will Domain 4 skills be judged, and against which prompt? | We have drafted our own success criteria in [Goals and Scope](Goals-and-Scope.md) and need to check they match. |
| O5 | Are outputs from Domains 1 to 3 available to us as inputs, and in what form? | Affects T3. |
| O6 | Is it acceptable to keep team documentation in `Documentation/` on `main` of the hackathon repository? | The brief says pull requests against `main` include only skill folders. The wiki was pushed to `main` on 10 December 2026. It contains no names or record identifiers. Work now continues on branch `TeamB4` (D6), so wiki changes will be part of any pull request from that branch unless they are separated out. |

## About the data

| # | Question | What we observed |
|---|---|---|
| Q1 | Is there a defined follow-up period for contacts? | 841 contacts are still "under follow-up" more than 14 days after their last contact, 254 of them more than 21 days. See [Contacts](../Data/Contacts.md). |
| Q2 | Does `date_outcome` for "recovered" mean discharge, or clinical recovery? | It decides whether bed occupancy can be estimated from the line list. See [Reference Sheets](../Data/Reference-Sheets.md). |
| Q3 | Can the antibody test tell infection from vaccination? | 108 serosurvey participants were vaccinated. See [Serosurvey](../Data/Serosurvey.md). |
| Q4 | Why are there 46 deaths among records classified "Not a case"? | Possibly deaths from other illnesses, possibly false-negative tests. A SitRep needs a line on how these are counted. See [Line List](../Data/Line-List.md). |
| Q5 | Is the 4,290 doses per day a fixed supply for the coming weeks too? | Every day from 24 March to 28 April has exactly 4,290 doses. See [Vaccinations](../Data/Vaccinations.md). |
