# Guardrails

What an agent running the pipeline may and may not do, and which protection actually holds against what. Status: **Proposed** (P26 in the [Decision Log](../Project/Decision-Log.md)), 11 December 2026. Full policy: `pipeline-harness/references/TOOL_POLICY.md`. Adapted from AJ's tool policy.

[[_TOC_]]

## Who decides what

| Decision | Agent | Person |
|---|---|---|
| Read the input data | yes | yes |
| Start a run, change a setting | after the person confirmed the settings | confirms |
| Run a stage and gate it | yes | yes |
| Fix a stage after a failed gate (its inputs, plan, rules, script) | yes | |
| **Approve a checkpoint** | **never** | in their own terminal |
| Skip an optional stage | with the person's reason | decides |
| Change the layout, the contracts, the validators, the ontology or the shapes | **never** | team decision, by pull request |
| Licence, creators, whether row-level data go in the package | | only a person |
| Publish or deposit the package | **never** | only a person |

## Layers of protection

Every layer is described by what it really does, so nobody relies on a guarantee it does not give.

| Layer | Prevents or detects | Holds against |
|---|---|---|
| 1. Deny rules of the agent's harness | prevents the listed tool calls | ordinary mistakes; depends on the harness |
| 2. Hook `protect_paths.py` | prevents calls that *look* like writes to protected paths, and `approve.py` | mistakes; **bypassable**: it reads the text of a command, it cannot know what the command touches |
| 3. Gate integrity checks | **detects** any change to an input, a passed stage's outputs, or a write in the wrong place | anything that leaves a trace by the next gate; cannot undo it |
| 4. Approval binding | an approval holds only for the outputs it was given for | outputs changed after review |
| 5. Terminal confirmation in `approve.py` | needs an interactive console | casual misuse; **not authentication** |
| 6. Operating-system read-only permissions | **prevents** writes | everything, if the agent runs as a user without write access |

For real surveillance data, use layer 6: run the agent as a separate user (or in a container) with read-only access to the input data and the harness, and write access to `outputs/` only; approvals from another account.

## Installing the hook (Claude Code)

Merge `pipeline-harness/assets/guardrails/claude-settings.example.json` into `.claude/settings.json` of the project (git-ignored here). It allows the harness and lint commands, denies `approve.py`, `chmod` and edits to `data-scenario-B/`, `outputs/00_pipeline/` and the gate's own files, and runs the hook on every tool call. The hook also writes `outputs/00_pipeline/agent_activity.jsonl`: time, tool, target, allowed or blocked, never file contents. It shows what happened; it prevents nothing on its own.

Other assistants (Cursor, Antigravity) should implement the same allow and deny lists in their own settings.
