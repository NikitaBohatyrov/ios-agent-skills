#!/usr/bin/env python3
"""Headless app core helpers (inspired by Shopify's Reflex): scaffold, generate introspection nodes, lint, run.

  headless.py init <dest> [--name AppCore]       copy the AppCore package template (never overwrites)
  headless.py node <ViewModel.swift> --out <dir> [--module AppCore] [--screen Name]
                                                  write <VM>+Introspection.swift from `enum Action`
  headless.py check <core sources dir> [--introspection <dir>]
                                                  forbidden imports, iOS-only APIs, view model shape,
                                                  view models without a node
  headless.py test <package dir> [--filter X]    swift test, printing only failures and the summary
  headless.py exec <package dir> [--fixtures N] -- "<cmd>" ...
                                                  build app-cli quietly, then run commands

Standard library only. Exit status 1 when check/test/exec find problems.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "templates" / "AppCore"

FORBIDDEN_IMPORTS = {
    "SwiftUI": "views belong in the app target",
    "UIKit": "platform UI belongs in the app target",
    "AppKit": "platform UI belongs in the app target",
    "WidgetKit": "extension code belongs in its target",
    "ActivityKit": "inject a protocol and implement it in the app",
    "PhotosUI": "inject a protocol and implement it in the app",
    "LocalAuthentication": "inject a protocol (biometrics) and implement it in the app",
    "UserNotifications": "inject a protocol (push) and implement it in the app",
}
IOS_ONLY_SYMBOLS = re.compile(r"\b(UIApplication|UIDevice|UIImage|UIColor|UIScreen|UIViewController|UIView|UIPasteboard)\b")
PLATFORM_CONDITION = re.compile(r"#if\s+os\((iOS|macOS)\)|#if\s+canImport\((UIKit|AppKit)\)")


# ---------------------------------------------------------------- init

def cmd_init(args: argparse.Namespace) -> int:
    dest = Path(args.dest).resolve()
    name = args.name
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", name):
        print(f"--name must be an UpperCamelCase Swift module name, got {name!r}", file=sys.stderr)
        return 2
    written, skipped = [], []
    for src in sorted(TEMPLATE.rglob("*")):
        if src.is_dir() or src.name == ".DS_Store" or ".build" in src.parts:
            continue
        rel = Path(*[part.replace("AppCore", name) for part in src.relative_to(TEMPLATE).parts])
        target = dest / rel
        text = src.read_text(encoding="utf-8")
        if name != "AppCore":
            text = re.sub(r"\bAppCore(Introspection|Fixtures)?\b", lambda m: name + (m.group(1) or ""), text)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            target = target.with_name(target.name + ".new")
            skipped.append(str(target.relative_to(dest)))
        target.write_text(text, encoding="utf-8")
        written.append(str(target.relative_to(dest)))
    print(f"Wrote {len(written)} files to {dest}")
    if skipped:
        print("Existing files kept; template versions written next to them as .new:")
        for path in skipped:
            print(f"  {path}")
    print(f"""
