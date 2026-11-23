#!/usr/bin/env python3
"""Time budgets and stuck detection for coding agents (Claude Code hooks + a CLI).

Agent commands (run through the Bash tool):
  timeguard.py start --agent NAME --task "..." --budget 45m [--run RUN] [--mode enforce|coach]
  timeguard.py phase NAME [--budget 10m]       close the current phase, open the next
  timeguard.py note "fact worth keeping"        save a fact instead of re-reading a file later
  timeguard.py notes                            print saved facts (after compaction, before re-reading)
  timeguard.py status [--all] [--run RUN]       elapsed vs budget, phase, signals (--all: every agent)
  timeguard.py report [--print]                 write the overrun/stuck report draft (facts pre-filled)
  timeguard.py finish [--status done|blocked]   close the timer
  timeguard.py extend --by 15m --reason "..."   orchestrator/user only: grant more time

Orchestrator commands:
  timeguard.py digest [--run RUN] [--write]     reasons and signals across reports -> prompt fixes
  timeguard.py install-hooks [--shared] [--uninstall] [--project DIR]
  timeguard.py hooks-json [--script PATH]       the hooks block, for `claude -p --settings`
  timeguard.py selftest                         simulate an agent's hook traffic and check every behaviour

Hook entry point (wired by install-hooks; never call it yourself):
  timeguard.py hook pre|post|stop               reads the hook JSON on stdin

State lives in <main checkout>/.agents/time/ (shared by every worktree of the repo).
Standard library only, Python 3.9+. Hooks never block a tool because of a bug in this file.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

DEFAULTS = {
    "budget_minutes": 45,
    "warn_at": [0.5, 0.75, 0.9],
    "grace": 0.15,               # after 100 %: a wrap-up window; enforcement starts at 100 % + grace
    "mode": "enforce",           # enforce: deny work tools once over grace or stuck; coach: nudge only
    "reread_limit": 3,           # same file read N times without an edit to it in between
    "search_repeat_limit": 3,    # same Grep/Glob pattern N times
    "same_error_limit": 2,       # same build/test error signature N times in a row
    "no_edit_minutes": 12,       # no Edit/Write for this long while tools keep running
    "no_edit_calls": 30,         # or this many tool calls without an edit
    "slow_build_seconds": 150,
    "slow_test_seconds": 240,
    "slow_command_seconds": 120,
    "stuck_signals_to_escalate": 3,
}

REASON_CODES = {
    "unclear-requirements": "Acceptance criteria were ambiguous or missing",
    "missing-context": "The prompt lacked file paths, conventions or facts the agent had to rediscover",
    "re-reading": "Re-read the same files to recover facts (context lost, compaction, no notes)",
    "wrong-plan": "The plan or approach given was wrong and had to change midway",
    "task-too-big": "The workstream was bigger than its budget; should have been split",
    "approach-churn": "Tried several approaches without a clear one to copy",
    "slow-build": "Builds took long (cold worktree, full app build, clean builds)",
    "slow-tests": "Tests took long (simulator tests where headless would do, full suite)",
    "flaky-test": "Non-deterministic tests needed reruns",
    "tooling-failure": "Simulator, Xcode, MCP or scripts failed",
    "environment": "Signing, permissions, network, missing tools",
    "dependency-blocked": "Waited on or worked around another workstream's unfinished output",
    "merge-conflict": "Conflicts with another workstream's files",
    "scope-creep": "Did work outside the brief",
    "external-blocker": "Needed a human decision, credentials or access",
}

FIXES = {
    "unclear-requirements": "Write acceptance criteria as testable lines in feature.md; ask the user before dispatch, not during.",
    "missing-context": "Add the missing paths/facts to context.md and to the prompt's 'Context pack' (file -> one-line purpose).",
    "re-reading": "Put key facts (types, signatures, conventions) in context.md; tell agents to `timeguard.py note` facts and `notes` before re-reading.",
    "wrong-plan": "Run a 5-minute spike or name the reference implementation to copy before dispatching.",
    "task-too-big": "Split the workstream (one screen or one layer per agent); cap budgets at 60-90 min per stream.",
    "approach-churn": "Name the approach and an existing file to mirror in the prompt ('do it like Features/Orders/...').",
    "slow-build": "Build one scheme/package, never clean, reuse warm worktrees, -only-testing; use the project's headless tests if it already has a headless core.",
    "slow-tests": "Run the touched suite only (`-only-testing`, `--filter`), headless tests first if the project already has them; full suite once at integration.",
    "flaky-test": "Inject clocks and fixtures; quarantine the flaky test and log it rather than rerunning.",
    "tooling-failure": "Add the failing tool's known fix to learnings.md; preflight the tool in setup.",
    "environment": "Preflight env (simulators, permissions, tokens) in orchestrator setup, not inside workstreams.",
    "dependency-blocked": "Land the shared contract (protocols, models, fixtures) in wave 0 before parallel streams.",
    "merge-conflict": "Give streams disjoint owned paths; shared files (DI container, routes) go to one stream or the integrator.",
    "scope-creep": "State out-of-scope items explicitly in the prompt.",
    "external-blocker": "Collect blockers in intake and resolve them with the user before dispatch.",
}

BUILD_RE = re.compile(r"xcodebuild\b(?!.*\btest\b)|\bswift build\b|scripts/build\.sh|scripts/run\.sh|tuist (?:build|generate)|build_(?:sim|run_sim|device|macos)\b|bazel build")
TEST_RE = re.compile(r"xcodebuild\b.*\btest\b|\bswift test\b|scripts/test\.sh|headless\.py test|fastlane .*test|test_(?:sim|device|macos)\b|bazel test")
QUIET_PHASES = re.compile(r"recon|explore|plan|review|research", re.IGNORECASE)
ERROR_LINE_RE = re.compile(
    r"(?:^|\s)(?:error|fatal error):\s.*|\*\* (?:BUILD|TEST) FAILED \*\*|recorded an issue.*|Expectation failed.*|Test Case .* failed.*",
    re.IGNORECASE,
)
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SEARCH_TOOLS = {"Grep", "Glob"}


# ---------------------------------------------------------------- paths and state

def main_root(start: Path | None = None) -> Path:
    """The main checkout (shared by all worktrees), found without running git."""
    path = (start or Path.cwd()).resolve()
    for candidate in [path, *path.parents]:
        dot_git = candidate / ".git"
        if dot_git.is_dir():
            return candidate
        if dot_git.is_file():
            text = dot_git.read_text(errors="replace").strip()
            if text.startswith("gitdir:"):
                gitdir = Path(text.split(":", 1)[1].strip())
                if not gitdir.is_absolute():
                    gitdir = (candidate / gitdir).resolve()
                # <main>/.git/worktrees/<name>  ->  <main>
                if gitdir.parent.name == "worktrees":
                    return gitdir.parent.parent.parent
            return candidate
    return path


def worktree_root(start: Path | None = None) -> Path:
    path = (start or Path.cwd()).resolve()
    for candidate in [path, *path.parents]:
        if (candidate / ".git").exists():
            return candidate
    return path


def agents_dir(root: Path) -> Path:
    return root / ".agents"


def time_dir(root: Path) -> Path:
    return agents_dir(root) / "time"


def load_config(root: Path) -> dict:
    config = dict(DEFAULTS)
    path = agents_dir(root) / "config.json"
    if path.exists():
        try:
            config.update(json.loads(path.read_text()).get("time_guard", {}))
        except (ValueError, OSError):
            pass
    return config


def now() -> float:
    return time.time()


def stamp(seconds: float) -> str:
    return dt.datetime.fromtimestamp(seconds).strftime("%H:%M:%S")


def minutes(seconds: float) -> str:
    return f"{seconds:.0f}s" if seconds < 120 else f"{seconds / 60:.0f}m"


def parse_duration(text: str) -> int:
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([hms]?)\s*", text or "")
    if not match:
        raise argparse.ArgumentTypeError(f"duration like 45m, 1.5h or 90s, got {text!r}")
    value, unit = float(match.group(1)), match.group(2) or "m"
    return int(value * {"h": 3600, "m": 60, "s": 1}[unit])


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True))
    os.replace(tmp, path)


def read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


@contextlib.contextmanager
def locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path) + ".lock", "a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def timer_path(root: Path, timer_id: str) -> Path:
    return time_dir(root) / "timers" / f"{timer_id}.json"


def binding_path(root: Path, key: str) -> Path:
    digest = hashlib.sha1(key.encode()).hexdigest()[:16]
    return time_dir(root) / "bindings" / f"{digest}.json"


def run_dir(root: Path, run: str | None) -> Path:
    return agents_dir(root) / "runs" / run if run else time_dir(root)


def report_path(root: Path, timer: dict) -> Path:
    return run_dir(root, timer.get("run")) / "reports" / f"{timer['agent']}.time.md"


def notes_path(root: Path, timer: dict) -> Path:
    return run_dir(root, timer.get("run")) / "notes" / f"{timer['agent']}.md"


def set_markers(root: Path, tree: Path) -> None:
    """`.agents/time/active` lets the hook command skip Python entirely when nothing is timed.
    Written in the main checkout and in the worktree, because $CLAUDE_PROJECT_DIR is the main
    checkout for in-session subagents but the worktree for a headless `claude -p` started there."""
    for base in {root, tree}:
        marker = time_dir(base) / "active"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()


def clear_markers(root: Path, tree: Path) -> None:
    if tree != root:
        with contextlib.suppress(OSError):
            (time_dir(tree) / "active").unlink()
    if not any(t["status"] not in ("done", "overrun", "blocked") or not t.get("ended") for t in all_timers(root)):
        with contextlib.suppress(OSError):
            (time_dir(root) / "active").unlink()


def all_timers(root: Path) -> list[dict]:
    folder = time_dir(root) / "timers"
    timers = [read_json(p) for p in sorted(folder.glob("*.json"))] if folder.exists() else []
    return [t for t in timers if t]


def resolve_timer(root: Path, timer_id: str | None, agent: str | None = None) -> dict:
    """For CLI commands: --id, $TIMEGUARD_ID, --agent, else the active timer for this worktree."""
    timer_id = timer_id or os.environ.get("TIMEGUARD_ID")
    if timer_id:
        timer = read_json(timer_path(root, timer_id))
        if timer:
            return timer
        sys.exit(f"No timer {timer_id}")
    active = [t for t in all_timers(root) if t["status"] not in ("done", "blocked")]
    if agent:
        active = [t for t in active if t["agent"] == agent]
    here = str(worktree_root())
    local = [t for t in active if t.get("worktree") == here]
    candidates = local or active
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        sys.exit("No active timer here. Start one: timeguard.py start --agent NAME --task '...' --budget 45m")
    listing = ", ".join(f"{t['id']} ({t['agent']})" for t in candidates)
    sys.exit(f"Several active timers: {listing}. Pass --id or --agent.")


def elapsed(timer: dict, at: float | None = None) -> float:
    return (at or now()) - timer["started"]


def budget(timer: dict) -> float:
    return timer["budget_s"] + sum(e["seconds"] for e in timer.get("extensions", []))


# ---------------------------------------------------------------- CLI: agent commands

def cmd_start(args: argparse.Namespace) -> int:
    root = main_root()
    config = load_config(root)
    budget_s = args.budget or config["budget_minutes"] * 60
    timer_id = f"{re.sub(r'[^A-Za-z0-9_-]', '-', args.agent)}-{uuid.uuid4().hex[:6]}"
    started = now()
    timer = {
        "id": timer_id,
        "agent": args.agent,
        "task": args.task,
        "run": args.run,
        "mode": args.mode or config["mode"],
        "budget_s": budget_s,
        "started": started,
        "status": "active",
        "worktree": str(worktree_root()),
        "branch": _git(["branch", "--show-current"]),
        "phases": [{"name": args.phase or "work", "budget_s": args.phase_budget, "started": started}],
        "extensions": [],
        "warned": [],
        "signals": [],
        "stats": {"calls": 0, "edits": 0, "last_edit": started, "calls_since_edit": 0},
        "reads": {},
        "searches": {},
        "errors": {"last": None, "count": 0},
        "slow": [],
        "inflight": {},
        "keys": [],
    }
    write_json(timer_path(root, timer_id), timer)
    set_markers(root, worktree_root())
    print(f"timeguard-id: {timer_id}")
    print(f"Budget {minutes(budget_s)} for '{args.task}' ({timer['mode']} mode). Started {stamp(started)}.")
    print(f"Notes:  {notes_path(root, timer)}   (timeguard.py note \"fact\")")
    print(f"Report: {report_path(root, timer)}  (timeguard.py report, if you overrun or get stuck)")
    print("Mark phases with `timeguard.py phase <name> --budget 10m`. Finish with `timeguard.py finish`.")
    return 0


def cmd_phase(args: argparse.Namespace) -> int:
    root = main_root()
    timer = resolve_timer(root, args.id, args.agent)
    path = timer_path(root, timer["id"])
    with locked(path):
        timer = read_json(path)
        t = now()
        timer["phases"][-1]["ended"] = t
        timer["phases"].append({"name": args.name, "budget_s": args.budget, "started": t})
        write_json(path, timer)
    spent = elapsed(timer)
    print(f"Phase '{args.name}' started at {minutes(spent)} of {minutes(budget(timer))}"
          + (f", phase budget {minutes(args.budget)}" if args.budget else "") + ".")
    return 0


def cmd_note(args: argparse.Namespace) -> int:
    root = main_root()
    timer = resolve_timer(root, args.id, args.agent)
    path = notes_path(root, timer)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(f"- [{stamp(now())}] {' '.join(args.text)}\n")
    print(f"Noted in {path}")
    return 0


def cmd_notes(args: argparse.Namespace) -> int:
    root = main_root()
    timer = resolve_timer(root, args.id, args.agent)
    path = notes_path(root, timer)
    print(path.read_text() if path.exists() else "No notes yet.")
    return 0


def describe(timer: dict, at: float | None = None) -> str:
    spent, total = elapsed(timer, at), budget(timer)
    phase = timer["phases"][-1]
    phase_spent = (at or now()) - phase["started"]
    phase_text = f"phase '{phase['name']}' {minutes(phase_spent)}" + (
        f"/{minutes(phase['budget_s'])}" if phase.get("budget_s") else ""
    )
    idle = (at or now()) - timer["stats"]["last_edit"]
    signals = ", ".join(sorted({s["kind"] for s in timer["signals"]})) or "none"
    return (f"{timer['agent']}: {minutes(spent)}/{minutes(total)} ({spent / total:.0%}) · {timer['status']} · "
            f"{phase_text} · last edit {minutes(idle)} ago · signals: {signals}")


def cmd_status(args: argparse.Namespace) -> int:
    root = main_root()
    if args.all or args.run:
        timers = [t for t in all_timers(root) if not args.run or t.get("run") == args.run]
        if not timers:
            print("No timers.")
        for timer in sorted(timers, key=lambda t: t["started"]):
            last_seen = timer.get("last_event", timer["started"])
            stale = " · NO ACTIVITY " + minutes(now() - last_seen) if (
                timer["status"] not in ("done", "blocked") and now() - last_seen > 600) else ""
            print(describe(timer) + stale + f" · {timer['id']}")
        return 0
    timer = resolve_timer(root, args.id, args.agent)
    print(describe(timer))
    for signal in timer["signals"][-5:]:
        print(f"  {stamp(signal['t'])} {signal['kind']}: {signal['detail']}")
    return 0


def build_report(root: Path, timer: dict) -> str:
    spent, total = elapsed(timer, timer.get("ended")), budget(timer)
    lines = [
        f"# Time report: {timer['agent']} - {timer['task']}",
        "",
        f"Status: **{timer['status']}** · budget {minutes(total)} · used {minutes(spent)} ({spent / total:.0%})"
        f" · run `{timer.get('run') or '-'}` · branch `{timer.get('branch') or '-'}` · worktree `{timer.get('worktree')}`",
        "",
        "## Timeline (auto)",
        "",
        "| Phase | Budget | Used |",
        "|---|---|---|",
    ]
    for phase in timer["phases"]:
        used = phase.get("ended", timer.get("ended") or now()) - phase["started"]
        lines.append(f"| {phase['name']} | {minutes(phase['budget_s']) if phase.get('budget_s') else '-'} | {minutes(used)} |")
    lines += ["", "## Signals (auto)", ""]
    if not timer["signals"]:
        lines.append("- none")
    for signal in timer["signals"]:
        lines.append(f"- {stamp(signal['t'])} **{signal['kind']}**: {signal['detail']}")
    rereads = sorted(((c, f.replace("@0", "")) for f, c in timer["reads"].items() if c >= 2), reverse=True)[:8]
    if rereads:
        lines += ["", "Most re-read files (reads without an edit in between):"]
        lines += [f"- {f} x{c}" for c, f in rereads]
    if timer["slow"]:
        total_slow = sum(s["seconds"] for s in timer["slow"])
        lines += ["", f"Slow commands ({minutes(total_slow)} in total):"]
        lines += [f"- {s['kind']} {s['seconds']:.0f}s: `{s['cmd'][:120]}`" for s in timer["slow"][-8:]]
    lines += [
        "",
        f"Tool calls: {timer['stats']['calls']} · edits: {timer['stats']['edits']}",
        "",
        "## Why it took longer (agent: fill in, one line of evidence each)",
        "",
        "Codes: " + ", ".join(REASON_CODES),
        "",
        "- <code>: <evidence>",
        "",
        "## What would have made it fast (agent: fill in)",
        "",
        "- The prompt should have said: ",
        "- The context pack should have included: ",
        "- Split or order the work differently: ",
        "- Tooling or commands: ",
        "",
        "## State of the work",
        "",
        "- Done and committed: ",
        "- Not done: ",
        "- Next step to finish: ",
        "",
    ]
    return "\n".join(lines)


def cmd_report(args: argparse.Namespace) -> int:
    root = main_root()
    timer = resolve_timer(root, args.id, args.agent)
    text = build_report(root, timer)
    if args.print:
        print(text)
        return 0
    path = report_path(root, timer)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not args.force:
        print(f"{path} exists; edit it (or --force to regenerate the facts).")
        return 0
    path.write_text(text)
    print(f"Wrote {path}. Fill in 'Why it took longer', 'What would have made it fast' and 'State of the work'.")
    return 0


def cmd_finish(args: argparse.Namespace) -> int:
    root = main_root()
    timer = resolve_timer(root, args.id, args.agent)
    path = timer_path(root, timer["id"])
    with locked(path):
        timer = read_json(path)
        t = now()
        timer["phases"][-1].setdefault("ended", t)
        timer["ended"] = t
        over = elapsed(timer, t) > budget(timer) or timer["status"] in ("overrun", "stuck", "enforced")
        timer["status"] = args.status or ("overrun" if over else "done")
        write_json(path, timer)
    for key in timer.get("keys", []):
        with contextlib.suppress(OSError):
            binding_path(root, key).unlink()
    clear_markers(root, Path(timer.get("worktree") or root))
    print(describe(timer, timer["ended"]))
    if over and not report_path(root, timer).exists():
        print(f"Over budget: run `timeguard.py report` and fill it in ({report_path(root, timer)}).")
    return 0


def cmd_extend(args: argparse.Namespace) -> int:
    root = main_root()
    timer = resolve_timer(root, args.id, args.agent)
    path = timer_path(root, timer["id"])
    with locked(path):
        timer = read_json(path)
        timer["extensions"].append({"seconds": args.by, "reason": args.reason, "t": now()})
        if timer["status"] in ("overrun", "enforced", "stuck"):
            timer["status"] = "active"
        timer["warned"] = [w for w in timer["warned"] if not w.startswith("budget-")]
        write_json(path, timer)
    print(f"Extended by {minutes(args.by)}: {describe(timer)}")
    return 0


# ---------------------------------------------------------------- digest

def cmd_digest(args: argparse.Namespace) -> int:
    root = main_root()
    timers = [t for t in all_timers(root) if not args.run or t.get("run") == args.run]
    reports = sorted((agents_dir(root) / "runs" / args.run / "reports").glob("*.time.md")) if args.run else \
        sorted(agents_dir(root).glob("**/reports/*.time.md"))
    codes: dict[str, list[str]] = {}
    for report in reports:
        for line in report.read_text().splitlines():
            match = re.match(r"\s*-\s*([a-z-]+)\s*:\s*(.+)", line)
            if match and match.group(1) in REASON_CODES and "<evidence>" not in match.group(2):
                codes.setdefault(match.group(1), []).append(f"{report.stem.replace('.time', '')}: {match.group(2).strip()}")
    # Auto-derived reasons from signals, so the digest is useful even when agents skimp on reports.
    auto: dict[str, int] = {}
    for timer in timers:
        for signal in timer["signals"]:
            mapped = {"reread": "re-reading", "slow-build": "slow-build", "slow-test": "slow-tests",
                      "same-error": "approach-churn", "no-progress": "approach-churn",
                      "search-repeat": "missing-context"}.get(signal["kind"])
            if mapped:
                auto[mapped] = auto.get(mapped, 0) + 1
    finished = [t for t in timers if t.get("ended")]
    over = [t for t in timers if elapsed(t, t.get("ended")) > budget(t)]
    out = [f"# Time digest{' for run ' + args.run if args.run else ''} ({dt.date.today().isoformat()})", ""]
    out.append(f"Agents: {len(timers)} · finished: {len(finished)} · over budget: {len(over)}")
    for timer in sorted(timers, key=lambda t: -elapsed(t, t.get("ended")) / budget(t)):
        out.append(f"- {describe(timer, timer.get('ended'))}")
    slow_total = sum(s["seconds"] for t in timers for s in t["slow"])
    if slow_total:
        out.append(f"\nTime in slow builds/tests: {minutes(slow_total)}")
    out += ["", "## Reasons (from reports, then from signals)", ""]
    ranked = sorted(set(codes) | set(auto), key=lambda c: -(len(codes.get(c, [])) * 2 + auto.get(c, 0)))
    if not ranked:
        out.append("- none recorded")
    for code in ranked:
        out.append(f"- **{code}** ({len(codes.get(code, []))} reported, {auto.get(code, 0)} signals): {REASON_CODES[code]}")
        for evidence in codes.get(code, [])[:4]:
            out.append(f"  - {evidence}")
    out += ["", "## Prompt and plan fixes to apply before re-dispatching", ""]
    for code in ranked:
        out.append(f"- [{code}] {FIXES[code]}")
    text = "\n".join(out) + "\n"
    print(text)
    if args.write:
        learnings = agents_dir(root) / "learnings.md"
        learnings.parent.mkdir(parents=True, exist_ok=True)
        with learnings.open("a") as handle:
            handle.write(f"\n## Candidates from {args.run or 'time digest'} ({dt.date.today().isoformat()})\n\n")
            for code in ranked:
                handle.write(f"- [{code}] {FIXES[code]}\n")
        print(f"Appended candidates to {learnings}. Curate them: keep what is project-specific and true.")
    return 0


# ---------------------------------------------------------------- hooks

def _git(args: list[str]) -> str:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _emit_context(event: str, text: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}))


def _deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}))


def _signal(timer: dict, kind: str, detail: str, stuck: bool = False) -> None:
    timer["signals"].append({"t": now(), "kind": kind, "detail": detail[:300], "stuck": stuck})


def _response_text(response) -> str:
    if response is None:
        return ""
    if isinstance(response, str):
        return response
    if isinstance(response, dict):
        parts = [str(response.get(k, "")) for k in ("stdout", "stderr", "output", "error", "content")]
        text = "\n".join(p for p in parts if p)
        return text or json.dumps(response)[:20000]
    return json.dumps(response)[:20000]


def _error_signature(text: str) -> str | None:
    for line in text.splitlines():
        match = ERROR_LINE_RE.search(line)
        if match:
            signature = re.sub(r"0x[0-9a-f]+|\d+\.\d+s|\(\d+(\.\d+)? seconds?\)", "", match.group(0).strip())
            return signature[:200]
    return None


def _classify(tool: str, command: str) -> str | None:
    probe = f"{tool} {command}"
    if TEST_RE.search(probe):
        return "test"
    if BUILD_RE.search(probe):
        return "build"
    return None


def _speed_tips(kind: str) -> str:
    if kind == "build":
        return ("Speed up: build only what you changed (the package with `swift build`, or one scheme), never `clean`, "
                "use the project's headless tests if it already has a headless core, and batch several edits per build.")
    if kind == "test":
        return ("Speed up: run the touched suite only (`-only-testing:Target/Suite`, `swift test --filter`), prefer "
                "existing headless tests over simulator tests if the project has them, and leave the full suite for integration.")
    return "If this command is slow every time, run it less often or in the background and keep working."


def _enforcement_allows(tool: str, tool_input: dict, timer: dict, root: Path) -> bool:
    report = str(report_path(root, timer))
    notes = str(notes_path(root, timer))
    if tool in EDIT_TOOLS or tool == "Read":
        target = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
        return target in (report, notes) or target.endswith(".time.md")
    if tool == "Bash":
        command = str(tool_input.get("command", ""))
        return bool(re.search(r"timeguard\.py|^\s*git\s+(add|commit|status|diff|log|stash|rev-parse|branch)\b", command))
    return tool in ("TodoWrite", "mcp__ccd_turn__update_plan")


def hook(event: str) -> int:
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    cwd = Path(payload.get("cwd") or os.getcwd())
    root = main_root(cwd)
    if not (time_dir(root) / "timers").exists():
        return 0
    key = payload.get("agent_id") or payload.get("session_id") or ""
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        tool_input = {}

    binding = read_json(binding_path(root, key)) if key else None
    if binding is None:
        # Bind on the PostToolUse of the agent's own `timeguard.py start` call.
        if event == "post" and tool == "Bash" and re.search(r"timeguard\.py\S*\s+start\b", str(tool_input.get("command", ""))):
            match = re.search(r"timeguard-id: ([\w-]+)", _response_text(payload.get("tool_response")))
            if match and timer_path(root, match.group(1)).exists():
                write_json(binding_path(root, key), {"timer": match.group(1), "key": key})
                path = timer_path(root, match.group(1))
                with locked(path):
                    timer = read_json(path)
                    timer["keys"] = sorted(set(timer.get("keys", [])) | {key})
                    if payload.get("agent_type"):
                        timer["agent_type"] = payload["agent_type"]
                    write_json(path, timer)
        return 0

    path = timer_path(root, binding["timer"])
    if not path.exists():
        return 0
    config = load_config(root)
    with locked(path):
        timer = read_json(path)
        if timer is None or timer["status"] in ("done", "blocked"):
            return 0
        if event == "pre":
            return _hook_pre(timer, path, tool, tool_input, payload, root)
        if event == "post":
            return _hook_post(timer, path, tool, tool_input, payload, root, config)
        if event == "stop":
            return _hook_stop(timer, path, payload, root)
    return 0


def _hook_pre(timer: dict, path: Path, tool: str, tool_input: dict, payload: dict, root: Path) -> int:
    call_key = payload.get("tool_use_id") or tool
    timer["inflight"][call_key] = now()
    if timer["status"] == "enforced" and timer["mode"] == "enforce" and not _enforcement_allows(tool, tool_input, timer, root):
        write_json(path, timer)
        _deny(
            f"Time guard: {describe(timer)}. Work tools are paused. Do this now: "
            f"(1) commit what works (`git add -A && git commit -m 'wip: ...'`), "
            f"(2) `python3 {sys.argv[0]} report` and fill in the reasons in {report_path(root, timer)}, "
            f"(3) `python3 {sys.argv[0]} finish --status {'blocked' if any(s['stuck'] for s in timer['signals']) else 'overrun'}`, "
            "(4) return your report to the orchestrator. Do not try other tools."
        )
        return 0
    write_json(path, timer)
    return 0


def _hook_post(timer: dict, path: Path, tool: str, tool_input: dict, payload: dict, root: Path, config: dict) -> int:
    t = now()
    stats = timer["stats"]
    stats["calls"] += 1
    stats["calls_since_edit"] += 1
    timer["last_event"] = t
    call_key = payload.get("tool_use_id") or tool
    started_at = timer["inflight"].pop(call_key, None)
    duration = t - started_at if started_at else 0.0
    messages: list[str] = []
    command = str(tool_input.get("command", ""))
    target = str(tool_input.get("file_path") or tool_input.get("notebook_path") or "")

    # Progress and re-reading.
    if tool in EDIT_TOOLS:
        stats["edits"] += 1
        stats["last_edit"] = t
        stats["calls_since_edit"] = 0
        timer["reads"] = {k: v for k, v in timer["reads"].items() if k.split("@", 1)[0] != target}
        timer["noprogress"] = {"warnings": 0, "next_t": None, "next_calls": None}
    elif tool == "Read" and target:
        read_key = f"{target}@{tool_input.get('offset') or 0}"
        count = timer["reads"].get(read_key, 0) + 1
        timer["reads"][read_key] = count
        if count == config["reread_limit"] or count == config["reread_limit"] + 3:
            stuck = count > config["reread_limit"]
            _signal(timer, "reread", f"{target} read {count}x without an edit", stuck=stuck)
            messages.append(
                f"Time guard: you have read {Path(target).name} {count} times without editing it. Save the facts you "
                f"need with `python3 {sys.argv[0]} note \"...\"` and read only the lines you need "
                "(Grep for the symbol, Read with offset/limit). Don't re-read it again."
            )
    elif tool in SEARCH_TOOLS:
        signature = f"{tool}:{tool_input.get('pattern', '')}:{tool_input.get('path', '')}"
        count = timer["searches"].get(signature, 0) + 1
        timer["searches"][signature] = count
        if count == config["search_repeat_limit"]:
            _signal(timer, "search-repeat", f"{tool} {tool_input.get('pattern', '')!r} run {count}x")
            messages.append(
                f"Time guard: same search run {count} times. Note the result (`timeguard.py note`) and move on."
            )

    # Slow builds and tests, repeated errors.
    kind = _classify(tool, command)
    limit = {"build": config["slow_build_seconds"], "test": config["slow_test_seconds"]}.get(
        kind or "", config["slow_command_seconds"])
    if duration > limit and (kind or tool == "Bash"):
        timer["slow"].append({"kind": kind or "command", "seconds": round(duration), "cmd": command or tool, "t": t})
        slow_kind = f"slow-{kind or 'command'}"
        _signal(timer, slow_kind if kind else "slow-command", f"{duration:.0f}s: {(command or tool)[:120]}")
        messages.append(f"Time guard: that {kind or 'command'} took {duration:.0f}s (limit {limit}s). {_speed_tips(kind or '')}")
    if kind:
        signature = _error_signature(_response_text(payload.get("tool_response")))
        errors = timer["errors"]
        if signature and signature == errors.get("last"):
            errors["count"] += 1
        else:
            errors["last"], errors["count"] = signature, 1 if signature else 0
        if signature and errors["count"] >= config["same_error_limit"]:
            stuck = errors["count"] > config["same_error_limit"]
            _signal(timer, "same-error", f"x{errors['count']}: {signature}", stuck=stuck)
            messages.append(
                f"Time guard: the same error {errors['count']} times in a row: `{signature}`. Stop retrying. Read the "
                "exact location it names, form one hypothesis, change one thing. If the next attempt fails the same "
                "way, write the report (`timeguard.py report`) and return it instead of trying again."
            )

    # No progress (not counted in read-only phases such as recon or review).
    phase = timer["phases"][-1]
    progress = timer.setdefault("noprogress", {"warnings": 0, "next_t": None, "next_calls": None})
    if not QUIET_PHASES.search(phase["name"]):
        due_t = progress["next_t"] or stats["last_edit"] + config["no_edit_minutes"] * 60
        due_calls = progress["next_calls"] or config["no_edit_calls"]
        if (t >= due_t and stats["calls_since_edit"] >= 8) or stats["calls_since_edit"] >= due_calls:
            progress["warnings"] += 1
            progress["next_t"] = t + config["no_edit_minutes"] * 60
            progress["next_calls"] = stats["calls_since_edit"] + config["no_edit_calls"]
            idle = t - stats["last_edit"]
            _signal(timer, "no-progress", f"no edits for {minutes(idle)} / {stats['calls_since_edit']} calls",
                    stuck=progress["warnings"] > 1)
            messages.append(
                f"Time guard: no edits for {minutes(idle)} ({stats['calls_since_edit']} tool calls). If you are "
                "exploring, write the plan down in one note and start editing. If you are blocked, say why in the "
                "report and return."
            )

    # Phase and budget thresholds.
    if phase.get("budget_s") and t - phase["started"] > phase["budget_s"] and f"phase-{len(timer['phases'])}" not in timer["warned"]:
        timer["warned"].append(f"phase-{len(timer['phases'])}")
        _signal(timer, "phase-over", f"phase '{phase['name']}' over its {minutes(phase['budget_s'])}")
        messages.append(f"Time guard: phase '{phase['name']}' is over its {minutes(phase['budget_s'])} budget. "
                        "Wrap it up or cut scope, then start the next phase.")
    ratio = elapsed(timer, t) / budget(timer)
    crossed = [th for th in config["warn_at"] if ratio >= th and f"budget-{th}" not in timer["warned"]]
    timer["warned"].extend(f"budget-{th}" for th in crossed)
    if crossed and ratio < 1:
        messages.append(
            f"Time guard: {ratio:.0%} of the {minutes(budget(timer))} budget used. "
            + ("Prioritise: finish the must-haves, commit, skip nice-to-haves." if max(crossed) >= 0.75 else
               "Check you are on the shortest path to done.")
        )
    if ratio >= 1 and "budget-over" not in timer["warned"]:
        timer["warned"].append("budget-over")
        timer["status"] = "overrun"
        _signal(timer, "over-budget", f"{minutes(elapsed(timer, t))} of {minutes(budget(timer))}")
        messages.append(
            f"Time guard: budget reached. You have {config['grace']:.0%} grace to wrap up: commit what works, run "
            f"`python3 {sys.argv[0]} report`, fill in why it took longer, then `finish --status overrun` and return. "
            + ("After the grace period work tools are paused." if timer["mode"] == "enforce" else "")
        )
    if ratio >= 1 + config["grace"] and timer["mode"] == "enforce" and timer["status"] != "enforced":
        timer["status"] = "enforced"

    # Stuck escalation.
    stuck_signals = sum(1 for s in timer["signals"] if s.get("stuck"))
    if stuck_signals >= config["stuck_signals_to_escalate"] and "stuck" not in timer["warned"]:
        timer["warned"].append("stuck")
        timer["status"] = "stuck" if timer["mode"] != "enforce" else "enforced"
        messages.append(
            "Time guard: you look stuck (" + ", ".join(s["kind"] for s in timer["signals"] if s.get("stuck")) + "). "
            f"Stop here: commit what works, `python3 {sys.argv[0]} report`, fill in the reasons and what would have "
            "helped, `finish --status blocked`, and return the report to the orchestrator."
        )

    write_json(path, timer)
    if messages:
        _emit_context("PostToolUse", "\n".join(messages))
    return 0


def _hook_stop(timer: dict, path: Path, payload: dict, root: Path) -> int:
    needs_report = timer["status"] in ("overrun", "stuck", "enforced") or elapsed(timer) > budget(timer)
    if needs_report and not report_path(root, timer).exists() and "stop-blocked" not in timer["warned"] \
            and not payload.get("stop_hook_active"):
        timer["warned"].append("stop-blocked")
        write_json(path, timer)
        print(json.dumps({
            "decision": "block",
            "reason": f"Time guard: this run went over budget or got stuck. Before stopping, run `python3 {sys.argv[0]} "
                      f"report`, fill in {report_path(root, timer)}, then `finish`, and include the report path in "
                      "your final message.",
        }))
    return 0


# ---------------------------------------------------------------- install

def hooks_block(command: str) -> dict:
    def entry(arg: str, matcher: str | None = "*") -> list[dict]:
        hook_entry = {"type": "command", "command": f"{command} hook {arg} || true", "timeout": 10}
        block: dict = {"hooks": [hook_entry]}
        if matcher is not None:
            block["matcher"] = matcher
        return [block]

    return {
        "PreToolUse": entry("pre"),
        "PostToolUse": entry("post"),
        "Stop": entry("stop", None),
        "SubagentStop": entry("stop", None),
    }


def cmd_hooks_json(args: argparse.Namespace) -> int:
    script = args.script or str(Path(__file__).resolve())
    marker = time_dir(main_root()) / "active"
    command = f'test -e "{marker}" && "{Path(sys.executable).resolve()}" "{script}"'
    print(json.dumps({"hooks": hooks_block(command)}, indent=2))
    return 0


def cmd_install_hooks(args: argparse.Namespace) -> int:
    project = Path(args.project).resolve() if args.project else main_root()
    settings = project / ".claude" / ("settings.json" if args.shared else "settings.local.json")
    data = read_json(settings) or {}
    hooks = data.setdefault("hooks", {})
    for event in list(hooks):
        hooks[event] = [b for b in hooks[event]
                        if not any("timeguard.py" in h.get("command", "") for h in b.get("hooks", []))]
        if not hooks[event]:
            del hooks[event]
    if args.uninstall:
        if not hooks:
            data.pop("hooks", None)
        write_json(settings, data)
        print(f"Removed time-guard hooks from {settings}")
        return 0

    bin_dir = agents_dir(project) / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    target = bin_dir / "timeguard.py"
    shutil.copy2(Path(__file__).resolve(), target)
    target.chmod(0o755)
    if args.shared:
        script, marker, python = ('"$CLAUDE_PROJECT_DIR/.agents/bin/timeguard.py"',
                                  '"$CLAUDE_PROJECT_DIR/.agents/time/active"', "python3")
    else:
        script, marker = f'"{target}"', f'"{time_dir(project) / "active"}"'
        python = f'"{Path(sys.executable).resolve()}"'   # skips version-manager shims (~100 ms per call)
    command = f"test -e {marker} && test -f {script} && {python} {script}"
    for event, blocks in hooks_block(command).items():
        hooks.setdefault(event, []).extend(blocks)
    write_json(settings, data)
    _ensure_gitignore(project, shared=args.shared)
    print(f"Installed time-guard hooks in {settings} -> {target}")
    print("Hooks are no-ops until an agent runs `timeguard.py start`. Restart running sessions to load them.")
    return 0


def _ensure_gitignore(project: Path, shared: bool) -> None:
    gitignore = project / ".gitignore"
    wanted = [".agents/time/", ".agents/runs/"] + ([] if shared else [".agents/bin/"])
    existing = gitignore.read_text().splitlines() if gitignore.exists() else []
    missing = [line for line in wanted if line not in existing]
    if missing:
        with gitignore.open("a") as handle:
            handle.write(("\n" if existing and existing[-1] else "") + "# agent time tracking\n" + "\n".join(missing) + "\n")


# ---------------------------------------------------------------- selftest

def cmd_selftest(args: argparse.Namespace) -> int:
    """Simulates an agent's hook traffic in a throwaway repo + worktree and checks every behaviour."""
    import tempfile

    script = str(Path(__file__).resolve())
    failures: list[str] = []

    def check(name: str, condition: bool) -> None:
        print(("ok    " if condition else "FAIL  ") + name)
        if not condition:
            failures.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        repo, tree = Path(tmp) / "repo", Path(tmp) / "repo-wt"
        repo.mkdir()
        git = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*git, "init", "-q"], cwd=repo, check=True)
        (repo / "a.swift").write_text("let a = 1\n")
        subprocess.run([*git, "add", "."], cwd=repo, check=True)
        subprocess.run([*git, "commit", "-qm", "init"], cwd=repo, check=True)
        subprocess.run([*git, "worktree", "add", "-q", str(tree), "-b", "agent/test"], cwd=repo, check=True)

        def run(*cli: str) -> str:
            return subprocess.run([sys.executable, script, *cli], cwd=tree, capture_output=True, text=True).stdout

        def fire(event: str, **payload) -> dict:
            body = {"session_id": "S", "agent_id": "A", "cwd": str(tree), **payload}
            out = subprocess.run([sys.executable, script, "hook", event], cwd=tree, input=json.dumps(body),
                                 capture_output=True, text=True).stdout.strip()
            return json.loads(out) if out else {}

        started = run("start", "--agent", "probe", "--task", "selftest", "--budget", "60s", "--run", "selftest")
        timer_id = re.search(r"timeguard-id: ([\w-]+)", started)
        check("start prints a timer id", bool(timer_id))
        state_file = repo / ".agents" / "time" / "timers" / f"{timer_id.group(1)}.json"
        check("state lives in the main checkout", state_file.exists())
        check("unbound agent is ignored", fire("post", tool_name="Read", tool_input={"file_path": "x"}) == {})
        fire("post", tool_name="Bash", tool_input={"command": f"python3 {script} start --agent probe"},
             tool_response={"stdout": started})
        check("start call binds the agent", any((repo / ".agents/time/bindings").glob("*.json")))
        target = str(tree / "a.swift")
        outputs = [fire("post", tool_name="Read", tool_input={"file_path": target}) for _ in range(3)]
        check("third re-read is flagged", "read a.swift 3 times" in json.dumps(outputs[-1]))
        error = {"stdout": "/x/A.swift:3:1: error: cannot find 'Foo' in scope"}
        for n in range(2):
            fire("pre", tool_name="Bash", tool_use_id=f"b{n}", tool_input={"command": "xcodebuild build"})
            last = fire("post", tool_name="Bash", tool_use_id=f"b{n}", tool_input={"command": "xcodebuild build"},
                        tool_response=error)
        check("repeated build error is flagged", "same error 2 times" in json.dumps(last))
        data = json.loads(state_file.read_text())
        data["inflight"]["slow"] = now() - 400
        data["started"] = now() - 70
        state_file.write_text(json.dumps(data))
        last = fire("post", tool_name="Bash", tool_use_id="slow", tool_input={"command": "xcodebuild test -scheme App"})
        check("slow test is flagged", "that test took" in json.dumps(last))
        check("over budget is announced", "budget reached" in json.dumps(last))
        denied = fire("pre", tool_name="Edit", tool_input={"file_path": target})
        check("work tools are denied after grace",
              denied.get("hookSpecificOutput", {}).get("permissionDecision") == "deny")
        check("git commit stays allowed", fire("pre", tool_name="Bash", tool_input={"command": "git commit -m wip"}) == {})
        blocked = fire("stop", hook_event_name="SubagentStop")
        check("stop without a report is blocked once", blocked.get("decision") == "block")
        run("report")
        check("report is written", any((repo / ".agents/runs/selftest/reports").glob("*.time.md")))
        run("finish", "--status", "overrun")
        check("finish unbinds the agent", not any((repo / ".agents/time/bindings").glob("*.json")))
        check("digest runs", "Time digest" in run("digest", "--run", "selftest"))

    print("selftest " + ("passed" if not failures else f"FAILED: {', '.join(failures)}"))
    return 1 if failures else 0


