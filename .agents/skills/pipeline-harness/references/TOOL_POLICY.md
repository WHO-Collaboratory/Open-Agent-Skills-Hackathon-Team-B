# Tool-use policy for agents running the Team B pipeline

Applies to any agent harness (Claude Code, Cursor, Antigravity, Codex). For Claude Code,
`assets/guardrails/claude-settings.example.json` and `assets/guardrails/protect_paths.py`
implement it; other harnesses should implement the same allow and deny lists.
Adapted from AJ's `epi-pipeline` (`framework/TOOL_POLICY.md`).

## Roles

| Decision | Agent | Person |
|---|---|---|
| Read input data (read only) | yes | yes |
| Start a run (`harness.py init`), change a setting (`harness.py set`) | yes, after the person confirmed the settings | confirms |
| Run a stage's skill, gate it (`harness.py gate`) | yes | yes |
| Explain a checkpoint and say what to review | yes | |
| **Approve a checkpoint** (`approve.py`, in a terminal) | **never** | only a person |
| Diagnose a failed gate and fix the stage (its inputs, plan, rules, script) | yes | |
| Skip an optional stage | only with the person's reason | decides |
| Change `layout.yaml`, `contracts.yaml`, the validators, the ontology or the shapes | **never** | team decision, by pull request |
| Decide licence, creators, and whether row-level data go into a FAIR package | | only a person |
| Publish or deposit the RO-Crate | **never** | only a person |
| Quote results | from the stage outputs and gate records | yes |

## Never, for agents

- write anything under `data-scenario-B/` (raw or processed);
- write outside the folder `harness.py paths <stage>` gives for the stage being run;
- change an earlier stage's folder, or anything in `outputs/00_pipeline/` by hand;
- run `approve.py`, or type its confirmation for a person;
- edit `pipeline-harness/references/`, `pipeline-harness/scripts/` (including the validators),
  `semantic-check/` ontology, shapes or scripts, to make a gate pass;
- `--disable` a gate component outside an evaluation run (the harness refuses it anyway);
- print names or identifiers in the chat, a log or a report.

## Layers of protection, and what each actually guarantees

| Layer | Prevents or detects | Holds against |
|---|---|---|
| 1. Deny rules of the agent harness | prevents the listed tool calls | ordinary mistakes; depends on the harness |
| 2. Hook `protect_paths.py` | prevents calls that *look* like writes to protected paths | mistakes; **bypassable**: it reads text, it cannot resolve what a command touches |
| 3. Gate integrity checks | **detects** any change to an input file, an earlier stage's outputs, or a write under a read-only root or outside `outputs/` | everything that leaves a trace by the next gate; it cannot undo a change |
| 4. Approval binding | an approval holds only for the exact outputs (digest) the gate passed; any later change voids it | changed outputs after review |
| 5. Terminal confirmation in `approve.py` | needs an interactive console; agent shells run with redirected input and are refused | casual misuse; **not authentication**: the name is not verified |
| 6. OS-level read-only permissions | **prevents** writes | everything, if the agent runs as a user without write access |

For real surveillance data use layer 6: run the agent as a separate OS user (or in a container)
with read-only access to the input data and the harness, and write access only to `outputs/`
(not `outputs/00_pipeline/approvals/`). The person approving should use a different account.

The hook also records every tool call it sees in `outputs/00_pipeline/agent_activity.jsonl`
(time, tool, target, allowed or blocked; never file contents). It shows what happened; it
prevents nothing, and an agent that bypasses the hook also bypasses the record.
