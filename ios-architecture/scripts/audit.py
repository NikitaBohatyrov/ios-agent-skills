#!/usr/bin/env python3
"""Audit a SwiftUI app's source tree against the ios-architecture layout and rules.

  audit.py <AppSourceDir>              layout, detected pattern, violations (exit 1 on errors)
  audit.py <AppSourceDir> --map        also propose where each existing top-level folder should go
  audit.py <AppSourceDir> --strict     exit 1 on warnings too (for CI)
  audit.py <AppSourceDir> --json       machine-readable output
  audit.py <AppSourceDir> --max-lines 400

Works on the single-target layout (App/ Core/ Domain/ Data/ Features/ DesignSystem/
PreviewSupport/) and on the modular one (Packages/*/Sources/<Target>/, feature targets named
<Name>Feature). Comments and string literals are ignored. Heuristic, not a compiler: read each
finding, fix it or note why it stays. Standard library only (Python 3.9+).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

LAYERS = ["App", "Core", "Domain", "Data", "Features", "DesignSystem", "PreviewSupport", "Resources"]
SKIP_DIRS = {"Pods", ".build", "DerivedData", "Carthage", "SourcePackages", "checkouts", "build", ".git"}

UI_FRAMEWORKS = {"SwiftUI", "UIKit", "AppKit", "WatchKit", "WidgetKit"}
PERSISTENCE_FRAMEWORKS = {"CoreData", "SwiftData", "RealmSwift", "GRDB", "SQLite"}

# Heuristic homes for folders found in projects that don't follow the layout yet (--map).
FOLDER_MAP = [
    (r"^(models?|entities|domain)$", "Domain/Entities (values) - protocols they need go to Domain/Repositories"),
    (r"^(services?|repositor(y|ies)|providers?|clients?)$", "protocols -> Domain/Repositories, implementations -> Data/Repositories"),
    (r"^(network(ing)?|api|http|rest)$", "Data/Network (+ Data/DTOs for Codable wire models)"),
    (r"^(persistence|storage|database|db|coredata|cache)$", "Data/Persistence"),
    (r"^(managers?|helpers?|handlers?)$", "split by job: business rules -> Domain/UseCases, I/O -> Data, plumbing -> Core"),
    (r"^(views?|screens?|scenes?|modules?|presentation|ui|flows?|pages?)$", "Features/<Feature>/ (one folder per feature, screens inside)"),
    (r"^(viewmodels?|presenters?|interactors?|controllers?|viewcontrollers?)$", "next to their screen in Features/<Feature>/<Screen>/"),
    (r"^(components?|common ?ui|shared ?ui|design|theme|styles?|designsystem)$", "DesignSystem"),
    (r"^(extensions?|utils?|utilities|tools|common|shared|foundation|core)$", "Core (only feature-agnostic code; anything with business rules -> Domain)"),
    (r"^(navigation|routing|coordinators?|routers?)$", "Core/Navigation (Router) + one coordinator per feature in Features/<Feature>/"),
    (r"^(di|dependencies|container|assembly|app|application|delegates?)$", "App (composition root)"),
    (r"^(mocks?|stubs?|fakes?|preview ?content|previews?|fixtures)$", "PreviewSupport (#if DEBUG)"),
    (r"^(resources?|assets?|fonts?|localization|supporting ?files)$", "Resources"),
]


@dataclass
class Finding:
    severity: str  # error | warning | info
    rule: str
    path: str
    line: int
    message: str


# --------------------------------------------------------------------------- source handling

def strip_code(text: str) -> str:
    """Blank out comments and string literals, keeping line breaks so line numbers stay right."""
    out: list[str] = []
    i, n = 0, len(text)
    depth = 0  # nested block comments
    while i < n:
        c = text[i]
        two = text[i:i + 2]
        if depth:
            if two == "/*":
                depth += 1
                out.append("  ")
                i += 2
            elif two == "*/":
                depth -= 1
                out.append("  ")
                i += 2
            else:
                out.append("\n" if c == "\n" else " ")
                i += 1
            continue
        if two == "//":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        if two == "/*":
            depth = 1
            out.append("  ")
            i += 2
            continue
        if c == "#" or c == '"':
            m = re.match(r'(#*)("""|")', text[i:])
            if m:
                hashes, quote = m.group(1), m.group(2)
                close = quote + hashes
                out.append(" " * len(m.group(0)))
                i += len(m.group(0))
                while i < n:
                    if text.startswith(close, i):
                        out.append(" " * len(close))
                        i += len(close)
                        break
                    if text[i] == "\\" and not hashes and i + 1 < n:
                        out.append("  " if text[i + 1] != "\n" else " \n")
                        i += 2
                        continue
                    if quote == '"' and text[i] == "\n":
                        break  # unterminated single-line string: stop at end of line
                    out.append("\n" if text[i] == "\n" else " ")
                    i += 1
                continue
        out.append(c)
        i += 1
    return "".join(out)


