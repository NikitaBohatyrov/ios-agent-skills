#!/usr/bin/env python3
"""Mechanical gate before (and after) every review loop: format -> lint -> build -> test.

  gate.py detect                        show what would run and why
  gate.py [--fix] [--steps format,lint,build,test,extra] [--all-files] [--base REF] [--json]

--fix     apply formatter and `swiftlint --fix` first (then lint what is left)
default   format in check mode, lint changed Swift files, build, test

Tools are detected from the repo (.swiftformat, .swift-format, .swiftlint.yml, Package.swift,
scripts/build.sh|test.sh, a headless core package) and can be overridden in .agents/config.json:

  {"commands": {"format": "...", "format_check": "...", "lint": "...", "lint_fix": "...",
                "build": "...", "test": "...", "extra": ["python3 tools/audit.py App"]}}

`{files}` in a command is replaced with the changed Swift files. Logs go to .agents/logs/gate-*.log;
only failures and the lines that matter are printed. Standard library only, Python 3.9+.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else ""


ROOT = Path(git("rev-parse", "--show-toplevel") or ".").resolve()


def config() -> dict:
    path = ROOT / ".agents" / "config.json"
    if path.exists():
        try:
            return json.loads(path.read_text())
        except ValueError:
            print(f"warning: {path} is not valid JSON; using detection only", file=sys.stderr)
    return {}


def default_base() -> str:
    for ref in ("origin/HEAD", "origin/main", "origin/master", "origin/develop", "main", "master", "develop"):
        if git("rev-parse", "--verify", "--quiet", ref):
            return ref
    return "HEAD"


def changed_swift_files(base: str) -> list[str]:
    merge_base = git("merge-base", base, "HEAD") or base
    names = set(git("diff", "--name-only", "--diff-filter=ACMR", f"{merge_base}").splitlines())
    names |= set(git("ls-files", "--others", "--exclude-standard").splitlines())
    return sorted(n for n in names if n.endswith(".swift") and (ROOT / n).exists())


def headless_package() -> Path | None:
    for package in sorted(ROOT.glob("Packages/*/Package.swift")):
        if "app-cli" in package.read_text(errors="replace"):
            return package.parent
    return None


def skills_dir() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def detect(cfg: dict) -> dict[str, dict]:
    """Returns {step: {"cmd": str|None, "fix": str|None, "why": str}}."""
    commands = cfg.get("commands", {})
    plan: dict[str, dict] = {}

    # Format
    if commands.get("format") or commands.get("format_check"):
        plan["format"] = {"cmd": commands.get("format_check"), "fix": commands.get("format"), "why": "config"}
    elif (ROOT / ".swiftformat").exists() and shutil.which("swiftformat"):
        plan["format"] = {"cmd": "swiftformat --lint {files}", "fix": "swiftformat {files}", "why": ".swiftformat"}
    elif (ROOT / ".swift-format").exists() and (shutil.which("swift-format") or shutil.which("swift")):
        tool = "swift-format" if shutil.which("swift-format") else "swift format"
        plan["format"] = {"cmd": f"{tool} lint --strict {{files}}", "fix": f"{tool} format -i {{files}}", "why": ".swift-format"}
    else:
        plan["format"] = {"cmd": None, "fix": None, "why": "no formatter config (.swiftformat / .swift-format)"}

    # Lint
    if commands.get("lint"):
        plan["lint"] = {"cmd": commands["lint"], "fix": commands.get("lint_fix"), "why": "config"}
    elif shutil.which("swiftlint") and any((ROOT / name).exists() for name in (".swiftlint.yml", ".swiftlint.yaml")):
        plan["lint"] = {"cmd": "swiftlint lint --quiet --strict {files}", "fix": "swiftlint --fix --quiet {files}",
                        "why": ".swiftlint.yml"}
    elif shutil.which("swiftlint"):
        plan["lint"] = {"cmd": None, "fix": None,
                        "why": "swiftlint installed but no .swiftlint.yml - not linting (the team hasn't opted in)"}
    else:
        plan["lint"] = {"cmd": None, "fix": None, "why": "no linter configured"}

    headless = headless_package()
    headless_py = skills_dir() / "ios-headless-cli" / "scripts" / "headless.py"

    # Build
    if commands.get("build"):
        plan["build"] = {"cmd": commands["build"], "fix": None, "why": "config"}
    elif (ROOT / "scripts" / "build.sh").exists():
        plan["build"] = {"cmd": "./scripts/build.sh", "fix": None, "why": "scripts/build.sh (ios-sim-verify kit)"}
    elif (ROOT / "Package.swift").exists():
        plan["build"] = {"cmd": "swift build", "fix": None, "why": "Package.swift at root"}
    elif headless:
        plan["build"] = {"cmd": f"swift build --package-path {shlex.quote(str(headless))}", "fix": None,
                         "why": "headless core only - set commands.build for the app"}
    else:
        plan["build"] = {"cmd": None, "fix": None, "why": "set commands.build in .agents/config.json (xcodebuild ...)"}

    # Test
    if commands.get("test"):
        plan["test"] = {"cmd": commands["test"], "fix": None, "why": "config"}
    elif headless and headless_py.exists():
        plan["test"] = {"cmd": f"python3 {shlex.quote(str(headless_py))} test {shlex.quote(str(headless))}", "fix": None,
                        "why": "headless core (fast); add simulator tests via commands.test if needed"}
    elif (ROOT / "scripts" / "test.sh").exists():
        plan["test"] = {"cmd": "./scripts/test.sh", "fix": None, "why": "scripts/test.sh (ios-sim-verify kit)"}
    elif (ROOT / "Package.swift").exists():
        plan["test"] = {"cmd": "swift test", "fix": None, "why": "Package.swift at root"}
    else:
        plan["test"] = {"cmd": None, "fix": None, "why": "set commands.test in .agents/config.json"}

    extra = list(commands.get("extra", []))
    if headless and headless_py.exists() and not any("headless.py check" in e for e in extra):
        sources = headless / "Sources"
        extra.append(f"python3 {shlex.quote(str(headless_py))} check {shlex.quote(str(sources / headless.name))} "
                     f"--introspection {shlex.quote(str(sources / (headless.name + 'Introspection')))}")
    plan["extra"] = {"cmd": extra or None, "fix": None, "why": "config + detected checks" if extra else "none"}
    return plan


KEEP = re.compile(r"error:|warning:|✘|failed|FAILED|Expectation failed|recorded an issue|violation|Test run with|"
                  r"Executed \d+ tests?, with [1-9]|would have been formatted|BUILD SUCCEEDED|TEST SUCCEEDED|PASS|FAIL")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def run_step(name: str, command: str, files: list[str], log_dir: Path) -> tuple[bool, list[str], float]:
    if "{files}" in command:
        if not files:
            return True, ["(no changed Swift files)"], 0.0
        command = command.replace("{files}", " ".join(shlex.quote(f) for f in files))
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / f"gate-{name}.log"
    started = time.time()
    with log.open("w") as handle:
        handle.write(f"$ {command}\n")
        handle.flush()
        code = subprocess.run(command, shell=True, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT).returncode
    seconds = time.time() - started
    prefixes = sorted({str(ROOT) + "/", str(ROOT).replace("/private/", "/", 1) + "/"}, key=len, reverse=True)
    lines, seen = [], set()
    for raw in log.read_text(errors="replace").splitlines()[1:]:
        line = ANSI.sub("", raw).strip()
        if "Command line:" in line or line.startswith("Executed 0 tests"):
            continue
        for prefix in prefixes:
            line = line.replace(prefix, "")
        if KEEP.search(line) and line not in seen:
            seen.add(line)
            lines.append(line)
    rules: dict[str, int] = {}
    for line in lines:
        match = re.search(r"\(([a-z_]+)\)$", line)
        if match:
            rules[match.group(1)] = rules.get(match.group(1), 0) + 1
    shown = lines[:12]
    if len(lines) > len(shown):
        shown.append(f"... +{len(lines) - len(shown)} more")
    if rules and sum(rules.values()) > 5:
        shown.insert(0, "by rule: " + ", ".join(f"{rule} x{n}" for rule, n in sorted(rules.items(), key=lambda kv: -kv[1])))
    return code == 0, shown + [f"(log: {log.relative_to(ROOT)})"], seconds


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", nargs="?", default="run", choices=["run", "detect"])
    parser.add_argument("--fix", action="store_true")
    parser.add_argument("--steps", default="format,lint,build,test,extra")
    parser.add_argument("--all-files", action="store_true", help="lint/format every Swift file, not just changed ones")
    parser.add_argument("--base")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    cfg = config()
    plan = detect(cfg)
    if args.action == "detect":
        for step, entry in plan.items():
            command = entry["cmd"]
            shown = "; ".join(command) if isinstance(command, list) else (command or "skip")
            print(f"{step:7} {shown}")
            if entry.get("fix"):
                print(f"{'':7} fix: {entry['fix']}")
            print(f"{'':7} ({entry['why']})")
        return 0

    base = args.base or cfg.get("review", {}).get("base") or default_base()
    files = (sorted(git("ls-files", "*.swift").splitlines()) if args.all_files else changed_swift_files(base))
    steps = [s.strip() for s in args.steps.split(",") if s.strip()]
    log_dir = ROOT / ".agents" / "logs"
    results = []

    if args.fix:
        for step in ("format", "lint"):
            fix = plan.get(step, {}).get("fix")
            if fix and step in steps:
                ok, lines, seconds = run_step(f"{step}-fix", fix, files, log_dir)
                print(f"fixed   {step} ({seconds:.0f}s)" + ("" if ok else " - fixer reported problems, see log"))

    for step in steps:
        entry = plan.get(step)
        if not entry or not entry["cmd"]:
            results.append({"step": step, "status": "skip", "why": entry["why"] if entry else "unknown step"})
            print(f"skip    {step}: {results[-1]['why']}")
            continue
        commands = entry["cmd"] if isinstance(entry["cmd"], list) else [entry["cmd"]]
        for index, command in enumerate(commands):
            label = step if len(commands) == 1 else f"{step}{index + 1}"
            ok, lines, seconds = run_step(label, command, files, log_dir)
            results.append({"step": label, "status": "pass" if ok else "fail", "seconds": round(seconds), "lines": lines})
            print(f"{'PASS' if ok else 'FAIL':7} {label} ({seconds:.0f}s): {command[:100]}")
            if not ok:
                for line in lines:
                    print(f"        {line}")

    failed = [r for r in results if r["status"] == "fail"]
    print(f"\nGate {'FAILED' if failed else 'passed'}: "
          + ", ".join(f"{r['step']}={r['status']}" for r in results)
          + f" · {len(files)} changed Swift file(s) vs {base}")
    if args.json:
        print(json.dumps({"passed": not failed, "results": results, "files": files}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