# ---------------------------------------------------------------- main

def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "hook":
        try:
            return hook(sys.argv[2])
        except Exception as error:  # never block a tool because of a bug here
            with contextlib.suppress(Exception):
                log = time_dir(main_root()) / "hook-errors.log"
                log.parent.mkdir(parents=True, exist_ok=True)
                with log.open("a") as handle:
                    handle.write(f"{dt.datetime.now().isoformat()} {sys.argv[2]}: {error!r}\n")
            return 0

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def with_target(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
        p.add_argument("--id", help="timer id (default: the active timer in this worktree)")
        p.add_argument("--agent", help="pick the active timer by agent name")
        return p

    p = sub.add_parser("start")
    p.add_argument("--agent", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--budget", type=parse_duration)
    p.add_argument("--run")
    p.add_argument("--mode", choices=["enforce", "coach"])
    p.add_argument("--phase")
    p.add_argument("--phase-budget", type=parse_duration)
    p.set_defaults(func=cmd_start)

    p = with_target(sub.add_parser("phase"))
    p.add_argument("name")
    p.add_argument("--budget", type=parse_duration)
    p.set_defaults(func=cmd_phase)

    p = with_target(sub.add_parser("note"))
    p.add_argument("text", nargs="+")
    p.set_defaults(func=cmd_note)

    p = with_target(sub.add_parser("notes"))
    p.set_defaults(func=cmd_notes)

    p = with_target(sub.add_parser("status"))
    p.add_argument("--all", action="store_true")
    p.add_argument("--run")
    p.set_defaults(func=cmd_status)

    p = with_target(sub.add_parser("report"))
    p.add_argument("--print", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_report)

    p = with_target(sub.add_parser("finish"))
    p.add_argument("--status", choices=["done", "overrun", "blocked"])
    p.set_defaults(func=cmd_finish)

    p = with_target(sub.add_parser("extend"))
    p.add_argument("--by", type=parse_duration, required=True)
    p.add_argument("--reason", required=True)
    p.set_defaults(func=cmd_extend)

    p = sub.add_parser("digest")
    p.add_argument("--run")
    p.add_argument("--write", action="store_true")
    p.set_defaults(func=cmd_digest)

    p = sub.add_parser("install-hooks")
    p.add_argument("--shared", action="store_true", help="write .claude/settings.json (commit .agents/bin too)")
    p.add_argument("--uninstall", action="store_true")
    p.add_argument("--project")
    p.set_defaults(func=cmd_install_hooks)

    p = sub.add_parser("selftest", help="simulate hook traffic in a temp repo and check every behaviour")
    p.set_defaults(func=cmd_selftest)

    p = sub.add_parser("hooks-json")
    p.add_argument("--script")
    p.set_defaults(func=cmd_hooks_json)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