def drop_debug_blocks(code: str) -> str:
    """Blank `#if DEBUG ... #endif` regions (previews, mocks), keeping line breaks."""
    lines = code.split("\n")
    result, depth, debug_depth = [], 0, None
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#if"):
            depth += 1
            if debug_depth is None and re.match(r"#if\s+DEBUG\b", stripped):
                debug_depth = depth
        blank = debug_depth is not None
        if stripped.startswith("#endif"):
            if debug_depth == depth:
                debug_depth = None
            depth = max(0, depth - 1)
        result.append("" if blank else line)
    return "\n".join(result)


def line_of(code: str, index: int) -> int:
    return code.count("\n", 0, index) + 1


@dataclass
class SourceFile:
    path: Path
    rel: str
    layer: str | None
    feature: str | None
    top: str
    code: str
    release_code: str
    lines: int
    imports: dict[str, int]
    declared: set[str]       # every type declared in the file, nested ones included
    top_declared: set[str]   # top-level types only (used to index features)
    idents: set[str]         # capitalised identifiers used in the file


DECL = re.compile(r"\b(?:class|struct|enum|protocol|actor|typealias)\s+([A-Z][A-Za-z0-9_]*)")
TOP_DECL = re.compile(
    r"^(?:@\w+(?:\([^)\n]*\))?\s+)*(?:(?:public|internal|private|fileprivate|open|final|nonisolated)\s+)*"
    r"(?:class|struct|enum|protocol|actor|typealias)\s+([A-Z][A-Za-z0-9_]*)", re.M)
IDENT = re.compile(r"\b([A-Z][A-Za-z0-9_]*)\b")
IMPORT = re.compile(
    r"^[ \t]*(?:@testable[ \t]+)?(?:@preconcurrency[ \t]+)?import[ \t]+"
    r"(?:(?:typealias|struct|class|enum|protocol|let|var|func)[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)", re.M)


def classify(rel_parts: list[str]) -> tuple[str | None, str | None, str]:
    """Return (layer, feature, top-level folder) for a path relative to the source root."""
    top = rel_parts[0] if len(rel_parts) > 1 else "."
    if "Sources" in rel_parts:  # modular: .../Sources/<Target>/...
        idx = rel_parts.index("Sources")
        if idx + 1 < len(rel_parts) - 1:
            target = rel_parts[idx + 1]
            if target.endswith("Feature") and len(target) > len("Feature"):
                return "Features", target[: -len("Feature")], target
            layer = {"DataLayer": "Data", "DataAccess": "Data"}.get(target, target)
            if layer in LAYERS:
                return layer, None, target
            return None, None, target
    for i, part in enumerate(rel_parts[:-1]):
        if part in LAYERS:
            feature = None
            if part == "Features" and i + 1 < len(rel_parts) - 1:
                feature = rel_parts[i + 1]
            return part, feature, part
    return None, None, top


def load_sources(src: Path) -> list[SourceFile]:
    files = []
    for path in sorted(src.rglob("*.swift")):
        rel_parts = list(path.relative_to(src).parts)
        if any(p in SKIP_DIRS for p in rel_parts[:-1]):
            continue
        if any(p.endswith(("Tests", "UITests")) for p in rel_parts[:-1]):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        code = strip_code(text)
        layer, feature, top = classify(rel_parts)
        imports: dict[str, int] = {}
        for m in IMPORT.finditer(code):
            imports.setdefault(m.group(1), line_of(code, m.start()))
        files.append(SourceFile(
            path=path, rel="/".join(rel_parts), layer=layer, feature=feature, top=top,
            code=code, release_code=drop_debug_blocks(code), lines=text.count("\n") + 1,
            imports=imports, declared=set(DECL.findall(code)), top_declared=set(TOP_DECL.findall(code)),
            idents=set(IDENT.findall(code)),
        ))
    return files


