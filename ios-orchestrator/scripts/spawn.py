#!/usr/bin/env python3
"""Run workstreams as headless `claude -p` processes, one git worktree each.

Use this instead of in-session subagents for long runs, CI, or when the orchestrating session
may restart. In-session subagents (Agent tool, isolation "worktree") are the default; see SKILL.md.

  spawn.py start <run> <stream> [--model sonnet] [--dry-run]   one stream, from prompts/<stream>[.vN].md
  spawn.py wave <run> <N> [--model sonnet]                      every stream of wave N, max_parallel at a time
  spawn.py wait <run> [--poll 30]                               block until running streams exit, starting queued ones
  spawn.py status <run>                                         pid alive?, exit, result line, time-guard status
  spawn.py stop <run> <stream>                                  terminate a stream's process group

Worktrees: <repo>/.claude/worktrees/<run>-<stream> on branch agent/<run>/<stream>, created from the
prompt's base commit (or reused for a continuation). Logs: .agents/runs/<run>/logs/<stream>.json.
Time-guard hooks are passed with --settings (absolute paths), so they run even though the worktree's
.claude/settings.local.json doesn't exist. Standard library only, Python 3.9+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import orchestrate as orch  # noqa: E402

DEFAULT_TOOLS = ["Read", "Edit", "Write", "Grep", "Glob", "Bash(git *)", "Bash(swift *)", "Bash(xcodebuild *)",
                 "Bash(xcrun *)", "Bash(python3 *)", "Bash(./scripts/*)", "Bash(swiftlint *)", "Bash(swiftformat *)",
                 "Bash(ls *)", "Bash(cat *)", "Bash(mkdir *)", "Bash(test *)"]


def latest_prompt(folder: Path, stream: str) -> Path:
    prompts = sorted(folder.glob(f"prompts/{stream}*.md"),
                     key=lambda p: int(re.search(r"\.v(\d+)\.md$", p.name).group(1)) if ".v" in p.name else 1)
    if not prompts:
        sys.exit(f"No prompt for {stream}. Run: orchestrate.py prompts {folder.name} --wave <N>")
    return prompts[-1]


def worktree_for(folder: Path, stream: str) -> tuple[Path, str]:
    return orch.ROOT / ".claude" / "worktrees" / f"{folder.name}-{stream}", f"agent/{folder.name}/{stream}"


def hooks_settings(folder: Path) -> Path | None:
    guard = orch.timeguard()
    if not guard.exists():
        return None
    out = folder / "hooks.settings.json"
    result = subprocess.run([sys.executable, str(guard), "hooks-json", "--script", str(guard)],
                            capture_output=True, text=True, cwd=orch.ROOT)
    if result.returncode != 0:
        return None
    out.write_text(result.stdout)
    return out


def alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    try:  # reap if it is our zombie child
        finished, _ = os.waitpid(pid, os.WNOHANG)
        return finished == 0
    except ChildProcessError:
        return True


def start(folder: Path, stream: str, model: str | None, dry_run: bool) -> bool:
    plan = orch.plan_of(folder)
    state = orch.state_of(folder, plan)
    entry = state["streams"].get(stream)
    if entry is None:
        sys.exit(f"Unknown stream {stream}")
    if alive(entry.get("pid")):
        print(f"{stream}: already running (pid {entry['pid']})")
        return False
    prompt_path = latest_prompt(folder, stream)
    prompt = prompt_path.read_text()
    base = re.search(r"git checkout -B \S+ ([0-9a-f]{7,40})", prompt)
    tree, branch = worktree_for(folder, stream)
    cfg = orch.config().get("orchestrator", {})
    command = ["claude", "-p", prompt, "--output-format", "json",
               "--permission-mode", cfg.get("headless_permission_mode", "acceptEdits"),
               "--allowedTools", *cfg.get("headless_allowed_tools", DEFAULT_TOOLS)]
    settings = hooks_settings(folder)
    if settings:
        command += ["--settings", str(settings)]
    if model or cfg.get("headless_model"):
        command += ["--model", model or cfg["headless_model"]]
    if cfg.get("headless_max_turns"):
        command += ["--max-turns", str(cfg["headless_max_turns"])]
    if dry_run:
        print(f"worktree {tree} (branch {branch}, base {base.group(1)[:10] if base else 'HEAD'})")
        print(" ".join(c if c is not prompt else f"<{prompt_path.name}>" for c in command))
        return False
    if not shutil.which("claude"):
        sys.exit("claude CLI not found on PATH")
    if not tree.exists():
        tree.parent.mkdir(parents=True, exist_ok=True)
        if orch.git("rev-parse", "--verify", "--quiet", branch):
            orch.git("worktree", "add", str(tree), branch, check=True)
        else:
            orch.git("worktree", "add", "-b", branch, str(tree), base.group(1) if base else "HEAD", check=True)
    logs = folder / "logs"
    logs.mkdir(exist_ok=True)
    out = (logs / f"{stream}.json").open("w")
    err = (logs / f"{stream}.err").open("w")
    process = subprocess.Popen(command, cwd=tree, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                               start_new_session=True)
    entry.update({"status": "running", "pid": process.pid, "branch": branch, "worktree": str(tree),
                  "prompt": prompt_path.name, "started": time.time()})
    entry["dispatches"] = entry.get("dispatches", 0) + 1
    orch.save_json(folder / "state.json", state)
    print(f"started {stream}: pid {process.pid} in {tree} ({prompt_path.name})")
    return True


def result_line(folder: Path, stream: str) -> str:
    log = folder / "logs" / f"{stream}.json"
    if not log.exists() or not log.stat().st_size:
        return ""
    try:
        data = json.loads(log.read_text())
    except ValueError:
        return "(log is not JSON yet)"
    text = str(data.get("result", "")).strip().splitlines()
    head = f"{'ERROR ' if data.get('is_error') else ''}turns {data.get('num_turns', '?')}"
    if data.get("total_cost_usd") is not None:
        head += f", ${data['total_cost_usd']:.2f}"
    return head + (": " + text[-1][:160] if text else "")


def refresh(folder: Path) -> dict:
    plan = orch.plan_of(folder)
    state = orch.state_of(folder, plan)
    changed = False
    for stream, entry in state["streams"].items():
        if entry.get("status") == "running" and entry.get("pid") and not alive(entry["pid"]):
            log = folder / "logs" / f"{stream}.json"
            outcome = "done"
            try:
                data = json.loads(log.read_text())
                if data.get("is_error"):
                    outcome = "blocked"
            except (OSError, ValueError):
                outcome = "blocked"
            if (folder / "reports" / f"{stream}.time.md").exists():
                outcome = "overrun" if outcome == "done" else outcome
            entry["status"] = outcome
            entry["finished"] = time.time()
            entry["pid"] = None
            changed = True
            print(f"finished {stream}: {outcome} · {result_line(folder, stream)}")
    if changed:
        orch.save_json(folder / "state.json", state)
    return state


def cmd_start(args: argparse.Namespace) -> int:
    start(orch.run_dir(args.run), args.stream, args.model, args.dry_run)
    return 0


def cmd_wave(args: argparse.Namespace) -> int:
    folder = orch.run_dir(args.run)
    plan = orch.plan_of(folder)
    limit = plan.get("max_parallel") or orch.config().get("orchestrator", {}).get("max_parallel", 3)
    streams = [s["id"] for s in plan["streams"] if s.get("wave", 0) == args.wave]
    state = refresh(folder)
    running = sum(1 for e in state["streams"].values() if e.get("status") == "running")
    queued = []
    for stream in streams:
        if state["streams"][stream]["status"] not in ("pending", "overrun", "blocked"):
            continue
        if running < limit:
            if start(folder, stream, args.model, args.dry_run):
                running += 1
        else:
            queued.append(stream)
    if queued:
        queue = folder / "queue.json"
        orch.save_json(queue, {"streams": queued, "model": args.model})
        print(f"queued (max_parallel {limit}): {', '.join(queued)} - `spawn.py wait {folder.name}` starts them")
    return 0


def cmd_wait(args: argparse.Namespace) -> int:
    folder = orch.run_dir(args.run)
    plan = orch.plan_of(folder)
    limit = plan.get("max_parallel") or orch.config().get("orchestrator", {}).get("max_parallel", 3)
    while True:
        state = refresh(folder)
        running = [s for s, e in state["streams"].items() if e.get("status") == "running"]
        queue_path = folder / "queue.json"
        queue = orch.load_json(queue_path, {"streams": []})
        while queue["streams"] and len(running) < limit:
            stream = queue["streams"].pop(0)
            if start(folder, stream, queue.get("model"), False):
                running.append(stream)
        orch.save_json(queue_path, queue)
        if not running and not queue["streams"]:
            print("All streams finished. Next: read each report, then orchestrate.py merge / re-dispatch.")
            return 0
        time.sleep(args.poll)


def cmd_status(args: argparse.Namespace) -> int:
    folder = orch.run_dir(args.run)
    state = refresh(folder)
    for stream, entry in state["streams"].items():
        pid = entry.get("pid")
        line = result_line(folder, stream)
        print(f"{stream:18} {entry['status']:8} " + (f"pid {pid} " if pid else "") + (line or ""))
    guard = orch.timeguard()
    if guard.exists():
        print("time guard:", flush=True)
        subprocess.run([sys.executable, str(guard), "status", "--run", folder.name], cwd=orch.ROOT)
    return 0


def cmd_stop(args: argparse.Namespace) -> int:
    folder = orch.run_dir(args.run)
    plan = orch.plan_of(folder)
    state = orch.state_of(folder, plan)
    entry = state["streams"].get(args.stream, {})
    pid = entry.get("pid")
    if not alive(pid):
        print(f"{args.stream}: not running")
        return 0
    os.killpg(os.getpgid(pid), signal.SIGTERM)
    entry["status"] = "blocked"
    entry["pid"] = None
    orch.save_json(folder / "state.json", state)
    print(f"stopped {args.stream} (pid {pid}); its worktree and commits are kept")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("start")
    p.add_argument("run")
    p.add_argument("stream")
    p.add_argument("--model")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_start)
    p = sub.add_parser("wave")
    p.add_argument("run")
    p.add_argument("wave", type=int)
    p.add_argument("--model")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_wave)
    p = sub.add_parser("wait")
    p.add_argument("run")
    p.add_argument("--poll", type=int, default=30)
    p.set_defaults(func=cmd_wait)
    p = sub.add_parser("status")
    p.add_argument("run")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("stop")
    p.add_argument("run")
    p.add_argument("stream")
    p.set_defaults(func=cmd_stop)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
