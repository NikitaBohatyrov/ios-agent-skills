#!/usr/bin/env python3
"""Findings ledger across review loops: ingest reviewer JSON, track fixes, decide whether to loop again.

  findings.py init  --dir D [--max-loops N]                 create a review folder
  findings.py ingest --dir D --loop N file.json [...]       merge reviewer output for loop N
  findings.py resolve --dir D ID [ID...] --status fixed|wontfix|invalid [--note "..."]
  findings.py status --dir D [--all]                        open findings by severity
  findings.py next  --dir D                                 DECISION: continue | stop-clean | stop-cap | stop-diverging
  findings.py summary --dir D                               markdown for the PR description / report

Reviewer JSON (one file per reviewer per loop):
  {"area": "Features/Orders",
   "findings": [{"severity": "blocker|major|minor|nit", "category": "correctness", "file": "A.swift",
                 "line": 42, "title": "...", "why": "failure scenario", "fix": "...", "confidence": "high|medium"}],
   "verified": [{"id": "f-1a2b3c", "status": "fixed|still-open"}]}

A finding's id is stable across loops (file + category + normalised title), so the same issue
reported again is recognised, and a fixed one that comes back is marked "reopened".
Standard library only, Python 3.9+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

SEVERITIES = ["blocker", "major", "minor", "nit"]
BLOCKING = {"blocker", "major"}


def ledger_path(folder: Path) -> Path:
    return folder / "ledger.json"


def load(folder: Path) -> dict:
    path = ledger_path(folder)
    if not path.exists():
        sys.exit(f"No ledger in {folder}. Run: findings.py init --dir {folder}")
    return json.loads(path.read_text())


def save(folder: Path, ledger: dict) -> None:
    ledger_path(folder).write_text(json.dumps(ledger, indent=1, sort_keys=True))


def finding_id(item: dict) -> str:
    title = re.sub(r"[^a-z0-9]+", " ", str(item.get("title", "")).lower()).strip()
    title = " ".join(title.split()[:8])
    key = f"{item.get('file', '')}|{item.get('category', '')}|{title}"
    return "f-" + hashlib.sha1(key.encode()).hexdigest()[:6]


def cmd_init(args: argparse.Namespace) -> int:
    folder = Path(args.dir)
    folder.mkdir(parents=True, exist_ok=True)
    if ledger_path(folder).exists():
        print(f"Ledger exists: {ledger_path(folder)}")
        return 0
    save(folder, {"created": time.time(), "max_loops": args.max_loops, "loops": [], "findings": {}})
    print(f"Review ledger: {ledger_path(folder)} (max {args.max_loops} loops)")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    folder = Path(args.dir)
    ledger = load(folder)
    counts = {s: 0 for s in SEVERITIES}
    new, repeated, reopened, verified = 0, 0, 0, 0
    for file in args.files:
        try:
            data = json.loads(Path(file).read_text())
        except (OSError, ValueError) as error:
            print(f"Skipping {file}: {error}", file=sys.stderr)
            continue
        area = data.get("area", "")
        for check in data.get("verified", []):
            entry = ledger["findings"].get(check.get("id", ""))
            if entry:
                verified += 1
                if check.get("status") == "still-open" and entry["status"] in ("fixed", "open"):
                    entry["status"] = "open"
                    entry["history"].append({"loop": args.loop, "event": "fix-rejected"})
                elif check.get("status") == "fixed" and entry["status"] == "fixed":
                    entry["status"] = "verified"
                    entry["history"].append({"loop": args.loop, "event": "fix-verified"})
        for item in data.get("findings", []):
            severity = item.get("severity", "minor").lower()
            if severity not in SEVERITIES:
                severity = "minor"
            item["severity"] = severity
            fid = finding_id(item)
            entry = ledger["findings"].get(fid)
            if entry is None:
                ledger["findings"][fid] = {**item, "id": fid, "area": area, "status": "open", "first_loop": args.loop,
                                           "history": [{"loop": args.loop, "event": "reported"}]}
                new += 1
                counts[severity] += 1
            elif entry["status"] in ("wontfix", "invalid"):
                continue
            elif entry["status"] in ("fixed", "verified"):
                entry["status"] = "open"
                entry["history"].append({"loop": args.loop, "event": "reopened"})
                reopened += 1
                counts[severity] += 1
            else:
                entry["history"].append({"loop": args.loop, "event": "still-reported"})
                repeated += 1
                counts[severity] += 1
    ledger["loops"] = [l for l in ledger["loops"] if l["loop"] != args.loop] + [{
        "loop": args.loop, "t": time.time(), "new": new, "repeated": repeated, "reopened": reopened,
        "verified": verified, "counts": counts,
        "blocking": counts["blocker"] + counts["major"],
    }]
    save(folder, ledger)
    write_loop_markdown(folder, ledger, args.loop)
    print(f"Loop {args.loop}: {new} new, {repeated} still reported, {reopened} reopened, {verified} fix checks · "
          + ", ".join(f"{s} {counts[s]}" for s in SEVERITIES))
    print(f"Details: {folder / f'loop-{args.loop}.md'}")
    return 0


def open_findings(ledger: dict) -> list[dict]:
    items = [f for f in ledger["findings"].values() if f["status"] == "open"]
    return sorted(items, key=lambda f: (SEVERITIES.index(f["severity"]), f.get("file", ""), f.get("line") or 0))


def write_loop_markdown(folder: Path, ledger: dict, loop: int) -> None:
    lines = [f"# Review loop {loop}", "", "Fix blockers and majors. Fix minors when cheap. Mark each finding:",
             f"`findings.py resolve --dir {folder} <id> --status fixed|wontfix|invalid --note \"...\"`", ""]
    for finding in open_findings(ledger):
        location = f"{finding.get('file', '?')}:{finding.get('line') or '?'}"
        lines += [
            f"## [{finding['severity']}] {finding.get('title', '')} `{finding['id']}`",
            f"- Where: `{location}` ({finding.get('area') or '-'}, {finding.get('category', '-')}, "
            f"confidence {finding.get('confidence', '-')})",
            f"- Why: {finding.get('why', '')}",
            f"- Fix: {finding.get('fix', '')}",
            "",
        ]
    (folder / f"loop-{loop}.md").write_text("\n".join(lines))


def cmd_resolve(args: argparse.Namespace) -> int:
    folder = Path(args.dir)
    ledger = load(folder)
    loop = ledger["loops"][-1]["loop"] if ledger["loops"] else 0
    for fid in args.ids:
        entry = ledger["findings"].get(fid)
        if not entry:
            print(f"Unknown id {fid}", file=sys.stderr)
            continue
        if args.status in ("wontfix", "invalid") and not args.note:
            print(f"{fid}: --note is required for {args.status} (say why)", file=sys.stderr)
            return 2
        entry["status"] = args.status
        entry["history"].append({"loop": loop, "event": args.status, "note": args.note or ""})
        print(f"{fid} -> {args.status}")
    save(folder, ledger)
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    ledger = load(Path(args.dir))
    items = sorted(ledger["findings"].values(), key=lambda f: (SEVERITIES.index(f["severity"]), f["status"])) \
        if args.all else open_findings(ledger)
    if not items:
        print("No open findings.")
    for finding in items:
        print(f"{finding['id']} [{finding['severity']}] {finding['status']:8} "
              f"{finding.get('file', '?')}:{finding.get('line') or '?'} {finding.get('title', '')}")
    return 0


def decide(ledger: dict) -> tuple[str, str]:
    loops = ledger["loops"]
    if not loops:
        return "continue", "no loop ingested yet"
    blocking_open = [f for f in open_findings(ledger) if f["severity"] in BLOCKING]
    done = len(loops)
    if not blocking_open:
        return "stop-clean", f"no open blocker/major after {done} loop(s)"
    if done >= 2 and loops[-1]["blocking"] >= loops[-2]["blocking"] and loops[-1]["new"] + loops[-1]["reopened"] > 0:
        return "stop-diverging", (f"loop {loops[-1]['loop']} found {loops[-1]['blocking']} blocking vs "
                                  f"{loops[-2]['blocking']} before; fixes are creating new issues - escalate")
    cap = ledger.get("max_loops", 2)
    blocker_open = any(f["severity"] == "blocker" for f in blocking_open)
    # At the cap, one extra loop is allowed only while a blocker is still open.
    if done < cap or (done == cap and blocker_open):
        extra = " (extra loop: a blocker is open)" if done == cap else ""
        return "continue", (f"{len(blocking_open)} blocker/major open; fix them, re-run the gate, "
                            f"then review loop {done + 1}{extra}")
    return "stop-cap", f"loop cap {cap} reached with {len(blocking_open)} blocker/major open - list them in the report"


def cmd_next(args: argparse.Namespace) -> int:
    ledger = load(Path(args.dir))
    decision, reason = decide(ledger)
    print(f"DECISION: {decision} - {reason}")
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    ledger = load(Path(args.dir))
    findings = list(ledger["findings"].values())
    by_status: dict[str, int] = {}
    for finding in findings:
        by_status[finding["status"]] = by_status.get(finding["status"], 0) + 1
    decision, reason = decide(ledger)
    lines = [f"### Review: {len(ledger['loops'])} loop(s), {decision} ({reason})", ""]
    lines.append("| Loop | New | Reopened | Blocking found |")
    lines.append("|---|---|---|---|")
    for loop in ledger["loops"]:
        lines.append(f"| {loop['loop']} | {loop['new']} | {loop['reopened']} | {loop['blocking']} |")
    lines += ["", "Findings: " + ", ".join(f"{k} {v}" for k, v in sorted(by_status.items())), ""]
    remaining = open_findings(ledger)
    if remaining:
        lines.append("Open (accepted for follow-up):")
        lines += [f"- [{f['severity']}] {f.get('file')}:{f.get('line') or '?'} {f.get('title')}" for f in remaining]
    waived = [f for f in findings if f["status"] in ("wontfix", "invalid")]
    if waived:
        lines.append("Not fixed, with reasons:")
        lines += [f"- [{f['severity']}] {f.get('title')}: {f['history'][-1].get('note', '')}" for f in waived]
    print("\n".join(lines))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    p.add_argument("--dir", required=True)
    p.add_argument("--max-loops", type=int, default=2)
    p.set_defaults(func=cmd_init)
    p = sub.add_parser("ingest")
    p.add_argument("--dir", required=True)
    p.add_argument("--loop", type=int, required=True)
    p.add_argument("files", nargs="+")
    p.set_defaults(func=cmd_ingest)
    p = sub.add_parser("resolve")
    p.add_argument("--dir", required=True)
    p.add_argument("ids", nargs="+")
    p.add_argument("--status", required=True, choices=["fixed", "wontfix", "invalid"])
    p.add_argument("--note")
    p.set_defaults(func=cmd_resolve)
    p = sub.add_parser("status")
    p.add_argument("--dir", required=True)
    p.add_argument("--all", action="store_true")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("next")
    p.add_argument("--dir", required=True)
    p.set_defaults(func=cmd_next)
    p = sub.add_parser("summary")
    p.add_argument("--dir", required=True)
    p.set_defaults(func=cmd_summary)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