def default_isolation_is_main_actor(src: Path) -> bool:
    for folder in [src, *src.parents][:5]:
        for pbx in folder.glob("*.xcodeproj/project.pbxproj"):
            try:
                if re.search(r"SWIFT_DEFAULT_ACTOR_ISOLATION\s*=\s*MainActor", pbx.read_text(errors="ignore")):
                    return True
            except OSError:
                pass
        manifest = folder / "Package.swift"
        if manifest.exists() and "defaultIsolation(MainActor.self)" in manifest.read_text(errors="ignore"):
            return True
    return False


# --------------------------------------------------------------------------- rules

def audit(src: Path, max_lines: int) -> tuple[list[Finding], dict]:
    files = load_sources(src)
    findings: list[Finding] = []
    main_actor_default = default_isolation_is_main_actor(src)

    def add(severity: str, rule: str, f: SourceFile, line: int, message: str) -> None:
        findings.append(Finding(severity, rule, f.rel, line, message))

    def first(pattern: str, code: str) -> int | None:
        m = re.search(pattern, code)
        return line_of(code, m.start()) if m else None

    # Index: which feature declares which type.
    feature_types: dict[str, set[str]] = defaultdict(set)
    for f in files:
        if f.layer == "Features" and f.feature:
            for name in f.top_declared:
                feature_types[name].add(f.feature)
    single_owner = {name: next(iter(owners)) for name, owners in feature_types.items() if len(owners) == 1}
    vip_project = any(f.path.stem.endswith("Interactor") for f in files)

    for f in files:
        code, rel_code = f.code, f.release_code
        name = f.path.name

        # ---- Domain: pure Swift
        if f.layer == "Domain":
            for module, line in f.imports.items():
                if module in UI_FRAMEWORKS | PERSISTENCE_FRAMEWORKS:
                    add("error", "domain-imports", f, line, f"Domain imports {module}. Domain is pure Swift: entities, repository protocols, use cases.")
                elif module not in {"Foundation", "Swift"}:
                    add("warning", "domain-imports", f, line, f"Domain imports {module}. Keep Domain on Foundation only unless this is a deliberate value-type dependency.")
            line = first(r"\b(URLSession|URLRequest|JSONDecoder|JSONEncoder|UserDefaults|FileManager|NSManagedObject|ModelContext|Keychain\w*)\b", code)
            if line:
                add("error", "domain-io", f, line, "Transport or persistence detail in Domain. Put it in Data behind a repository protocol.")
            line = first(r"\b(Live[A-Z]\w*|APIClient|\w+DTO)\b", code)
            if line:
                add("error", "domain-depends-on-data", f, line, "Domain references a Data type. Dependencies point inward: Data depends on Domain, never the reverse.")

        # ---- Data: no UI, no features
        if f.layer == "Data":
            for module, line in f.imports.items():
                if module == "SwiftUI":
                    add("error", "data-imports-ui", f, line, "Data imports SwiftUI. Data returns domain values; presentation happens in Features.")
                elif module in {"UIKit", "AppKit"}:
                    add("warning", "data-imports-ui", f, line, f"Data imports {module}. Fine for image decoding; otherwise keep UI out of Data.")
            for ident in sorted((f.idents & single_owner.keys()) - f.declared):
                m = re.search(rf"\b{re.escape(ident)}\b", code)
                add("error", "data-depends-on-feature", f, line_of(code, m.start()) if m else 1,
                    f"Data references {ident} from Features/{single_owner[ident]}.")
                break

        # ---- Features
        if f.layer == "Features":
            line = first(r"\b(Live[A-Z]\w*|APIClient|URLSession|JSONDecoder|\w+DTO)\b", rel_code)
            if line:
                add("error", "feature-uses-data", f, line, "Feature reaches into Data. Depend on Domain protocols passed in through the coordinator's Dependencies.")
            if f.feature:
                foreign = sorted(i for i in (f.idents & single_owner.keys()) - f.declared if single_owner[i] != f.feature)
                for ident in foreign:
                    m = re.search(rf"\b{re.escape(ident)}\b", code)
                    add("warning", "cross-feature", f, line_of(code, m.start()) if m else 1,
                        f"Uses {ident} from Features/{single_owner[ident]}. Talk through the parent coordinator, or move shared code to Domain/Core/DesignSystem.")
            is_vm = name.endswith("ViewModel.swift")
            is_presenter = name.endswith("Presenter.swift")
            is_interactor = name.endswith("Interactor.swift")
            is_view = name.endswith("View.swift")
            if (is_vm or is_presenter or is_interactor) and "SwiftUI" in f.imports:
                add("warning", "logic-imports-swiftui", f, f.imports["SwiftUI"], "Presentation logic imports SwiftUI. Expose plain values; @Observable needs only Observation.")
            if is_vm:
                line = first(r"\b(Router\s*<|\w+Coordinator\b|NavigationPath)\b", code)
                if line:
                    add("warning", "viewmodel-navigates", f, line, "View model knows about navigation. Report an output closure (onSelect) and let the coordinator route.")
            if is_view:
                line = first(r"\b(\w+Repository|\w+UseCase)\b", rel_code)
                if line:
                    add("warning", "view-calls-domain", f, line, "View touches a repository or use case. Views talk only to their view model, interactor or router.")
            if is_presenter:
                line = first(r"\b(\w+Interactor|\w+BusinessLogic)\b", code)
                if line:
                    add("error", "vip-cycle", f, line, "Presenter calls back into the interactor. The VIP cycle runs one way: View -> Interactor -> Presenter -> View.")
            if is_interactor:
                line = first(r"\b(\w+(?<!Data)Store|\w+DisplayLogic|\w+View)\b", code)
                if line:
                    add("error", "vip-cycle", f, line, "Interactor talks to the display. Hand results to the presenter only.")
            if is_view and vip_project:
                line = first(r"\b(\w+Presenter|\w+PresentationLogic)\b", rel_code)
                if line:
                    add("error", "vip-cycle", f, line, "View calls the presenter. Views send requests to the interactor and render the store.")
            line = first(r"\bObservableObject\b|@Published\b", code)
            if line:
                add("info", "legacy-observation", f, line, "ObservableObject/@Published. New code uses @Observable; migrate when you touch this file.")

        # ---- Everywhere except the composition root
        if f.layer != "App":
            for m in re.finditer(r"\b([A-Z]\w*)\.(shared|standard|default)\b", rel_code):
                owner = m.group(1)
                if owner in {"Color", "Font", "Animation", "Spacing", "ButtonStyle"}:
                    continue
                add("warning", "singleton", f, line_of(rel_code, m.start()), f"{owner}.{m.group(2)} outside App/. Inject it (or a protocol over it) from AppContainer so tests can replace it.")
                break

        # ---- Concurrency under default MainActor isolation
        if main_actor_default and f.layer in {"Domain", "Data", "PreviewSupport"}:
            for m in re.finditer(r"^(?!\s*(?:nonisolated|actor)\b)\s*(?:public\s+|internal\s+|private\s+|fileprivate\s+|final\s+)*(struct|enum|class|protocol)\s+([A-Z]\w*)", code, re.M):
                add("warning", "isolation", f, line_of(code, m.start()), f"{m.group(2)} becomes MainActor-isolated under the target's default isolation. Mark Domain, Data and mock types `nonisolated` (and Sendable).")
        if not main_actor_default and f.layer == "Features":
            for m in re.finditer(r"@Observable\s+(?:final\s+)?class\s+(\w+)|class\s+(\w+)\s*:\s*ObservableObject", code):
                window = code[max(0, m.start() - 60):m.start()]
                if "@MainActor" not in window:
                    add("warning", "isolation", f, line_of(code, m.start()), f"{m.group(1) or m.group(2)} is UI state without @MainActor.")

        # ---- Size
        if f.lines > max_lines:
            add("warning", "file-size", f, 1, f"{f.lines} lines. Split it: subviews, a use case, or a second screen.")

    # ---- Layout and pattern summary
    layer_counts = Counter(f.layer for f in files if f.layer)
    features = sorted({f.feature for f in files if f.feature})
    other = Counter(f.top for f in files if not f.layer and f.top != ".")
    loose = [f.rel for f in files if not f.layer and f.top == "."]
    for folder, count in sorted(other.items()):
        findings.append(Finding("info", "unknown-folder", folder, 0, f"{count} Swift files outside the layout. Run with --map for a suggested home."))
    names = Counter()
    for f in files:
        for suffix in ("ViewModel", "Coordinator", "Interactor", "Presenter", "Configurator", "ViewController"):
            if f.path.stem.endswith(suffix):
                names[suffix] += 1
    if names["Interactor"] and names["ViewModel"]:
        findings.append(Finding("info", "mixed-patterns", ".", 0,
            f"Both VIP scenes ({names['Interactor']} interactors) and view models ({names['ViewModel']}) exist. "
            "Keep one pattern per app (or at least per feature) and record why in ARCHITECTURE.md."))
    if names["Interactor"] and names["Presenter"]:
        pattern = f"Clean Swift (VIP): {names['Interactor']} interactors, {names['Presenter']} presenters"
    elif names["ViewModel"]:
        pattern = f"MVVM{'-C' if names['Coordinator'] else ''}: {names['ViewModel']} view models, {names['Coordinator']} coordinators"
    elif names["ViewController"]:
        pattern = f"UIKit MVC: {names['ViewController']} view controllers"
    else:
        pattern = "no view models or scenes found (views own their logic?)"
    summary = {
        "source": str(src),
        "files": len(files),
        "layers": dict(layer_counts),
        "features": features,
        "other_folders": dict(other),
        "loose_files": loose,
        "pattern": pattern,
        "default_isolation": "MainActor" if main_actor_default else "nonisolated",
    }
    return findings, summary


