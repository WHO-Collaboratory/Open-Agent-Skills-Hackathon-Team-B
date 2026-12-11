#!/usr/bin/env python3
"""PreToolUse hook for Claude Code (wiring: claude-settings.example.json). Same policy for any
other agent harness: references/TOOL_POLICY.md.

A SPEED BUMP, not a lock. It reads the text of a tool call; it cannot know what a shell command
will touch, so a determined process can get past it. What holds: the gate's integrity checks
(any change to inputs, earlier stages' outputs or approvals is detected) and, for real data,
OS-level read-only permissions. Exit code 2 blocks the call; stderr is shown to the agent.
Every call is appended to outputs/00_pipeline/agent_activity.jsonl (time, tool, target,
decision; never file contents). Logging never blocks a call.
"""
import datetime
import json
import os
import re
import sys

ROOT = os.getcwd()
ACTIVITY = os.path.join(ROOT, "outputs", "00_pipeline", "agent_activity.jsonl")

# paths an agent never writes to (relative to the project root)
PROTECTED = [
    r"data-scenario-B/",                                    # raw and processed inputs: read-only
    r"outputs/00_pipeline/",                                # harness records, approvals, log
    r"pipeline-harness/references/", r"pipeline-harness/scripts/", r"pipeline-harness/tests/",
    r"semantic-check/(ontology|shapes|scripts)/",
    r"fair-package/scripts/",
]
HUMAN_ONLY = [r"\bapprove\.py\b"]
WRITE_SIGNS = re.compile(
    r"(\brm\b|\bdel\b|\bmv\b|\bmove\b|\bcp\b|\bcopy\b|\bln\b|>|\btee\b|\btruncate\b|\bsed\b[^|;&]*\s-i|"
    r"\bchmod\b|\bchown\b|\battrib\b|Set-Content|Out-File|Remove-Item|\bpython[0-9.]*\s+-c\b|"
    r"\bgit\s+(checkout|restore|reset|clean|rm|mv)\b|\bunzip\b|\btar\b|open\()")

call = json.load(sys.stdin)
tool, args = call.get("tool_name", ""), call.get("tool_input", {}) or {}


def target_of(a):
    for k in ("command", "file_path", "notebook_path", "path", "pattern"):
        v = a.get(k)
        if isinstance(v, str) and v:
            return v if len(v) <= 240 else v[:240] + "..."
    return ""


def record(decision, reason=""):
    try:
        if os.path.isdir(os.path.dirname(ACTIVITY)):
            with open(ACTIVITY, "a", encoding="utf-8") as f:
                f.write(json.dumps({"time": datetime.datetime.now().isoformat(timespec="seconds"), "tool": tool,
                                    "target": target_of(args), "decision": decision, "reason": reason}) + "\n")
    except Exception:
        pass


def block(msg):
    record("blocked", msg)
    sys.stderr.write("Blocked by the Team B pipeline tool policy: " + msg + "\n")
    sys.exit(2)


def protected(text):
    t = text.replace("\\", "/")
    return any(re.search(p, t) for p in PROTECTED)


if tool not in ("Bash", "PowerShell", "Read", "Grep", "Glob", "LS"):
    for key, val in args.items():
        if isinstance(val, str) and ("path" in key or key in ("file", "target")) and protected(val):
            block(f"{val} is protected (input data, harness records, the gate's rules and validators). "
                  "Write a stage's outputs only to the folder `harness.py paths <stage>` gives.")
if tool in ("Bash", "PowerShell"):
    cmd = args.get("command", "")
    if any(re.search(p, cmd) for p in HUMAN_ONLY):
        block("approving a checkpoint is for a person, in their own terminal.")
    if protected(cmd) and WRITE_SIGNS.search(cmd):
        block("this command may change protected files (input data, harness records or the gate itself).")
record("allowed")
sys.exit(0)
