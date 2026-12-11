# Architecture

How the skill, the MCP server and the data fit together. Status: **Proposed.** The decision to host an MCP server on a Cloudflare Worker is the team's; the rest is a first design for review. Nothing is built yet.

| Page | Use it for |
|---|---|
| [MCP Server](Architecture/MCP-Server.md) | Proposed tools, data preparation, Cloudflare specifics, privacy |
| [Pipeline](Pipeline.md) | How the skills of all four domains run as one gated pipeline in one folder layout (11 Dec 2026) |

## Components

| Component | What it is | Where it lives | Submitted? |
|---|---|---|---|
| `teamb4-sitrep` skill | Instructions, scripts, references and template that an assistant follows to produce the report | `Open-Agent-Skills-Hackathon-Team-B/.agents/skills/teamb4-sitrep/` | Yes, by pull request |
| Data preparation | Script that de-duplicates the line list and computes aggregates | Inside the skill (`scripts/`); reused to build the server's data | Yes, as part of the skill |
| MCP server | A Cloudflare Worker exposing the aggregates as MCP tools | Separate folder, location to be decided | No (the pull request takes skill folders only) |
| Aggregates | Small JSON tables with no personal data | Bundled with the Worker | No |
| Wiki | This | `Open-Agent-Skills-Hackathon-Team-B/Documentation/` | Not as part of the skill. It is committed to `main` of the hackathon repository (D4). |

## How they connect

::: mermaid
graph TD
  U[User: write a situation report]
  A[AI assistant]
  S[sitrep skill<br/>SKILL.md, scripts, references, template]
  X[Processed workbook<br/>and boundary files]
  P[Data preparation<br/>de-duplicate and aggregate]
  J[Aggregates<br/>JSON, no personal data]
  M[MCP server<br/>Cloudflare Worker, /mcp]
  R[SitRep<br/>report, figures, indicators, run note]

  U --> A
  A -->|loads| S
  S -->|local path: run scripts| P
  X --> P
  P --> J
  J -->|deployed with| M
  A -.->|remote path: call tools| M
  P -->|indicators| A
  M -.->|indicators| A
  A -->|writes| R
:::

Solid lines are the local path, which always works. Dotted lines are the remote path, used when the MCP server is configured.

## Two ways to get the numbers

| | Local path | Remote path |
|---|---|---|
| How | The assistant runs the skill's scripts on the workbook in the checkout | The assistant calls MCP tools on the Worker |
| Needs | Python and two packages on the machine; the data files | Network access; the server URL configured in the assistant |
| Works in a clean test run | Yes | Only if the run has network access and the server is configured |
| Works for a reviewer | Yes | Uncertain |
| Speed | Tens of seconds to prepare the data | Immediate |
| Data it can see | Whatever workbook is in the checkout | Whatever was last deployed |
| Personal data exposure | Stays on the machine | None: aggregates only |

**Proposed rule (P8 in the [Decision Log](Project/Decision-Log.md)): the local path is required and the remote path is optional.** The skill must produce the same report either way, because both paths use the same preparation code and the same indicator definitions.

## Why have the MCP server at all

Fair question, given the skill must work without it. What the server adds:

- **A demonstration of the pattern that would be used for real.** In a real response the line list sits in a ministry system, not in a file in a repository. A SitRep skill would query a service. The server shows the skill working that way.
- **No local Python.** Assistants and users without a working Python environment can still produce a report.
- **One source of figures for several skills.** Other domains' skills, a dashboard or a chat assistant could use the same tools and get the same numbers.
- **Privacy by design.** The service holds aggregates only, so no client can leak names.
- **Definitions travel with the data.** Each tool response can carry the indicator's definition and caveats.

What it costs: a second thing to build and keep in step with the scripts, and a dependency reviewers may not be able to reach.

## Constraints that shaped this

| Constraint | Source | Effect |
|---|---|---|
| The pull request contains only skill folders | Hackathon README | The server cannot be submitted; the skill must stand alone |
| Test runs start from the last commit in a clean worktree | Testing harness | The skill cannot rely on local setup outside its folder |
| Relative paths only, nothing outside the run folder | Testing harness | Scripts take paths as arguments; outputs go inside the project |
| Names are to be treated as personal data | Hackathon README | Aggregates only leave the machine |
| A Worker is not a full Node.js server | Cloudflare | No heavy workbook parsing at request time; prepare data beforehand |

## Keeping the two paths in step

The risk in having two paths is that they drift apart. Proposed safeguards:

- **One preparation script.** The Worker's JSON is produced by running the skill's own `prepare_data.py` and `compute_indicators.py`. There is no second implementation of any indicator.
- **A version stamp.** The aggregates carry the source file name, extract date, record count after de-duplication and the script version. The skill prints this in the run note for either path.
- **A comparison test.** One command that fetches every indicator from the server and compares it with a fresh local run.

## Open architecture questions

Tracked on [Open Questions](Project/Open-Questions.md): whether an external MCP server is acceptable to the organisers (O1), whether aggregates may be hosted on a cloud service (O2), where the server code lives (T5), and whether the skill must work without it (T4).