def folder_map(summary: dict) -> list[tuple[str, str]]:
    rows = []
    for folder in sorted(summary["other_folders"]):
        key = folder.lower().replace("_", " ").replace("-", " ")
        target = next((dest for rx, dest in FOLDER_MAP if re.match(rx, key.replace(" ", "")) or re.match(rx, key)), None)
        rows.append((folder, target or "decide by content: business rule -> Domain, I/O -> Data, screen -> Features"))
    if summary["loose_files"]:
        rows.append(("(files at the root)", "App/ for the @main App and app delegate; everything else by content"))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("src", help="the app target's source folder (or a Packages/ folder)")
    parser.add_argument("--max-lines", type=int, default=400)
    parser.add_argument("--map", action="store_true", help="suggest where unknown folders belong")
    parser.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as errors")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    src = Path(args.src).expanduser().resolve()
    if not src.is_dir():
        sys.exit(f"audit: not a folder: {src}")
    findings, summary = audit(src, args.max_lines)
    order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: (order[f.severity], f.path, f.line))
    counts = Counter(f.severity for f in findings)

    if args.json:
        payload = {"summary": summary, "findings": [asdict(f) for f in findings]}
        if args.map:
            payload["map"] = [{"folder": a, "target": b} for a, b in folder_map(summary)]
        print(json.dumps(payload, indent=2))
    else:
        layers = " · ".join(f"{name} {summary['layers'][name]}" for name in LAYERS if name in summary["layers"])
        print(f"ios-architecture audit: {summary['source']}")
        print(f"  files: {summary['files']}   layers: {layers or 'none of the standard layers found'}")
        if summary["features"]:
            print(f"  features: {', '.join(summary['features'])}")
        print(f"  pattern: {summary['pattern']}")
        print(f"  default actor isolation: {summary['default_isolation']}")
        for severity, title in (("error", "ERRORS"), ("warning", "WARNINGS"), ("info", "INFO")):
            group = [f for f in findings if f.severity == severity]
            if not group:
                continue
            print(f"\n{title} ({len(group)})")
            for f in group:
                where = f"{f.path}:{f.line}" if f.line else f.path
                print(f"  {where}  [{f.rule}] {f.message}")
        if args.map:
            rows = folder_map(summary)
            print("\nSUGGESTED HOMES" if rows else "\nAll Swift files are inside the standard layers.")
            for folder, target in rows:
                print(f"  {folder:28} -> {target}")
        print(f"\n{counts['error']} errors, {counts['warning']} warnings, {counts['info']} notes.")

    failed = counts["error"] or (args.strict and counts["warning"])
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
