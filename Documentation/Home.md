# Team B Wiki

This is the living wiki for Team B's entry in the *Open Agent Skills Hackathon* (Reusable AI for Pandemic and Epidemic Intelligence). We are building a **reporting skill that produces a Situation Report (SitRep)** for the Scenario B outbreak, supported by an **MCP server on a Cloudflare Worker**.

The wiki holds what the team knows and has decided. Update it as soon as something changes; the [Wiki Guide](Wiki-Guide.md) explains how.

## Status

| Area | State | Where |
|---|---|---|
| Sample data understood and profiled | Done (first pass, 10 Dec 2026) | [Data](Data.md) |
| Data management skills (Domain 1) | Proposed: eleven step skills and the pipeline skill drafted; paths moved to the shared layout (11 Dec 2026) | [Data Management](Data-Management.md) |
| Pipeline assurance: one folder layout, a gate after every stage, approvals, OWL/SHACL, FAIR package | Proposed (11 Dec 2026): four skills built (`pipeline-harness`, `semantic-check`, `fair-package`, `full-pipeline`); 36 of 36 fault probes behave as expected; published dataset with `schema.json` and column roles, scenario-agnostic inputs (after the integration graph); not yet run end to end on every stage | [Pipeline](Pipeline.md) |
| SitRep structure and indicators | Proposed, needs team review | [SitRep](SitRep.md) |
| SitRep output specification (interactive HTML file) | Draft 0.2 (10 Dec 2026), needs team review. A working prototype is in `_prototype/sitrep/` | [Specification](SitRep/Specification.md) |
| Skill `teamb4-sitrep` | Built and tested five times by an agent (10 Dec 2026), all checks passing. Since D13 it hands over one HTML page with the products as tabs. How to use it: [Running the Skill](Skill/Running-the-Skill.md) | [Skill](Skill.md) |
| MCP server on Cloudflare | Proposed, nothing built yet | [Architecture](Architecture.md) |
| Test runs | No-skill baseline and `v01` to `v05` done (10 Dec 2026) | [Testing and Evaluation](Skill/Testing-and-Evaluation.md) |
| Analyses (published skill outputs) | Done — 5 pages (`Outbreak-Nowcast`, `Outbreak-Forecast`, `Clinical-Severity`, `Modeling-Assumptions-Register`, `Modeling-Integrity-Audit`), 5 skills registered (`_tools/wiki_registry.json`), 12/12 audit & wiki checks PASS | [Analyses](Analyses.md) |

Next actions are in the [Roadmap](Project/Roadmap.md). Things we have not settled are in [Open Questions](Project/Open-Questions.md).

## The scenario in one paragraph

The Ministry of Health of Ostloora is responding to pandemic influenza A(H5N12) in Kirmi City (about 858,000 people, 30 wards in 5 health zones). The first known case had symptom onset on 6 March 2026 in Dabel ward. A reactive vaccination campaign started on 24 March. Our data extract was taken on the morning of 29 April 2026 and covers alerts up to the end of 28 April. Full text: [Hackathon Brief](Project/Hackathon-Brief.md).

## The data in one table

All figures are from the processed workbook after removing duplicate records. Details and caveats: [Epi Snapshot](Data/Epi-Snapshot.md).

| Measure | Value (to 28 April 2026) |
|---|---|
| Line list records (validated alerts) | 51,672 |
| Confirmed cases | 8,640 |
| Suspected cases (awaiting test) | 1,928 |
| Ruled out ("Not a case") | 41,104 |
| Deaths among confirmed and suspected | 120 (116 confirmed, 4 suspected) |
| Confirmed cases admitted to hospital | 1,314 (15%) |
| Confirmed cases reported in the last 7 days | 4,376, up 87% on the previous 7 days |
| Test positivity, week of 20 April | 44% (was 4% in the week of 30 March) |
| Vaccine doses given since 24 March | 154,440 (18% of the population), fixed at 4,290 per day |
| Contacts listed | 6,354, of which 582 became cases |

## Five things everyone on the team should know

1. **The line list contains duplicate records that exact matching does not find.** There are 52,957 rows for about 51,673 records. See [Data Quality](Data/Data-Quality.md).
2. **The outbreak is still growing fast.** Counting by onset date makes the last week look like a decline, but that is reporting delay. See [Analytical Pitfalls](Data/Analytical-Pitfalls.md).
3. **Most alerts are not cases.** About 5,300 alerts a week are other illnesses, in every week. Newly reported confirmed cases only overtook that background in the last days of April.
4. **Vaccine effectiveness cannot be read off the line list.** A crude comparison gives a nonsensical negative result because vaccination was targeted at wards and times with more cases.
5. **Names must be treated as personal data.** They are fictional, but the brief asks us to handle them as real. Nothing with names goes into the SitRep or the MCP server.

## Map of the wiki

| Section | What is in it |
|---|---|
| [Project](Project.md) | The brief, our goals, roadmap, decisions, open questions, glossary |
| [Data](Data.md) | Every sheet and file explained, data quality, findings, pitfalls |
| [Data Management](Data-Management.md) | Domain 1 skills, their output files, and how those files are checked |
| [Pipeline](Pipeline.md) | How all four domains run as one pipeline: the folder layout, the gate after every stage, approvals, semantic checks, the FAIR package, guardrails, and every approach we use, in one place |
| [SitRep](SitRep.md) | The specification for the HTML report, what it contains and how each indicator is defined |
| [Skill](Skill.md) | How to run the agent skill, and how it is structured, tested and evaluated |
| [Architecture](Architecture.md) | How the skill, the MCP server and the data fit together |
| [Wiki Guide](Wiki-Guide.md) | How to view, edit and extend this wiki |
| [Analyses](Analyses.md) | Published outputs from analytical skills (forecasts, clinical severity, figures, and aggregate CSVs) |
