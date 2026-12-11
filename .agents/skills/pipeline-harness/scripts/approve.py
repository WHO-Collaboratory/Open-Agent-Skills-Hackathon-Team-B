#!/usr/bin/env python3
"""Approve a checkpoint stage. For a PERSON, in their own terminal; agents never run this.

  python approve.py <stage> --by "Name" [--note "..."] [--project .]

The approval is bound to the digest of the stage's outputs as its gate passed them, and to the
digests of everything upstream. If any of those files changes afterwards, the approval no longer
counts: downstream gates fail (upstream_checkpoints_approved) until the stage is gated and
approved again. This is a practical barrier, not authentication: the name is not verified.
"""
import argparse
import json
import os
import sys
for _s in (sys.stdout, sys.stderr):  # Windows consoles and pipes may not be UTF-8: never crash on a symbol
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

sys.dont_write_bytecode = True  # keep skill folders free of caches (their digests are recorded)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline_lib as L  # noqa: E402


def human_terminal():
    """A console a person is typing at. Agent shells run with redirected input and are refused."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return None
    if os.name == "nt":
        return sys.stdin
    try:
        return open("/dev/tty", "r+")
    except OSError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage")
    ap.add_argument("--by", required=True)
    ap.add_argument("--note", default="")
    ap.add_argument("--project", default=".")
    a = ap.parse_args()
    P = L.Project(a.project)
    st = P.stage(a.stage)
    if not st.get("checkpoint"):
        sys.exit(f"'{a.stage}' is not a checkpoint stage.")
    rec = P.record(a.stage)
    if not rec or rec.get("status") not in ("awaiting_approval", "approved"):
        sys.exit(f"'{a.stage}' has not passed its gate (status: {(rec or {}).get('status')}). Gate it first.")
    cur = L.digest_folder(P.stage_dir(a.stage), P.root)[1]
    if cur != rec["outputs_digest"]:
        sys.exit("The outputs changed after the gate. Gate the stage again, then approve.")
    tty = human_terminal()
    if tty is None:
        sys.exit("Approval needs a person at an interactive terminal. Refused.")
    print(f"Stage: {a.stage}  ({rec['folder']})")
    print(f"Outputs digest: {rec['outputs_digest'][:16]}…  gated {rec['time']}")
    print("Have you reviewed these outputs? Type the stage name to approve, anything else to cancel.")
    tty.write("> ") if tty is not sys.stdin else print("> ", end="", flush=True)
    if hasattr(tty, "flush"):
        tty.flush()
    answer = tty.readline().strip()
    if answer != a.stage:
        sys.exit("Not approved.")
    appr = {"stage": a.stage, "by": a.by, "note": a.note, "time": L.now(),
            "outputs_digest": rec["outputs_digest"], "gate_nonce": rec.get("nonce"),
            "upstream": rec.get("upstream", {})}
    os.makedirs(os.path.join(P.pipe, "approvals"), exist_ok=True)
    json.dump(appr, open(os.path.join(P.pipe, "approvals", f"{a.stage}.json"), "w", encoding="utf-8"), indent=2)
    rec["status"] = "approved"
    json.dump(rec, open(P.record_path(a.stage), "w", encoding="utf-8"), indent=2)
    L.log_event(P, "approve", a.stage, by=a.by, outputs_digest=rec["outputs_digest"])
    print(f"Approved: {a.stage} by {a.by}.")


if __name__ == "__main__":
    main()
