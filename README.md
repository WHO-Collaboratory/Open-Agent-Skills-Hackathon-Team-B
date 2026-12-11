# Team B: Open Agent Skills Hackathon

This is the repository where you and your Team B colleagues build, test and
evaluate agent skills as part of the *Reusable AI for Pandemic and Epidemic
Intelligence: An Open Agent Skills Hackathon*.

## Setup

1. Clone

Open a terminal in the folder where you want the project saved:

- Windows: in File Explorer, click the address bar, type `powershell`, and press Enter.
- Mac: in Finder, right-click the folder, then choose Services > New Terminal at Folder.

Then run:

```bash
git clone https://github.com/WHO-Collaboratory/Open-Agent-Skills-Hackathon-Team-B.git
```

2. Link the skills folder

You will write your skills in `.agents/skills/`, the folder that AI coding
assistants like Antigravity and Cursor read skills from. Claude Code looks in
`.claude/skills/` instead, so a link makes both point to the same folder and
every assistant sees the same skills.

| System | Command | What it does |
|---|---|---|
| Windows | double-click `setup.cmd` | Creates a directory junction `.claude\skills` → `.agents\skills`. |
| Mac / Linux | `sh setup.sh` | Creates a symbolic link `.claude/skills` → `../.agents/skills`. |


3. Open in an AI coding assistant

In Cursor, Antigravity or another AI coding assistant, open this repository
folder as the workspace. The assistant loads skills from `.agents/skills/` at
the workspace root.

## Folder structure

```text
.agents/skills/            Your skills
.claude/skills/            Link to .agents/skills
data-scenario-A/
  raw/                     Raw datasets and areas.geojson
  processed/               Cleaned datasets and areas.geojson
  ground_truth/            Ground truth for Scenario A (see "Ground truth")
data-scenario-B/
  ground_truth/            Ground truth for Scenario B
runs/                      Test runs of your skills
```

## Scenario briefing

### Kentrovirus disease in Ante District

#### Situation

The Ministry of Health of Kirriia is responding to an outbreak of kentrovirus
disease in Ante District (population 350,000, 5 sub-counties). Cases present
with high fever, severe headache and muscle pain, progressing in many cases
to breathing difficulty and organ failure. The earliest known case had
symptom onset on July 6 2026 in Tesasa.

The earliest cases were attributed to diseases already known in the area, and
the outbreak was recognised as the work of a new virus only shortly before
the response began. Contact tracing began on December 2 2026: notified cases are
isolated, and their contacts are traced and asked to quarantine. Not every
contact is reached. How much this has reduced transmission is not yet known.

Not every infection is identified as an alert by the surveillance system and
other diseases with similar symptoms can also raise alerts. Not every alert is investigated, and how many are differs
between sub-counties. Investigated alerts are validated, which most other
illnesses do not pass, and validated alerts are tested as far as each area's
laboratory capacity allows. Tested and
positive is a Confirmed case, tested and negative is Not a case, and
until a test is done the record is a Suspected case.

The data extract was taken on the morning of January 9 2027 and contains every
investigated and validated alert up to the end of January 8 2027: 1,717
records, of which 674 confirmed, 918 ruled out and 125 still
suspected. There have been 418 deaths among alerts not ruled out.

#### Data provided

The scenario folder holds two Excel workbooks with the same sheets and the
same number of rows:

- `raw/outbreak_data_2027-01-09.xlsx`: the raw data export, with the errors
  and inconsistencies teams must clean. Only Domain 1 (Data Management)
  should use this file.
- `processed/outbreak_data_processed_2027-01-09.xlsx`: the processed version,
  with standard column names and correct values, with blanks in the same
  cells as the raw file. Domains 2–4 should use this file.

Each workbook includes a data dictionary. Names are fictional, but treat them
as you would real personal data. Expect every file to need checking before
analysis.

- `raw/areas.geojson` and `processed/areas.geojson`: the boundary of each
  sub-county, with its population and area in km². Coordinates are fictional
  and do not correspond to any real place.

#### Prior information

No parameter estimates are provided for this scenario. Estimate the delays
the analysis needs from the data, and state the source of any value taken
from the literature.

#### Tasks

As a team you are supporting this outbreak response with analytical work. The
overall aim is to help decision-makers act on evidence as the situation
evolves. Each domain carries a distinct part of that work:

| Domain | Responsibility |
|---|---|
| **1. Data management** | Process and store the data so that downstream analyses can depend on it, and maintain a clear record of what was changed and what could not be resolved. |
| **2. Descriptive epidemiology** | Describe the outbreak by time, place and person, and evaluate how well the surveillance system is performing, including the timeliness and completeness of case detection and reporting. |
| **3. Infectious disease modelling** | Estimate the level of transmission and severity of the disease, project the expected trajectory over the coming weeks, and assess whether the intervention is working. |
| **4. Reporting and visualisation** | Communicate the findings in one or more formats that support decision-makers. |

