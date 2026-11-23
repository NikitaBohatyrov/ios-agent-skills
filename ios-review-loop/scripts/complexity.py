#!/usr/bin/env python3
"""Size a change for review: tier, number of review loops, areas, whether to split reviewers.

  complexity.py [--base REF] [--json] [--include-uncommitted/--committed-only]

Reads `git diff` against the merge base with REF (default: origin/HEAD, main, master, develop),
plus uncommitted and untracked files. Groups files into areas (Features/<X>, Packages/<P>/<Target>,
Modules/<X>, top-level layers), scans added lines for risk (concurrency, persistence, security,
navigation, project config), and recommends:

  tier   S | M | L | XL
  loops  review loops to run (S 1, M 2, L 3, XL 3 per area + 1 integration)
  split  parallel reviewers per area, and which areas
  focus  which checklists/skills each area needs

Area rules can be overridden in .agents/config.json: {"review": {"areas": {"glob": "Area name"}}}.
Standard library only, Python 3.9+.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

RISKS = {
    "concurrency": (r"\bactor\b|Task\s*\{|Task\.detached|@Sendable|\bnonisolated\b|async let|withTaskGroup|"
                    r"withThrowingTaskGroup|MainActor\.run|DispatchQueue|@unchecked Sendable|AsyncStream|Mutex|NSLock"),
    "persistence": r"@Model\b|ModelContainer|ModelContext|NSManagedObject|NSPersistentContainer|VersionedSchema|SchemaMigrationPlan|FileManager",
    "security": r"SecItem|kSecClass|Keychain|password|accessToken|refreshToken|apiKey|LAContext|CryptoKit",
    "networking": r"URLSession|URLRequest|WebSocket|\.httpMethod",
    "navigation": r"NavigationStack|navigationDestination|NavigationPath|\bRouter\b|DeepLink|onOpenURL|\.sheet\(|fullScreenCover",
    "swiftui": r"some View|@State\b|@Binding\b|@Bindable\b|@Environment\b|\.task\s*\{|LazyVStack|ForEach",
    "public-api": r"^\s*public\s+(?:func|var|let|struct|class|enum|protocol|init)",
    "localization": r"String\(localized:|LocalizedStringKey|L10n\.|\.xcstrings",
}
HIGH_RISK = {"concurrency", "persistence", "security"}
CONFIG_FILES = re.compile(r"\.pbxproj$|Package\.swift$|Package\.resolved$|Info\.plist$|\.entitlements$|\.xcconfig$|\.xcscheme$")
TEST_PATH = re.compile(r"(^|/)(Tests?|.*Tests)/|Tests?\.swift$|Spec\.swift$")
FOCUS = {
    "concurrency": "swift-concurrency-pro (isolation, Sendable, cancellation, reentrancy)",
    "swiftui": "swiftui-pro (data flow, identity, performance, accessibility)",
    "navigation": "ios-architecture navigation (routes in coordinators/flows, deep links)",
    "persistence": "migrations, threading of contexts, data loss on upgrade",
    "security": "secrets in code/logs, Keychain access, token lifetime",
    "networking": "error mapping to DomainError, cancellation, retries, no network in tests",
    "public-api": "API surface of packages: naming, access levels, breaking changes",
    "localization": "ios-localization (keys, comments, no concatenation, formatting)",
    "tests": "swift-testing-pro (behaviour over implementation, no sleeps, determinism)",
    "config": "project/package settings: targets, signing, entitlements, deployment target",
}
TIER_LOOPS = {"S": 1, "M": 2, "L": 3, "XL": 3}


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    return result.stdout if result.returncode == 0 else ""


def default_base() -> str:
    for ref in ("origin/HEAD", "origin/main", "origin/master", "origin/develop", "main", "master", "develop"):
        if git("rev-parse", "--verify", "--quiet", ref).strip():
            return ref
    return "HEAD"


def load_area_overrides() -> dict:
    root = Path(git("rev-parse", "--show-toplevel").strip() or ".")
    config = root / ".agents" / "config.json"
    if config.exists():
        try:
            return json.loads(config.read_text()).get("review", {}).get("areas", {})
        except ValueError:
            return {}
    return {}


def area_of(path: str, overrides: dict) -> str:
    for pattern, name in overrides.items():
        if fnmatch.fnmatch(path, pattern):
            return name
    if CONFIG_FILES.search(path):
        return "Project config"
    parts = path.split("/")
    for marker in ("Features", "Feature", "Modules", "Screens", "Scenes"):
        if marker in parts:
            index = parts.index(marker)
            if index + 1 < len(parts) - 1:
                return f"{marker}/{parts[index + 1]}"
    if "Packages" in parts:
        index = parts.index("Packages")
        rest = parts[index + 1:]
        if len(rest) >= 3 and rest[1] in ("Sources", "Tests"):
            target = rest[2].replace("Tests", "") or rest[2]
            return f"Packages/{rest[0]}/{target}"
        if rest:
            return f"Packages/{rest[0]}"
    for layer in ("Domain", "Data", "App", "Core", "DesignSystem", "PreviewSupport", "Resources", "Navigation"):
        if layer in parts[:-1]:
            return layer
    return parts[0] if len(parts) > 1 else "(root)"


def collect(base: str, include_uncommitted: bool) -> tuple[dict[str, list[int]], str]:
    merge_base = git("merge-base", base, "HEAD").strip() or base
    files: dict[str, list[int]] = {}

    def add_numstat(text: str) -> None:
        for line in text.splitlines():
            parts = line.split("\t")
            if len(parts) != 3:
                continue
            added, deleted, path = parts
            if " => " in path:  # rename: {old => new}
                path = re.sub(r"\{[^}]* => ([^}]*)\}", r"\1", path).replace("//", "/")
            counts = files.setdefault(path, [0, 0])
            counts[0] += int(added) if added.isdigit() else 0
            counts[1] += int(deleted) if deleted.isdigit() else 0

    add_numstat(git("diff", "--numstat", f"{merge_base}...HEAD") if merge_base != "HEAD" else "")
    patch = git("diff", "-U0", f"{merge_base}...HEAD") if merge_base != "HEAD" else ""
    if include_uncommitted:
        add_numstat(git("diff", "--numstat", "HEAD"))
        patch += git("diff", "-U0", "HEAD")
        for path in git("ls-files", "--others", "--exclude-standard").splitlines():
            try:
                lines = Path(path).read_text(errors="replace").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            files.setdefault(path, [0, 0])[0] += len(lines)
            patch += f"\n+++ b/{path}\n" + "\n".join("+" + l for l in lines)
    return files, patch


def scan_risks(patch: str) -> dict[str, dict[str, int]]:
    """{area-independent file: {risk: count}} from added lines only."""
    found: dict[str, dict[str, int]] = {}
    current = None
    compiled = {name: re.compile(pattern) for name, pattern in RISKS.items()}
    for line in patch.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
            continue
        if current and line.startswith("+") and not line.startswith("+++"):
            for name, regex in compiled.items():
                if regex.search(line):
                    found.setdefault(current, {}).setdefault(name, 0)
                    found[current][name] += 1
    return found


def analyse(base: str, include_uncommitted: bool) -> dict:
    files, patch = collect(base, include_uncommitted)
    files = {p: c for p, c in files.items() if not p.startswith(".agents/") and not p.endswith(".md")}
    risks_by_file = scan_risks(patch)
    overrides = load_area_overrides()
    areas: dict[str, dict] = {}
    for path, (added, deleted) in sorted(files.items()):
        name = area_of(path, overrides)
        area = areas.setdefault(name, {"files": [], "loc": 0, "test_loc": 0, "risks": {}})
        area["files"].append(path)
        if TEST_PATH.search(path):
            area["test_loc"] += added + deleted
        else:
            area["loc"] += added + deleted
        for risk, count in risks_by_file.get(path, {}).items():
            area["risks"][risk] = area["risks"].get(risk, 0) + count
        if CONFIG_FILES.search(path):
            area["risks"]["config"] = area["risks"].get("config", 0) + 1

    loc = sum(a["loc"] for a in areas.values())
    test_loc = sum(a["test_loc"] for a in areas.values())
    weighted = loc + test_loc // 2
    substantial = [n for n, a in areas.items() if a["loc"] + a["test_loc"] // 2 >= 80]
    all_risks = sorted({r for a in areas.values() for r in a["risks"]})
    high = sorted(HIGH_RISK & set(all_risks))

    if weighted <= 150 and len(areas) <= 1:
        tier = "S"
    elif weighted <= 600 and len(substantial) <= 2:
        tier = "M"
    elif weighted <= 1500 and len(substantial) <= 4:
        tier = "L"
    else:
        tier = "XL"
    # Risky code gets more scrutiny: S with any high risk becomes M; M with two kinds becomes L.
    if high and tier == "S":
        tier = "M"
    elif len(high) >= 2 and tier == "M":
        tier = "L"
    loops = TIER_LOOPS[tier]
    split = tier == "XL" or len(substantial) >= 3
    reviewers = min(4, max(1, len(substantial))) if split else 1

    for name, area in areas.items():
        focus = [FOCUS[r] for r in sorted(area["risks"]) if r in FOCUS]
        if area["test_loc"]:
            focus.append(FOCUS["tests"])
        area["focus"] = focus

    return {
        "base": base,
        "merge_base": (git("merge-base", base, "HEAD").strip() or base)[:12],
        "files": len(files),
        "loc": loc,
        "test_loc": test_loc,
        "areas": areas,
        "substantial_areas": substantial,
        "risks": all_risks,
        "high_risk": high,
        "tier": tier,
        "loops": loops,
        "integration_loop": split,
        "split": split,
        "reviewers": reviewers,
        "tests_missing": loc > 100 and test_loc == 0,
    }


def print_human(result: dict) -> None:
    print(f"Tier {result['tier']} · {result['files']} files · {result['loc']} LOC (+{result['test_loc']} test LOC) · "
          f"base {result['base']} @ {result['merge_base']}")
    print(f"Review: {result['loops']} loop(s)" + (" per area + 1 integration loop" if result["integration_loop"] else "")
          + f" · reviewers in parallel: {result['reviewers']}" + (" (split by area)" if result["split"] else ""))
    if result["high_risk"]:
        print(f"High risk: {', '.join(result['high_risk'])} - reviewer must check these first")
    if result["tests_missing"]:
        print("No test changes for >100 LOC of code: expect a 'missing tests' finding")
    print()
    for name, area in sorted(result["areas"].items(), key=lambda kv: -(kv[1]["loc"] + kv[1]["test_loc"])):
        mark = "*" if name in result["substantial_areas"] else " "
        print(f"{mark} {name}: {len(area['files'])} files, {area['loc']} LOC, {area['test_loc']} test LOC"
              + (f" · risks: {', '.join(sorted(area['risks']))}" if area["risks"] else ""))
        for focus in area["focus"]:
            print(f"    focus: {focus}")
    print("\n* = substantial area (gets its own reviewer when split)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--committed-only", action="store_true", help="ignore uncommitted and untracked files")
    args = parser.parse_args()
    if not git("rev-parse", "--show-toplevel").strip():
        print("Not a git repository.", file=sys.stderr)
        return 2
    result = analyse(args.base or default_base(), include_uncommitted=not args.committed_only)
    if args.json:
        print(json.dumps(result, indent=1, sort_keys=True))
    else:
        print_human(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