Next:
  swift test --package-path {dest}                      # 5 example journeys, no simulator
  swift run --package-path {dest} app-cli exec "ls" "do onAppear"
  Xcode: File > Add Package Dependencies > Add Local... > {dest}; link product '{name}' to the app target.
  Then move your first feature in (references/adoption.md) and delete the Items/Settings example.""")
    return 0


# ---------------------------------------------------------------- node

CASE_RE = re.compile(r"^\s*case\s+(.+?)\s*(?://.*)?$")


def _find_block(text: str, header: re.Pattern[str]) -> str | None:
    match = header.search(text)
    if not match:
        return None
    start = text.index("{", match.end() - 1)
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:index]
    return None


def _split_top_level(text: str, separator: str = ",") -> list[str]:
    parts, depth, current = [], 0, ""
    for char in text:
        if char in "([<":
            depth += 1
        elif char in ")]>":
            depth -= 1
        if char == separator and depth == 0:
            parts.append(current.strip())
            current = ""
        else:
            current += char
    if current.strip():
        parts.append(current.strip())
    return parts


def parse_actions(source: str) -> list[tuple[str, list[tuple[str, str]]]]:
    """Returns [(caseName, [(label, type)])] from the first `enum Action`."""
    body = _find_block(source, re.compile(r"\benum\s+Action\b[^{]*\{"))
    if body is None:
        return []
    cases = []
    for line in body.splitlines():
        match = CASE_RE.match(line)
        if not match:
            continue
        for item in _split_top_level(match.group(1)):
            name_match = re.match(r"(\w+)\s*(?:\((.*)\))?$", item.strip())
            if not name_match:
                continue
            fields = []
            for position, raw in enumerate(_split_top_level(name_match.group(2) or "")):
                if ":" in raw and not raw.strip().startswith("["):
                    label, type_name = [part.strip() for part in raw.split(":", 1)]
                else:
                    label, type_name = ("value" if position == 0 else f"value{position}"), raw.strip()
                fields.append((label, type_name))
            cases.append((name_match.group(1), fields))
    return cases


EXAMPLES = {
    "String": '"example"', "Int": "1", "Double": "1", "Bool": "true", "Float": "1",
    "URL": 'URL(string: "https://example.com")!', "Date": "Date(timeIntervalSince1970: 0)",
}


def _title(name: str) -> str:
    words = re.sub(r"(?<!^)(?=[A-Z])", " ", name).lower()
    return words[:1].upper() + words[1:]


def cmd_node(args: argparse.Namespace) -> int:
    source_path = Path(args.viewmodel)
    source = source_path.read_text(encoding="utf-8")
    class_match = re.search(r"\b(?:final\s+)?class\s+(\w+)\s*:[^{]*\bHeadlessViewModel\b", source)
    if not class_match:
        print(f"{source_path}: no `class X: HeadlessViewModel` found. Convert the view model first "
              "(references/architecture.md, 'The view model shape').", file=sys.stderr)
        return 1
    view_model = class_match.group(1)
    screen = args.screen or re.sub(r"ViewModel$", "", view_model)
    cases = parse_actions(source)
    if not cases:
        print(f"{source_path}: no `enum Action` cases found.", file=sys.stderr)
        return 1

    inputs, actions, placeholders = [], [], 0
    for case, fields in cases:
        if not fields:
            actions.append(f'            .action("{case}", "{_title(case)}") {{ self.send(.{case}) }},')
            continue
        input_name = f"{screen}{case[:1].upper()}{case[1:]}Input"
        props = "\n".join(f"    public let {label}: {type_name}" for label, type_name in fields)
        params = ", ".join(f"{label}: {type_name}" for label, type_name in fields)
        assigns = "; ".join(f"self.{label} = {label}" for label, _ in fields)
        example_args = []
        for label, type_name in fields:
            value = EXAMPLES.get(type_name.rstrip("?"))
            if value is None:
                placeholders += 1
                value = "<#example " + type_name + "#>"
            example_args.append(f"{label}: {value}")
        inputs.append(
            f"public struct {input_name}: IntrospectionInput {{\n{props}\n"
            f"    public init({params}) {{ {assigns} }}\n"
            f"    public static let example = {input_name}({', '.join(example_args)})\n}}\n"
        )
        call_args = ", ".join(
            f"$0.{label}" if label.startswith("value") else f"{label}: $0.{label}" for label, _ in fields
        )
        actions.append(
            f'            .action("{case}", "{_title(case)}", input: {input_name}.self) {{ self.send(.{case}({call_args})) }},'
        )

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{view_model}+Introspection.swift"
    if target.exists():
        target = target.with_name(target.name + ".new")
    body = (
        f"import {args.module}\nimport Foundation\n\n"
        + "\n".join(inputs)
        + ("\n" if inputs else "")
        + f"extension {view_model}: Introspectable {{\n"
        + "    public var introspection: IntrospectionNode {\n"
        + f'        screenNode("{screen}", actions: [\n'
        + "\n".join(actions)
        + "\n        ])\n    }\n}\n"
    )
    target.write_text(body, encoding="utf-8")
    print(f"Wrote {target} ({len(cases)} actions, {len(inputs)} inputs)")
    if placeholders:
        print(f"Fill {placeholders} <#example#> placeholder(s): they stop the build until you do.")
    print("Review the titles: they are what an agent reads in `ls`.")
    return 0


# ---------------------------------------------------------------- check

def cmd_check(args: argparse.Namespace) -> int:
    errors, warnings = [], []
    core = Path(args.core)
    view_models: dict[str, Path] = {}
    for path in sorted(core.rglob("*.swift")):
        if ".build" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(core)
        for number, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("//"):
                continue
            imported = re.match(r"(?:@\w+\s+)*import\s+(?:class\s+|struct\s+|enum\s+|func\s+)?(\w+)", stripped)
            if imported and imported.group(1) in FORBIDDEN_IMPORTS:
                errors.append(f"{rel}:{number}: imports {imported.group(1)} - {FORBIDDEN_IMPORTS[imported.group(1)]}")
            if IOS_ONLY_SYMBOLS.search(stripped):
                errors.append(f"{rel}:{number}: iOS-only API ({IOS_ONLY_SYMBOLS.search(stripped).group(1)}) - inject a protocol")
            if PLATFORM_CONDITION.search(stripped):
                warnings.append(f"{rel}:{number}: platform #if in core - headless runs take the macOS branch")
        for match in re.finditer(r"\bclass\s+(\w+)\s*:[^{]*\bHeadlessViewModel\b", text):
            name = match.group(1)
            view_models[name] = rel
            if not re.search(r"\benum\s+Action\b", text):
                errors.append(f"{rel}: {name} has no `enum Action`")
            if re.search(r"\bpublic\s+var\s+state\b", text) and "private(set)" not in text:
                errors.append(f"{rel}: {name}.state is publicly settable - use `public private(set) var state`")
            extra = sorted(set(re.findall(r"\bpublic\s+func\s+(\w+)", text)) - {"send"})
            if extra:
                warnings.append(f"{rel}: {name} has public methods besides send(_:): {', '.join(extra)} - make them actions")
    if args.introspection:
        nodes_text = "\n".join(
            p.read_text(encoding="utf-8", errors="replace") for p in Path(args.introspection).rglob("*.swift")
        )
        for name, rel in view_models.items():
            if not re.search(rf"extension\s+{name}\s*:\s*Introspectable", nodes_text):
                errors.append(f"{rel}: {name} has no introspection node (headless.py node {rel} --out {args.introspection})")
    for line in errors:
        print(f"error: {line}")
    for line in warnings:
        print(f"warning: {line}")
    print(f"{len(view_models)} view model(s), {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


# ---------------------------------------------------------------- test / exec

def _run_quiet(cmd: list[str], log: Path) -> int:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w") as handle:
        return subprocess.run(cmd, stdout=handle, stderr=subprocess.STDOUT).returncode


def _interesting(log: Path) -> list[str]:
    """Compiler errors, our warnings, failing expectations and the final summary only."""
    keep = re.compile(
        r"error:|warning: .*\.swift:|recorded an issue|Expectation failed|failed after"
        r"|Test run with|Executed \d+ tests?, with"
    )
    ansi = re.compile(r"\x1b\[[0-9;]*m")
    lines: list[str] = []
    seen: set[str] = set()
    for raw in log.read_text(errors="replace").splitlines():
        line = ansi.sub("", raw).strip()
        if "Command line:" in line or line == "error: fatalError" or line.startswith("Executed 0 tests"):
            continue
        if keep.search(line) and line not in seen:
            seen.add(line)
            lines.append(line)
    return lines[-60:]


def cmd_test(args: argparse.Namespace) -> int:
    package = Path(args.package).resolve()
    log = package / ".build" / "agent-logs" / "test.log"
    cmd = ["swift", "test", "--package-path", str(package)]
    if args.filter:
        cmd += ["--filter", args.filter]
    code = _run_quiet(cmd, log)
    for line in _interesting(log):
        print(line)
    print(f"{'PASS' if code == 0 else 'FAIL'} (full log: {log})")
    return 0 if code == 0 else 1


def cmd_exec(args: argparse.Namespace) -> int:
    package = Path(args.package).resolve()
    log = package / ".build" / "agent-logs" / "cli-build.log"
    if _run_quiet(["swift", "build", "--package-path", str(package), "--product", "app-cli"], log) != 0:
        for line in _interesting(log):
            print(line)
        print(f"BUILD FAILED (full log: {log})")
        return 1
    bin_path = subprocess.run(
        ["swift", "build", "--package-path", str(package), "--show-bin-path"],
        capture_output=True, text=True,
    ).stdout.strip()
    cmd = [os.path.join(bin_path, "app-cli"), "exec", "--compact"]
    if args.fixtures:
        cmd += ["--fixtures", args.fixtures]
    return subprocess.run(cmd + args.commands).returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="copy the AppCore package template")
    p.add_argument("dest")
    p.add_argument("--name", default="AppCore")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("node", help="generate an introspection node from a view model")
    p.add_argument("viewmodel")
    p.add_argument("--out", required=True)
    p.add_argument("--module", default="AppCore")
    p.add_argument("--screen")
    p.set_defaults(func=cmd_node)

    p = sub.add_parser("check", help="lint the headless core")
    p.add_argument("core")
    p.add_argument("--introspection")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("test", help="swift test with short output")
    p.add_argument("package")
    p.add_argument("--filter")
    p.set_defaults(func=cmd_test)

    p = sub.add_parser("exec", help="build app-cli and run commands")
    p.add_argument("package")
    p.add_argument("--fixtures")
    p.add_argument("commands", nargs="*")
    p.set_defaults(func=cmd_exec)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