## Ground truth

This branch adds the ground truth of both scenarios, to compare your results
with once your pipeline has run. Scenario A is kentrovirus disease in Ante
District (extract of 2027-01-09) and Scenario B is pandemic influenza
A(H5N12) in Kirmi City (extract of 2026-04-29). Each
`data-scenario-<X>/ground_truth/` folder holds:

- `outbreak_data_ground_truth_<date>.xlsx`: the data in the same sheets and
  columns as the processed workbook, so the same code reads it. The line list
  has one row per record, with no duplicates and no blanks, and further
  columns with the truth about each record: `true_case`, `final_case_type`,
  `final_outcome`, `final_date_outcome` and `infector_name` (and
  `quarantined_at_onset` in Scenario A). The serosurvey sheet adds each
  participant's true status (`infected`, `notified`). The added columns are
  described at the end of the data dictionary sheet.
- `answers_and_truth_tables_<date>.xlsx`: the `answers` sheet lists each
  output a complete analysis would produce, with the true value where the
  output is a number. `all_truth_values` holds every value in the ground
  truth, including the parameters the simulation was run with. The other
  sheets are the daily truth series and the truth by area, age and week;
  the `about` sheet lists them.
- `areas.geojson` (and `health_zones.geojson` in Scenario B): the same
  boundaries as in `raw/` and `processed/`.

The line list is as it stood at the extract date; the `final_` columns show
what each record became afterwards. The data are synthetic: the pathogens,
places and people are fictional.

## Develop and test your skill

Developing a skill is an iterative loop: write the skill, run an agent with it
on a realistic task, inspect what it produced, then refine the skill and run
again. To make this easy, we have written an agent skill,
`ai-hackathon-testing`, that handles the test runs for you. Each time you ask
for a run, it starts the agent in a fresh, isolated copy of this repository,
saves everything the agent produces on its own git branch, and puts the
outputs in a `runs/` folder for you to inspect. First you run a no-skill
baseline to see what the agent does without your skill, then you run your
skill and compare its outputs against the baseline and against earlier
versions. Start each run in a new chat.

| # | Instruction | Example |
|---|---|---|
| 1 | Pick a name for your skill | Name: `epi-curve` |
| 2 | Run a no-skill baseline using a basic prompt for your task | Prompt: `Generate an epidemic curve from onset dates. Use this as a no-skill baseline for the skill "epi-curve".` |
| 3 | Inspect baseline outputs | Folder: `/runs/epi-curve/baseline` |
| 4 | Write a first version of your skill | File: `/.agents/skills/epi-curve/SKILL.md` |
| 5 | Run agent in new chat using skill | Prompt: `Generate an epidemic curve from onset dates. Use /ai-hackathon-testing.` |
| 6 | Evaluate outputs against success criteria | Folder: `/runs/epi-curve/v01` |
| 7 | Implement fixes and refinements to skill | File: `/.agents/skills/epi-curve/SKILL.md` |
| 8 | Run agent again in new chat using skill | Prompt: `Generate an epidemic curve from onset dates. Use /ai-hackathon-testing.` |
| 9 | Evaluate outputs against success criteria | Folder: `/runs/epi-curve/v02` |

### How the git setup works

The `ai-hackathon-testing` skill keeps every test run separate, so runs never
overwrite each other or your skill.

- A worktree is a full copy of this repository in its own folder, on its
  own branch. Each agent run gets one, under `runs/{skill-name}/`.
- `runs/{skill-name}/baseline/` is the agent doing the task without your
  skill. It is your reference point.
- `runs/{skill-name}/v01/`, `v02/`, ... are the agent doing the task with
  your skill. The skill file is copied (snapshotted) into the run, so each
  version records exactly the skill that produced its outputs, even after you
  edit it.
- Each run's outputs (scripts, figures, tables) are committed on its own
  branch, named like the folder (for example `epi-curve/v01`). Compare runs
  by opening their folders side by side.
- Your skill itself is always edited in `.agents/skills/{skill-name}/` in the
  main repository folder, never inside `runs/`.
- Your main branch is not changed by test runs, and runs are never deleted.
  Run folders and branches stay on your computer only.

When your skill is ready, open a pull request against `main` that includes
only your skill folders under `.agents/skills/` (not `runs/` or other local
test artefacts). Your CSO will review it and merge after inspection.

### Slide Set 

2 slides per domain group;
2 slides for CSO 

```bash
https://docs.google.com/presentation/d/1gYbJ7nLF8MNFbTOJx0LiD5mbfu_DMnvMaM3RtMmezqQ/edit?usp=sharing
```
