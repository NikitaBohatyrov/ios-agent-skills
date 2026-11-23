#!/usr/bin/env python3
"""Orchestrate a feature across agents: setup, run folders, plan checks, prompts, state, merge, report.

  orchestrate.py setup [--shared]                  once per project: .agents/, agent definitions, time-guard hooks
  orchestrate.py new <slug>                         create .agents/runs/<date>-<slug>/ with feature/context/plan templates
  orchestrate.py deadline <run> --in 4h | --at 18:00 [--freeze 0.75] [--clear]
                                                    deadline mode: whole-run time box with a feature freeze
  orchestrate.py check <run>                        validate plan.json (ownership, waves, budgets, criteria coverage)
  orchestrate.py size <run>                         recommend agents, worktrees, waves and review loops from plan.json
  orchestrate.py prompts <run> --wave N [--stream S] [--base SHA]
                                                    render prompts/<stream>[.vN].md (base = current HEAD)
  orchestrate.py lint-prompts <run>                 placeholders filled, required sections present, sizes sane
  orchestrate.py mark <run> <stream> --status S [--branch B] [--worktree W] [--report R]
  orchestrate.py status <run>                       streams, branches, time used (time-guard), next action
  orchestrate.py merge <run> [--dry-run]            merge done streams into the current branch in wave order
  orchestrate.py report <run>                       write summary.md (streams, time, reviews, open items)
  orchestrate.py cleanup <run> [--branches]         remove worktrees (and merged branches) of merged streams

<run> is the folder name under .agents/runs/ (or a path). Standard library only, Python 3.9+.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SKILLS_ROOT = SKILL_DIR.parent
TEMPLATES = SKILL_DIR / "templates"
REQUIRED_SECTIONS = ["## Goal", "## Branch and base", "## Scope", "## Context pack", "## Acceptance criteria",
                     "## Commands", "## Time budget", "## Review", "## Definition of done", "## Report"]
PHASE_SPLIT = {"recon": 0.10, "implement": 0.55, "verify": 0.15, "review": 0.20}
STATUSES = ["pending", "running", "done", "overrun", "blocked", "merged", "dropped"]


# ---------------------------------------------------------------- helpers

def git(*args: str, cwd: Path | None = None, check: bool = False) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd)
    if check and result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip() if result.returncode == 0 else ""


def main_root() -> Path:
    common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    if common:
        path = Path(common)
        return path.parent if path.name == ".git" else path
    top = git("rev-parse", "--show-toplevel")
    if not top:
        sys.exit("Not inside a git repository.")
    return Path(top)


ROOT = main_root()
AGENTS = ROOT / ".agents"


def run_dir(run: str) -> Path:
    path = Path(run)
    if path.is_dir():
        return path.resolve()
    candidate = AGENTS / "runs" / run
    if not candidate.is_dir():
        matches = sorted((AGENTS / "runs").glob(f"*{run}*")) if (AGENTS / "runs").exists() else []
        if len(matches) == 1:
            return matches[0]
        sys.exit(f"No run folder {candidate}" + (f" (matches: {', '.join(m.name for m in matches)})" if matches else ""))
    return candidate


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except ValueError as error:
        sys.exit(f"{path}: invalid JSON ({error})")


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=False) + "\n")


def config() -> dict:
    return load_json(AGENTS / "config.json", {}) or {}


def plan_of(folder: Path) -> dict:
    plan = load_json(folder / "plan.json")
    if not plan:
        sys.exit(f"{folder / 'plan.json'} is missing. Write the plan first (templates/plan.json).")
    return plan


def state_of(folder: Path, plan: dict) -> dict:
    state = load_json(folder / "state.json", {"streams": {}})
    for stream in plan.get("streams", []):
        state["streams"].setdefault(stream["id"], {"status": "pending", "dispatches": 0, "branch": None,
                                                   "worktree": None, "reports": []})
    return state


def timeguard() -> Path:
    local = AGENTS / "bin" / "timeguard.py"
    return local if local.exists() else SKILLS_ROOT / "ios-time-guard" / "scripts" / "timeguard.py"


def timers_for(run: str) -> dict[str, dict]:
    timers = {}
    folder = AGENTS / "time" / "timers"
    for path in folder.glob("*.json") if folder.exists() else []:
        try:
            timer = json.loads(path.read_text())
        except ValueError:
            continue
        if timer.get("run") == run:
            previous = timers.get(timer["agent"])
            if previous is None or timer["started"] > previous["started"]:
                timers[timer["agent"]] = timer
    return timers


def static_prefix(pattern: str) -> str:
    return re.split(r"[*?\[]", pattern, maxsplit=1)[0]


def patterns_overlap(a: str, b: str, files: list[str]) -> bool:
    if any(fnmatch.fnmatch(f, a) and fnmatch.fnmatch(f, b) for f in files):
        return True
    pa, pb = static_prefix(a), static_prefix(b)
    return bool(pa and pb and (pa.startswith(pb) or pb.startswith(pa)))


# ---------------------------------------------------------------- setup / new

def cmd_setup(args: argparse.Namespace) -> int:
    was_clean = not git("status", "--porcelain")
    AGENTS.mkdir(exist_ok=True)
    created = []
    config_path = AGENTS / "config.json"
    if not config_path.exists():
        shutil.copy(TEMPLATES / "agents-config.json", config_path)
        created.append(str(config_path.relative_to(ROOT)))
    learnings = AGENTS / "learnings.md"
    if not learnings.exists():
        shutil.copy(TEMPLATES / "learnings.md", learnings)
        created.append(str(learnings.relative_to(ROOT)))
    agents_dir = ROOT / ".claude" / "agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    for source in [TEMPLATES / "agents" / "ios-implementer.md",
                   TEMPLATES / "agents" / "test-writer.md",
                   SKILLS_ROOT / "ios-review-loop" / "templates" / "agents" / "ios-reviewer.md",
                   SKILLS_ROOT / "ios-sim-verify" / "templates" / "agents" / "ui-verifier.md"]:
        target = agents_dir / source.name
        if source.exists() and not target.exists():
            shutil.copy(source, target)
            created.append(str(target.relative_to(ROOT)))
    gitignore = ROOT / ".gitignore"
    lines = gitignore.read_text().splitlines() if gitignore.exists() else []
    wanted = [".agents/runs/", ".agents/time/", ".agents/logs/", ".claude/worktrees/"]
    missing = [w for w in wanted if w not in lines]
    if missing:
        with gitignore.open("a") as handle:
            handle.write(("\n" if lines and lines[-1] else "") + "# agent orchestration\n" + "\n".join(missing) + "\n")
        created.append(".gitignore entries")
    print("Created: " + (", ".join(created) or "nothing new"), flush=True)
    guard = SKILLS_ROOT / "ios-time-guard" / "scripts" / "timeguard.py"
    if guard.exists():
        subprocess.run([sys.executable, str(guard), "install-hooks", "--project", str(ROOT)]
                       + (["--shared"] if args.shared else []), check=False)
    else:
        print("ios-time-guard not found next to this skill; budgets won't be enforced.")
    gate = SKILLS_ROOT / "ios-review-loop" / "scripts" / "gate.py"
    print("\nPreflight:")
    preflight = [
        ("git clean before setup (commit or stash before dispatching agents)", was_clean),
        ("claude CLI (headless mode)", bool(shutil.which("claude"))),
        ("xcodebuild", bool(shutil.which("xcodebuild"))),
        ("swiftlint", bool(shutil.which("swiftlint"))),
    ]
    for name, ok in preflight:
        print(f"  {'ok ' if ok else 'n/a'} {name}")
    if gate.exists():
        print("\nGate detection (edit .agents/config.json 'commands' where it says skip):", flush=True)
        subprocess.run([sys.executable, str(gate), "detect"], cwd=ROOT, check=False)
    print("\nCommit .agents/config.json, .agents/learnings.md and .claude/agents/ so teammates and worktrees get them.")
    return 0


def cmd_new(args: argparse.Namespace) -> int:
    slug = re.sub(r"[^a-z0-9-]+", "-", args.slug.lower()).strip("-")
    name = f"{dt.date.today().isoformat()}-{slug}"
    folder = AGENTS / "runs" / name
    if folder.exists():
        sys.exit(f"{folder} exists")
    (folder / "prompts").mkdir(parents=True)
    (folder / "reports").mkdir()
    for template in ("feature.md", "context.md", "plan.md", "plan.json"):
        text = (TEMPLATES / template).read_text().replace("{{RUN}}", name).replace("{{SLUG}}", slug)
        (folder / template).write_text(text)
    print(f"Run folder: {folder}")
    print("Fill in order: feature.md (intake) -> context.md (recon) -> plan.json + plan.md -> "
          f"orchestrate.py check {name}")
    return 0


# ---------------------------------------------------------------- deadline mode

PRIORITY_ORDER = {"nice": 0, "should": 1, "must": 2}


def parse_duration_minutes(text: str) -> int:
    match = re.fullmatch(r"\+?\s*(\d+(?:\.\d+)?)\s*([hm]?)\s*", text or "")
    if not match:
        sys.exit(f"duration like 4h, 90m or 1.5h, got {text!r}")
    value, unit = float(match.group(1)), match.group(2) or "h"
    return int(value * (60 if unit == "h" else 1))


def parse_at(text: str, now: dt.datetime) -> dt.datetime:
    if re.fullmatch(r"\d{1,2}:\d{2}", text):
        hour, minute = (int(x) for x in text.split(":"))
        when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        return when if when > now else when + dt.timedelta(days=1)
    try:
        return dt.datetime.fromisoformat(text)
    except ValueError:
        sys.exit(f"--at takes HH:MM or an ISO date-time, got {text!r}")


def clock(when: dt.datetime) -> str:
    return when.strftime("%H:%M") if when.date() == dt.date.today() else when.strftime("%a %H:%M")


def deadline_lines(plan: dict, state: dict, timers: dict[str, dict]) -> list[str]:
    """Where the run stands against its deadline, and what to cut. Empty without a deadline."""
    if not plan.get("deadline"):
        return []
    now = dt.datetime.now()
    started = dt.datetime.fromisoformat(plan.get("started") or now.isoformat())
    deadline = dt.datetime.fromisoformat(plan["deadline"])
    total = max((deadline - started).total_seconds(), 60)
    freeze = started + dt.timedelta(seconds=total * float(plan.get("freeze_at", 0.75)))
    used = (now - started).total_seconds()
    lines = [f"Deadline {clock(deadline)} · {max(0, (deadline - now).total_seconds()) / 60:.0f} min left "
             f"({min(used / total, 9.99):.0%} used) · feature freeze {clock(freeze)}"]
    remaining: dict[int, int] = {}
    open_streams = []
    for stream in plan.get("streams", []):
        status = state["streams"].get(stream["id"], {}).get("status", "pending")
        if status in ("done", "merged", "dropped"):
            continue
        budget = int(stream.get("budget_minutes", 45))
        timer = timers.get(stream["id"])
        if status == "running" and timer:
            budget = max(5, budget - int((time.time() - timer["started"]) / 60))
        wave = stream.get("wave", 0)
        remaining[wave] = max(remaining.get(wave, 0), budget)
        open_streams.append(stream)
    critical = sum(remaining.values()) + 15 * len(remaining) + 20      # merge/review per wave + wrap-up
    to_freeze = (freeze - now).total_seconds() / 60
    cuttable = sorted((s for s in open_streams if s.get("priority", "must") != "must"),
                      key=lambda s: (PRIORITY_ORDER.get(s.get("priority", "must"), 2), -s.get("wave", 0)))
    if now >= deadline:
        lines.append("PAST DEADLINE: stop feature work; wrap up what is merged (references/wrapup.md).")
    elif now >= freeze:
        lines.append("FEATURE FREEZE: only fixes, tests and wrap-up from here. Don't dispatch new feature streams.")
        if open_streams:
            lines.append("  Defer: " + ", ".join(f"{s['id']} ({s.get('priority', 'must')})" for s in open_streams))
    elif critical > to_freeze:
        lines.append(f"BEHIND: ~{critical} min of work on the critical path vs {to_freeze:.0f} min to the freeze.")
        if cuttable:
            lines.append("  Cut first: " + ", ".join(f"{s['id']} ({s.get('priority')}, {s.get('budget_minutes')}m)"
                                                    for s in cuttable))
        if not cuttable or critical - sum(int(s.get("budget_minutes", 0)) for s in cuttable) > to_freeze:
            lines.append("  Must-haves are at risk: tell the user now and agree what to drop or stub.")
    else:
        lines.append(f"On track: ~{critical} min of work on the critical path, {to_freeze:.0f} min to the freeze.")
    return lines


def cmd_deadline(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    plan = plan_of(folder)
    if args.clear:
        for key in ("deadline", "started", "freeze_at"):
            plan.pop(key, None)
        save_json(folder / "plan.json", plan)
        print("Deadline mode off.")
        return 0
    now = dt.datetime.now().replace(second=0, microsecond=0)
    if args.in_:
        deadline = now + dt.timedelta(minutes=parse_duration_minutes(args.in_))
    elif args.at:
        deadline = parse_at(args.at, now)
    else:
        sys.exit("Give --in 4h or --at 18:00 (or --clear).")
    plan.setdefault("started", now.isoformat(timespec="minutes"))
    plan["deadline"] = deadline.isoformat(timespec="minutes")
    plan["freeze_at"] = args.freeze if args.freeze is not None else plan.get("freeze_at", 0.75)
    save_json(folder / "plan.json", plan)
    for line in deadline_lines(plan, state_of(folder, plan), timers_for(folder.name)):
        print(line)
    print("Give streams a priority (must/should/nice) in plan.json so status can propose cuts.")
    return 0


# ---------------------------------------------------------------- check / size

def validate(plan: dict) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    streams = plan.get("streams", [])
    ids = [s.get("id") for s in streams]
    if not streams:
        errors.append("plan has no streams")
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        errors.append(f"duplicate stream ids: {', '.join(sorted(duplicates))}")
    by_id = {s.get("id"): s for s in streams}
    files = git("ls-files").splitlines()
    for stream in streams:
        sid = stream.get("id", "?")
        for key in ("goal", "owns", "wave", "budget_minutes", "criteria"):
            if key not in stream or stream[key] in ("", [], None):
                errors.append(f"{sid}: missing '{key}'")
        budget = stream.get("budget_minutes", 0) or 0
        if budget > 120:
            errors.append(f"{sid}: budget {budget} min > 120 - split the stream")
        elif budget > 90:
            warnings.append(f"{sid}: budget {budget} min > 90 - consider splitting")
        for dep in stream.get("depends_on", []):
            if dep not in by_id:
                errors.append(f"{sid}: depends on unknown stream '{dep}'")
            elif by_id[dep].get("wave", 0) >= stream.get("wave", 0):
                errors.append(f"{sid}: depends on '{dep}' which is not in an earlier wave")
        if not stream.get("mirror"):
            warnings.append(f"{sid}: no 'mirror' (an existing file to copy the approach from) - expect approach churn")
        if not stream.get("verify"):
            warnings.append(f"{sid}: no 'verify' commands - say how the agent proves it works")
    waves: dict[int, list[dict]] = {}
    for stream in streams:
        waves.setdefault(stream.get("wave", 0), []).append(stream)
    max_parallel = plan.get("max_parallel") or config().get("orchestrator", {}).get("max_parallel", 3)
    hot = re.compile(r"AppContainer|CompositionRoot|Router|Route\.swift|AppRoot|Package\.swift|\.pbxproj|Info\.plist|Localizable")
    for wave, members in sorted(waves.items()):
        if len(members) > max_parallel:
            warnings.append(f"wave {wave}: {len(members)} streams > max_parallel {max_parallel}; the rest will queue")
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                for pa in a.get("owns", []):
                    for pb in b.get("owns", []):
                        if patterns_overlap(pa, pb, files):
                            errors.append(f"wave {wave}: '{a['id']}' and '{b['id']}' both own {pa} / {pb}")
        hot_owners = [(s["id"], p) for s in members for p in s.get("owns", []) if hot.search(p)]
        if len(members) > 1 and hot_owners:
            warnings.append(f"wave {wave}: shared wiring files owned in a parallel wave: "
                            + ", ".join(f"{i}:{p}" for i, p in hot_owners)
                            + " - other streams must not touch them (list them as out of scope)")
    criteria = plan.get("criteria", {})
    covered = {c for s in streams for c in s.get("criteria", [])}
    for key in criteria:
        if key not in covered:
            errors.append(f"criterion {key} is not covered by any stream")
    for key in covered - set(criteria):
        errors.append(f"unknown criterion '{key}' referenced by a stream")
    return errors, warnings


def cmd_check(args: argparse.Namespace) -> int:
    plan = plan_of(run_dir(args.run))
    errors, warnings = validate(plan)
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    print(f"{len(plan.get('streams', []))} streams, {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def cmd_size(args: argparse.Namespace) -> int:
    plan = plan_of(run_dir(args.run))
    streams = plan.get("streams", [])
    total = sum(s.get("budget_minutes", 0) for s in streams)
    waves: dict[int, list[dict]] = {}
    for stream in streams:
        waves.setdefault(stream.get("wave", 0), []).append(stream)
    max_parallel = plan.get("max_parallel") or config().get("orchestrator", {}).get("max_parallel", 3)
    widest = max((len(m) for m in waves.values()), default=0)
    critical = sum(max(s.get("budget_minutes", 0) for s in m) for m in waves.values())
    agents = min(widest, max_parallel)
    tier = "S" if total <= 60 else "M" if total <= 180 else "L" if total <= 480 else "XL"
    print(f"Total work {total} min in {len(streams)} streams over {len(waves)} wave(s) -> feature tier {tier}")
    print(f"Wall clock (critical path, ignoring review/merge): ~{critical} min with {agents} parallel agent(s)")
    if tier == "S" or (len(streams) == 1):
        print("Recommendation: no fan-out. One implementer (or this session) in the current checkout, then ios-review-loop.")
    else:
        for wave, members in sorted(waves.items()):
            worktree = "worktrees" if len(members) > 1 else "current checkout (or one worktree)"
            print(f"  wave {wave}: {len(members)} stream(s) in {worktree}: "
                  + ", ".join(f"{s['id']} ({s.get('budget_minutes')}m)" for s in members))
        print(f"Review: each stream runs its own loop; then 1 integration loop on the merged branch "
              f"({'2' if tier in ('L', 'XL') else '1'} max).")
    if tier == "XL":
        print("XL: split into milestones (separate runs and PRs) of <= 1 day each.")
    for line in deadline_lines(plan, state_of(run_dir(args.run), plan), timers_for(run_dir(args.run).name)):
        print(line)
    small = [s["id"] for s in streams if s.get("budget_minutes", 0) < 20 and len(waves.get(s.get('wave', 0), [])) > 1]
    if small:
        print(f"Note: {', '.join(small)} < 20 min in a parallel wave - a cold worktree build may cost more than it saves; "
              "merge it into a neighbour or run it in the current checkout.")
    return 0


# ---------------------------------------------------------------- prompts

def phase_budgets(total: int) -> dict[str, int]:
    budgets = {name: max(3, round(total * share)) for name, share in PHASE_SPLIT.items()}
    return budgets


def learnings_excerpt(limit: int = 4000) -> str:
    path = AGENTS / "learnings.md"
    if not path.exists():
        return "(none yet)"
    text = re.sub(r"<!--.*?-->", "", path.read_text(), flags=re.S)
    text = re.split(r"^## Candidates", text, maxsplit=1, flags=re.M)[0]   # uncurated candidates stay out of prompts
    first = re.search(r"^## ", text, flags=re.M)
    text = text[first.start():] if first else text
    if not re.search(r"^\s*[-*] \S", text, flags=re.M):
        return "(none yet)"
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text[:limit]


def commands_block(cfg: dict, stream: dict) -> str:
    commands = cfg.get("commands", {})
    lines = []
    for key, label in (("build", "Build"), ("test", "Test"), ("lint", "Lint"), ("format", "Format")):
        if commands.get(key):
            lines.append(f"- {label}: `{commands[key]}`")
    for command in stream.get("verify", []):
        lines.append(f"- Verify this stream: `{command}`")
    gate = SKILLS_ROOT / "ios-review-loop" / "scripts" / "gate.py"
    lines.append(f"- Gate (format+lint+build+test): `python3 {gate} --fix && python3 {gate}`")
    return "\n".join(lines)


def render(template: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    return template


def cmd_prompts(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    plan = plan_of(folder)
    cfg = config()
    errors, _ = validate(plan)
    if errors and not args.force:
        print("Plan has errors; fix them first (orchestrate.py check) or pass --force.")
        return 1
    base = args.base or git("rev-parse", "HEAD")
    branch_now = git("branch", "--show-current")
    streams = [s for s in plan["streams"] if s.get("wave", 0) == args.wave
               and (not args.stream or s["id"] in args.stream)]
    if not streams:
        sys.exit(f"No streams in wave {args.wave}" + (f" matching {', '.join(args.stream)}" if args.stream else ""))
    template = (TEMPLATES / "implementer-prompt.md").read_text()
    snippet_path = SKILLS_ROOT / "ios-time-guard" / "templates" / "prompt-snippet.md"
    snippet = snippet_path.read_text() if snippet_path.exists() else "Budget: {{BUDGET}}."
    criteria = plan.get("criteria", {})
    review_loops = SKILLS_ROOT / "ios-review-loop" / "scripts"
    state = state_of(folder, plan)
    for stream in streams:
        sid = stream["id"]
        budget = int(stream.get("budget_minutes", 45))
        phases = phase_budgets(budget)
        others = [p for s in plan["streams"] if s["id"] != sid for p in s.get("owns", [])]
        dispatch = state["streams"][sid]["dispatches"] + 1
        values = {
            "RUN": folder.name, "STREAM": sid, "FEATURE": plan.get("feature", ""), "GOAL": stream.get("goal", ""),
            "BASE_SHA": base, "BASE_BRANCH": branch_now or plan.get("feature_branch", ""),
            "BRANCH": f"agent/{folder.name}/{sid}",
            "OWNS": "\n".join(f"- `{p}`" for p in stream.get("owns", [])) or "- (none)",
            "READS": "\n".join(f"- `{p}`" for p in stream.get("reads", [])) or "- (only what the context pack names)",
            "OUT_OF_SCOPE": "\n".join(f"- `{p}`" for p in others[:30]) or "- (none)",
            "EXTRA_OUT_OF_SCOPE": "\n".join(f"- {x}" for x in stream.get("out_of_scope", [])),
            "CRITERIA": "\n".join(f"- **{c}**: {criteria.get(c, '?')}" for c in stream.get("criteria", [])),
            "MIRROR": stream.get("mirror") or "(no reference given - follow ARCHITECTURE.md conventions)",
            "APPROACH": stream.get("approach", "").strip() or "(see goal; follow the mirror file's structure)",
            "NOTES": stream.get("notes", "").strip() or "(none)",
            "CONTEXT_PATH": str(folder / "context.md"),
            "FEATURE_PATH": str(folder / "feature.md"),
            "LEARNINGS": learnings_excerpt(),
            "COMMANDS": commands_block(cfg, stream),
            "REVIEW_LOOPS": str(stream.get("review_loops", 1 if stream.get("size") == "S" else 2)),
            "REVIEW_SCRIPTS": str(review_loops),
            "REVIEW_DIR": str(folder / "review" / sid),
            "REPORT_PATH": str(folder / "reports" / f"{sid}.md"),
            "DISPATCH": str(dispatch),
            "CONTINUATION": stream.get("continuation", "").strip(),
        }
        time_values = {
            "BUDGET": f"{budget}m", "TIMEGUARD": str(timeguard()), "AGENT": sid, "TASK": stream.get("goal", "")[:80].replace('"', "'"),
            "RUN": folder.name, "RECON": f"{phases['recon']}m", "IMPLEMENT": f"{phases['implement']}m",
            "VERIFY": f"{phases['verify']}m", "REVIEW": f"{phases['review']}m",
        }
        values["TIME_SNIPPET"] = render(snippet, time_values).replace("## Time budget", "", 1).strip()
        if plan.get("deadline"):
            started = dt.datetime.fromisoformat(plan.get("started") or plan["deadline"])
            deadline = dt.datetime.fromisoformat(plan["deadline"])
            freeze = started + (deadline - started) * float(plan.get("freeze_at", 0.75))
            values["TIME_SNIPPET"] += (
                f"\n\n**Run deadline {clock(deadline)}, feature freeze {clock(freeze)}.** This stream is "
                f"`{stream.get('priority', 'must')}`. If it isn't done by the freeze, stop at a working, committed "
                "state, stub what's missing behind a clear TODO with the AC id, and report. Working beats complete."
            )
        text = render(template, values)
        if not values["CONTINUATION"]:
            text = re.sub(r"\n## Continuation\n.*?(?=\n## )", "\n", text, flags=re.S)
        suffix = "" if dispatch == 1 else f".v{dispatch}"
        out = folder / "prompts" / f"{sid}{suffix}.md"
        out.write_text(text)
        print(f"Wrote {out.relative_to(ROOT)} ({len(text)} chars, budget {budget}m, base {base[:10]})")
    print("Read each prompt once and improve it (context pack, approach, gotchas) before dispatching. "
          f"Then: orchestrate.py lint-prompts {folder.name}")
    return 0


def cmd_lint_prompts(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    problems = 0
    for prompt in sorted((folder / "prompts").glob("*.md")):
        text = prompt.read_text()
        issues = []
        leftovers = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", text)))
        if leftovers:
            issues.append(f"unfilled placeholders {', '.join(leftovers)}")
        for section in REQUIRED_SECTIONS:
            if section not in text:
                issues.append(f"missing section '{section}'")
        if "timeguard.py start" not in text:
            issues.append("no time-guard start command")
        if re.search(r"## Context pack\s*\n\s*(?:- )?\(", text) and "context.md" not in text:
            issues.append("context pack is empty")
        if len(text) > 20000:
            issues.append(f"{len(text)} chars - long prompts get skimmed; move detail into context.md")
        if "TODO" in text or "<fill" in text.lower():
            issues.append("contains TODO / <fill> markers")
        problems += len(issues)
        print(f"{'ok  ' if not issues else 'FIX '} {prompt.name}" + ("" if not issues else ": " + "; ".join(issues)))
    context = (folder / "context.md").read_text() if (folder / "context.md").exists() else ""
    if "<fill" in context.lower() or len(context.strip()) < 200:
        print("FIX  context.md looks unfinished - every agent depends on it")
        problems += 1
    return 1 if problems else 0


# ---------------------------------------------------------------- state

def cmd_mark(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    plan = plan_of(folder)
    state = state_of(folder, plan)
    if args.stream not in state["streams"]:
        sys.exit(f"Unknown stream {args.stream}")
    entry = state["streams"][args.stream]
    if args.status == "running" and entry["status"] != "running":
        entry["dispatches"] += 1
    entry["status"] = args.status
    for key in ("branch", "worktree"):
        if getattr(args, key):
            entry[key] = getattr(args, key)
    if args.report:
        entry["reports"].append(args.report)
    entry["updated"] = dt.datetime.now().isoformat(timespec="seconds")
    save_json(folder / "state.json", state)
    print(f"{args.stream}: {entry['status']} (dispatch {entry['dispatches']})"
          + (f" branch {entry['branch']}" if entry["branch"] else ""))
    return 0


def minutes(seconds: float) -> str:
    return f"{seconds / 60:.0f}m"


def cmd_status(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    plan = plan_of(folder)
    state = state_of(folder, plan)
    timers = timers_for(folder.name)
    import time as _time
    print(f"Run {folder.name}: {plan.get('feature', '')}")
    for line in deadline_lines(plan, state, timers):
        print(line)
    for stream in sorted(plan["streams"], key=lambda s: (s.get("wave", 0), s["id"])):
        sid = stream["id"]
        entry = state["streams"][sid]
        timer = timers.get(sid)
        time_text = "-"
        if timer:
            end = timer.get("ended") or _time.time()
            used = end - timer["started"]
            total = timer["budget_s"] + sum(e["seconds"] for e in timer.get("extensions", []))
            quiet = _time.time() - timer.get("last_event", timer["started"])
            time_text = f"{minutes(used)}/{minutes(total)} {timer['status']}" + (
                f" (quiet {minutes(quiet)})" if not timer.get("ended") and quiet > 600 else "")
        print(f"  w{stream.get('wave', 0)} {sid:18} {entry['status']:8} time {time_text:28} "
              f"dispatch {entry['dispatches']} {entry['branch'] or ''}")
    pending = [s for s in plan["streams"] if state["streams"][s["id"]]["status"] == "pending"]
    if pending:
        wave = min(s.get("wave", 0) for s in pending)
        blockers = [s["id"] for s in plan["streams"] if s.get("wave", 0) < wave
                    and state["streams"][s["id"]]["status"] not in ("merged", "dropped")]
        if blockers:
            print(f"Next: merge {', '.join(blockers)} (orchestrate.py merge), then dispatch wave {wave}")
        else:
            print(f"Next: orchestrate.py prompts {folder.name} --wave {wave}, then dispatch")
    elif all(e["status"] in ("merged", "dropped") for e in state["streams"].values()):
        print("Next: integration review loop (ios-review-loop), then orchestrate.py report")
    return 0


# ---------------------------------------------------------------- merge / report / cleanup

def cmd_merge(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    plan = plan_of(folder)
    state = state_of(folder, plan)
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("Working tree has uncommitted changes; commit or stash them before merging.")
    merged_any = False
    for stream in sorted(plan["streams"], key=lambda s: (s.get("wave", 0), plan["streams"].index(s))):
        sid = stream["id"]
        entry = state["streams"][sid]
        branch = entry.get("branch") or f"agent/{folder.name}/{sid}"
        if entry["status"] not in ("done", "overrun", "merged"):
            continue
        if not git("rev-parse", "--verify", "--quiet", branch):
            print(f"skip  {sid}: branch {branch} not found (set it with orchestrate.py mark --branch)")
            continue
        if subprocess.run(["git", "merge-base", "--is-ancestor", branch, "HEAD"]).returncode == 0:
            if entry["status"] != "merged":
                entry["status"] = "merged"
            print(f"ok    {sid}: already merged")
            continue
        ahead = git("rev-list", "--count", f"HEAD..{branch}")
        if args.dry_run:
            print(f"would merge {sid}: {branch} ({ahead} commit(s))")
            continue
        result = subprocess.run(["git", "merge", "--no-ff", "--no-edit", "-m",
                                 f"Merge {sid} ({folder.name})", branch], capture_output=True, text=True)
        if result.returncode != 0:
            conflicts = git("diff", "--name-only", "--diff-filter=U")
            print(f"CONFLICT merging {sid} ({branch}):\n  " + conflicts.replace("\n", "\n  "))
            print("Resolve (keep both streams' intent), `git add` + `git commit`, then run merge again.")
            save_json(folder / "state.json", state)
            return 2
        entry["status"] = "merged"
        merged_any = True
        print(f"merged {sid}: {branch} ({ahead} commit(s))")
    save_json(folder / "state.json", state)
    if merged_any:
        print("Now run the gate and the integration review loop on this branch.")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    plan = plan_of(folder)
    state = state_of(folder, plan)
    timers = timers_for(folder.name)
    lines = [f"# {plan.get('feature', folder.name)}", "", f"Run `{folder.name}` · {dt.date.today().isoformat()}", "",
             "| Stream | Wave | Status | Time used / budget | Dispatches | Branch |", "|---|---|---|---|---|---|"]
    total_used = total_budget = 0.0
    for stream in sorted(plan["streams"], key=lambda s: (s.get("wave", 0), s["id"])):
        sid = stream["id"]
        entry = state["streams"][sid]
        timer = timers.get(sid)
        used_text = "-"
        if timer:
            used = (timer.get("ended") or timer.get("last_event") or timer["started"]) - timer["started"]
            budget = timer["budget_s"] + sum(e["seconds"] for e in timer.get("extensions", []))
            total_used += used
            total_budget += budget
            used_text = f"{minutes(used)} / {minutes(budget)}"
        lines.append(f"| {sid} | {stream.get('wave', 0)} | {entry['status']} | {used_text} | {entry['dispatches']} | "
                     f"`{entry.get('branch') or '-'}` |")
    if total_budget:
        lines += ["", f"Agent time: {minutes(total_used)} of {minutes(total_budget)} budgeted "
                      f"({total_used / total_budget:.0%})."]
    if plan.get("deadline"):
        deadline = dt.datetime.fromisoformat(plan["deadline"])
        late = (dt.datetime.now() - deadline).total_seconds() / 60
        lines.append(f"Deadline {clock(deadline)}: " + (f"finished {-late:.0f} min early." if late <= 0
                                                        else f"finished {late:.0f} min late."))
    criteria = plan.get("criteria", {})
    if criteria:
        lines += ["", "## Acceptance criteria", ""]
        lines += [f"- [ ] **{k}** {v}" for k, v in criteria.items()]
        lines.append("\n(Tick each one against the merged branch: journey test, scenario or screenshot as evidence.)")
    review_root = folder / "review"
    findings = SKILLS_ROOT / "ios-review-loop" / "scripts" / "findings.py"
    if review_root.exists() and findings.exists():
        for ledger in sorted(review_root.glob("*/ledger.json")):
            summary = subprocess.run([sys.executable, str(findings), "summary", "--dir", str(ledger.parent)],
                                     capture_output=True, text=True).stdout
            lines += ["", f"## Review: {ledger.parent.name}", "", summary.strip()]
    reports = sorted((folder / "reports").glob("*.time.md"))
    if reports:
        lines += ["", "## Overruns", ""]
        lines += [f"- {r.name}" for r in reports]
        lines.append(f"\nDigest: `python3 {timeguard()} digest --run {folder.name}`")
    out = folder / "summary.md"
    out.write_text("\n".join(lines) + "\n")
    print(out.read_text())
    print(f"(written to {out})")
    return 0


def cmd_cleanup(args: argparse.Namespace) -> int:
    folder = run_dir(args.run)
    plan = plan_of(folder)
    state = state_of(folder, plan)
    for sid, entry in state["streams"].items():
        if entry["status"] not in ("merged", "dropped"):
            continue
        worktree = entry.get("worktree") or str(ROOT / ".claude" / "worktrees" / f"{folder.name}-{sid}")
        if Path(worktree).exists():
            result = subprocess.run(["git", "worktree", "remove", worktree], capture_output=True, text=True)
            print(f"{'removed' if result.returncode == 0 else 'kept   '} worktree {worktree}"
                  + ("" if result.returncode == 0 else f" ({result.stderr.strip()})"))
        branch = entry.get("branch") or f"agent/{folder.name}/{sid}"
        if args.branches and entry["status"] == "merged" and git("rev-parse", "--verify", "--quiet", branch):
            result = subprocess.run(["git", "branch", "-d", branch], capture_output=True, text=True)
            print(f"{'deleted' if result.returncode == 0 else 'kept   '} branch {branch}")
    git("worktree", "prune")
    return 0


# ---------------------------------------------------------------- main

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("setup")
    p.add_argument("--shared", action="store_true", help="time-guard hooks in .claude/settings.json (team-wide)")
    p.set_defaults(func=cmd_setup)
    p = sub.add_parser("new")
    p.add_argument("slug")
    p.set_defaults(func=cmd_new)
    for name, func in (("check", cmd_check), ("size", cmd_size), ("lint-prompts", cmd_lint_prompts),
                       ("status", cmd_status), ("report", cmd_report)):
        p = sub.add_parser(name)
        p.add_argument("run")
        p.set_defaults(func=func)
    p = sub.add_parser("deadline")
    p.add_argument("run")
    p.add_argument("--in", dest="in_", help="time box from now, e.g. 4h or 90m")
    p.add_argument("--at", help="HH:MM today (or tomorrow if past), or an ISO date-time")
    p.add_argument("--freeze", type=float, help="feature freeze as a fraction of the time box (default 0.75)")
    p.add_argument("--clear", action="store_true")
    p.set_defaults(func=cmd_deadline)
    p = sub.add_parser("prompts")
    p.add_argument("run")
    p.add_argument("--wave", type=int, required=True)
    p.add_argument("--stream", action="append", help="only this stream (repeatable), e.g. for a re-dispatch")
    p.add_argument("--base")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_prompts)
    p = sub.add_parser("mark")
    p.add_argument("run")
    p.add_argument("stream")
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--branch")
    p.add_argument("--worktree")
    p.add_argument("--report")
    p.set_defaults(func=cmd_mark)
    p = sub.add_parser("merge")
    p.add_argument("run")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_merge)
    p = sub.add_parser("cleanup")
    p.add_argument("run")
    p.add_argument("--branches", action="store_true")
    p.set_defaults(func=cmd_cleanup)
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
