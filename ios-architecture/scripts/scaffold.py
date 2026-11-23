#!/usr/bin/env python3
"""Scaffold the ios-architecture layout: a new project, a feature, or one more screen.

  scaffold.py project <AppSourceDir> --module MyApp [--feature Home] [--entity Note]
                      [--pattern mvvmc|vip] [--tests <TestsDir>] [--root <RepoRoot>]
  scaffold.py feature <Name> --src <AppSourceDir> [--entity Order] [--with-domain]
                      [--pattern mvvmc|vip] [--tests <TestsDir>] [--module MyApp]
  scaffold.py screen <ScreenName> --feature <Feature> --src <AppSourceDir> [--entity Order]
                      [--pattern mvvmc|vip]

Common options: --plural <Entities> (irregular plurals), --dry-run, --force (overwrite
instead of writing <file>.new). Without --pattern, feature/screen detect it from
ARCHITECTURE.md or the existing code.

Files come from ../templates, with the sample names renamed:
  Example -> feature, Item -> entity, ExampleDetail -> screen, AppModule -> test module.
Existing files are never overwritten: a different version is written next to it as <file>.new.
Standard library only (Python 3.9+).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import os
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL_DIR / "templates"

PATTERNS = {"mvvmc": "MVVM-C", "vip": "Clean Swift (VIP)"}

# Names that would shadow Swift, SwiftUI, Foundation or this layout's own types.
RESERVED = {
    "Any", "App", "Array", "Binding", "Bool", "Button", "Character", "Color", "Content", "Core",
    "Data", "Date", "Dictionary", "Domain", "Double", "Endpoint", "Error", "Font", "Form",
    "Group", "Image", "Int", "Label", "List", "Never", "Optional", "Protocol", "Result", "Route",
    "Router", "Row", "Scene", "Section", "Self", "Set", "Spacing", "State", "String", "Tab",
    "Task", "Text", "Type", "URL", "UUID", "View", "Void",
}

# Substrings that contain a sample token but belong to SwiftUI, so must survive renaming.
PROTECTED = [
    "sheet(item:", "fullScreenCover(item:", "popover(item:", "navigationDestination(item:",
    "ToolbarItemGroup", "ToolbarItem",
]

# Foundation files that belong to one entity (copied again by `feature --with-domain`).
ENTITY_FILES = [
    "Domain/Entities/Item.swift",
    "Domain/Repositories/ItemRepository.swift",
    "Domain/UseCases/FetchItemsUseCase.swift",
    "Data/DTOs/ItemDTO.swift",
    "Data/Repositories/LiveItemRepository.swift",
    "PreviewSupport/MockItemRepository.swift",
]

PATTERN_RULES = {
    "mvvmc": """- One `@MainActor @Observable` view model per screen, owned by its view with `@State`. It exposes one `state` enum (loading / loaded / empty / failed) and intent methods.
- View models receive use cases or repository protocols plus output closures (`onSelect`) in `init`. They never import SwiftUI and never see the router.
- Screens without logic are plain views: values in, closures out.
- Child views take plain values and closures, not the view model.""",
    "vip": """- Each scene has `<Scene>View`, `<Scene>Interactor` (business logic, calls use cases), `<Scene>Presenter` (formatting), `<Scene>Store` (observable display state), `<Scene>Router` (navigation closures), `<Scene>Models` (Request / Response / ViewModel per use case) and `<Scene>Configurator`, which wires the cycle into a `<Scene>Scene` kept in `@State`.
- The cycle runs one way: View → Interactor → Presenter → Store → View. The presenter holds the store weakly; nothing points backwards.
- Interactors never format, presenters never call use cases, views never call presenters.
- Navigation: the view calls the scene's router, which calls closures from the feature coordinator.""",
}

TEST_RULES = {
    "mvvmc": "View models: real use case + mock repository; assert `state` and the recorded output closures.",
    "vip": "Interactors with a presenter spy, presenters with a display spy; assert the values that cross each boundary.",
}


# --------------------------------------------------------------------------- naming helpers

def lower_first(name: str) -> str:
    return name[:1].lower() + name[1:]


def pluralize(name: str) -> str:
    if re.search(r"[^aeiou]y$", name):
        return name[:-1] + "ies"
    if re.search(r"(s|x|z|ch|sh)$", name):
        return name + "es"
    return name + "s"


def check_identifier(kind: str, name: str) -> None:
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", name):
        sys.exit(f"scaffold: {kind} '{name}' must be UpperCamelCase letters/digits (e.g. Orders, OrderEdit).")
    if name in RESERVED:
        sys.exit(f"scaffold: {kind} '{name}' would shadow a Swift/SwiftUI or layout type. Pick another name "
                 f"(e.g. '{name}Item' or a domain-specific word).")


class Renamer:
    """Single-pass, longest-first token replacement, so a new name is never renamed again."""

    def __init__(self, mapping: dict[str, str]):
        self.mapping = {k: v for k, v in mapping.items() if k != v}
        keys = sorted(self.mapping, key=len, reverse=True)
        self.pattern = re.compile("|".join(re.escape(k) for k in keys)) if keys else None

    def __call__(self, text: str) -> str:
        if not self.pattern:
            return text
        saved: list[str] = []

        def protect(match: re.Match) -> str:
            saved.append(match.group(0))
            return f"\x00{len(saved) - 1}\x00"

        protected = re.sub("|".join(re.escape(p) for p in PROTECTED), protect, text)
        renamed = self.pattern.sub(lambda m: self.mapping[m.group(0)], protected)
        return re.sub(r"\x00(\d+)\x00", lambda m: saved[int(m.group(1))], renamed)


def make_renamer(feature: str, entity: str, plural: str, module: str | None = None,
                 screen: str | None = None) -> Renamer:
    mapping = {
        "Example": feature, "example": lower_first(feature),
        "Items": plural, "items": lower_first(plural),
        "Item": entity, "item": lower_first(entity),
    }
    if screen:
        mapping["ExampleDetail"] = screen
    if module:
        mapping["AppModule"] = module
    return Renamer(mapping)


# --------------------------------------------------------------------------- file writing

class Writer:
    def __init__(self, dry_run: bool, force: bool):
        self.dry_run = dry_run
        self.force = force
        self.created: list[Path] = []
        self.skipped: list[Path] = []
        self.conflicts: list[Path] = []

    def write(self, dest: Path, text: str) -> None:
        if dest.exists():
            if dest.read_text(encoding="utf-8") == text:
                self.skipped.append(dest)
                return
            if not self.force:
                dest = dest.with_name(dest.name + ".new")
                self.conflicts.append(dest)
        if not self.dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding="utf-8")
        if dest not in self.conflicts:
            self.created.append(dest)

    def report(self, base: Path) -> None:
        def rel(p: Path) -> str:
            try:
                return str(p.relative_to(base))
            except ValueError:
                return str(p)
        prefix = "would create" if self.dry_run else "created"
        for p in self.created:
            print(f"  {prefix:12} {rel(p)}")
        for p in self.skipped:
            print(f"  {'unchanged':12} {rel(p)}")
        for p in self.conflicts:
            print(f"  {'CONFLICT':12} {rel(p)}  (existing file differs - merge by hand, or rerun with --force)")


def copy_tree(src_root: Path, dest_root: Path, renamer: Renamer, writer: Writer,
              only: list[str] | None = None, path_rename=None) -> None:
    files = sorted(p for p in src_root.rglob("*") if p.is_file() and not p.name.startswith("."))
    for path in files:
        rel = path.relative_to(src_root).as_posix()
        if only is not None and rel not in only:
            continue
        new_rel = path_rename(rel) if path_rename else renamer(rel)
        writer.write(dest_root / new_rel, renamer(path.read_text(encoding="utf-8")))


# --------------------------------------------------------------------------- project discovery

def find_root(src: Path) -> Path:
    for candidate in [src, *src.parents]:
        if (candidate / ".git").exists() or any(candidate.glob("*.xcodeproj")):
            return candidate
    return src.parent


def detect_pattern(src: Path, feature_dir: Path | None = None) -> str:
    if feature_dir and feature_dir.exists():
        names = [p.name for p in feature_dir.rglob("*.swift")]
        if any(n.endswith("Interactor.swift") for n in names):
            return "vip"
        if any(n.endswith("ViewModel.swift") for n in names):
            return "mvvmc"
    root = find_root(src)
    doc = root / "ARCHITECTURE.md"
    if doc.exists():
        text = doc.read_text(encoding="utf-8")
        if "Screen pattern:** Clean Swift" in text or "--pattern vip" in text:
            return "vip"
        if "Screen pattern:** MVVM-C" in text or "--pattern mvvmc" in text:
            return "mvvmc"
    names = [p.name for p in src.rglob("*.swift")]
    if any(n.endswith("Interactor.swift") for n in names) and any(n.endswith("Presenter.swift") for n in names):
        return "vip"
    return "mvvmc"


def type_declared(src: Path, name: str) -> bool:
    pattern = re.compile(rf"\b(struct|class|enum|protocol|actor|typealias)\s+{re.escape(name)}\b")
    for path in src.rglob("*.swift"):
        try:
            if pattern.search(path.read_text(encoding="utf-8", errors="ignore")):
                return True
        except OSError:
            continue
    return False


def display_path(path: Path) -> str:
    home = Path.home()
    try:
        return "~/" + str(path.relative_to(home))
    except ValueError:
        return str(path)


def relative_or_abs(path: Path, base: Path) -> str:
    try:
        return str(path.resolve().relative_to(base.resolve())) or "."
    except ValueError:
        return str(path)


# --------------------------------------------------------------------------- commands

def cmd_project(args: argparse.Namespace) -> None:
    src = Path(args.src).expanduser().resolve()
    feature, entity = args.feature, args.entity
    for kind, name in (("module", args.module), ("feature", feature), ("entity", entity)):
        check_identifier(kind, name)
    plural = args.plural or pluralize(entity)
    pattern = args.pattern or "mvvmc"
    root = Path(args.root).expanduser().resolve() if args.root else find_root(src)
    tests = Path(args.tests).expanduser().resolve() if args.tests else None
    renamer = make_renamer(feature, entity, plural, module=args.module)
    writer = Writer(args.dry_run, args.force)

    print(f"Project: {args.module}  pattern: {PATTERNS[pattern]}  first feature: {feature}  entity: {entity}/{plural}")
    copy_tree(TEMPLATES / "foundation", src, renamer, writer)
    copy_tree(TEMPLATES / pattern / "Features", src / "Features", renamer, writer)
    if tests:
        copy_tree(TEMPLATES / pattern / "Tests", tests, renamer, writer)

    doc = (TEMPLATES / "ARCHITECTURE.md").read_text(encoding="utf-8")
    values = {
        "APP_NAME": args.app_name or args.module,
        "PATTERN": PATTERNS[pattern],
        "PATTERN_KEY": pattern,
        "PATTERN_RULES": PATTERN_RULES[pattern],
        "VIP_UI_TYPES": ", interactors, presenters, stores" if pattern == "vip" else "",
        "TEST_RULE": TEST_RULES[pattern],
        "DEPLOYMENT_TARGET": args.target,
        "DATE": _dt.date.today().isoformat(),
        "SKILLS_PATH": display_path(SKILL_DIR.parent),
        "SRC_DIR": relative_or_abs(src, root),
        "TESTS_DIR": relative_or_abs(tests, root) if tests else "<TestsDir>",
        "APP_MODULE": args.module,
    }
    doc = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: values.get(m.group(1), m.group(0)), doc)
    writer.write(root / "ARCHITECTURE.md", doc)
    writer.report(root)

    if not tests:
        print("\n  (no --tests folder given: test templates skipped)")
    print(f"""
Next:
  1. Point your @main App at the root (replace the body Xcode generated):

       @main
       struct {args.module}App: App {{
           @State private var coordinator: AppCoordinator

           init() {{
               #if DEBUG
               let useMocks = ProcessInfo.processInfo.arguments.contains("-mock")   // -mock YES: in-memory data
               let container: AppContainer = useMocks ? .mock() : .live()
               #else
               let container = AppContainer.live()
               #endif
               let onboarded = UserDefaults.standard.bool(forKey: AppCoordinator.onboardingKey)
               _coordinator = State(initialValue: AppCoordinator(container: container, hasCompletedOnboarding: onboarded))
           }}

           var body: some Scene {{
               WindowGroup {{
                   RootView(coordinator: coordinator)
               }}
           }}
       }}

     Delete the template ContentView.swift if Xcode created one.
  2. Set the API base URL in App/AppContainer.swift (live()).
  3. If the app folder is NOT a synchronised folder, add the new folders to the target in Xcode.
  4. Build, run the tests, then: python3 {display_path(SKILL_DIR)}/scripts/audit.py {display_path(src)}
""")


def cmd_feature(args: argparse.Namespace) -> None:
    src = Path(args.src).expanduser().resolve()
    name = args.name
    entity = args.entity or "Item"
    for kind, value in (("feature", name), ("entity", entity)):
        check_identifier(kind, value)
    plural = args.plural or pluralize(entity)
    pattern = args.pattern or detect_pattern(src)
    tests = Path(args.tests).expanduser().resolve() if args.tests else None
    renamer = make_renamer(name, entity, plural, module=args.module or "AppModule")
    writer = Writer(args.dry_run, args.force)
    feature_dir = src / "Features" / name
    if feature_dir.exists() and any(feature_dir.iterdir()) and not args.force:
        print(f"Note: Features/{name} already exists; only missing files are added, differing ones become .new")

    print(f"Feature: {name}  pattern: {PATTERNS[pattern]}  entity: {entity}/{plural}")
    copy_tree(TEMPLATES / pattern / "Features" / "Example", feature_dir, renamer, writer)
    if tests:
        copy_tree(TEMPLATES / pattern / "Tests", tests, renamer, writer)
        if not args.module:
            print("  ! tests use '@testable import AppModule' - pass --module <YourAppModule> or edit the import")
    if args.with_domain:
        copy_tree(TEMPLATES / "foundation", src, renamer, writer, only=ENTITY_FILES)
    writer.report(src)

    missing = [t for t in (entity, f"{entity}Repository", f"Fetch{plural}UseCase", f"Mock{entity}Repository")
               if not args.dry_run and not type_declared(src, t)]
    if missing:
        print(f"\n  ! Not found in {display_path(src)}: {', '.join(missing)}."
              f" Rerun with --with-domain, or point the coordinator at existing types.")

    lname, lentity = lower_first(name), lower_first(entity)
    print(f"""
Wire it up:
  1. App/AppContainer.swift
       - if {entity}Repository is new: add `let {lentity}Repository: any {entity}Repository`, set it in
         init, live() (Live{entity}Repository(client: client)) and mock() (Mock{entity}Repository())
       - add:
         var {lname}: {name}Coordinator.Dependencies {{
             {name}Coordinator.Dependencies(
                 fetch{plural}: Fetch{plural}UseCase(repository: {lentity}Repository),
                 {lentity}Repository: {lentity}Repository
             )
         }}
  2. Show the flow from its parent, e.g. in AppCoordinator:
         let {lname}: {name}Coordinator      // init: {lname} = {name}Coordinator(dependencies: container.{lname})
     and in RootView a Tab with `{name}FlowView(coordinator: coordinator.{lname})`
     (or push its root from another coordinator's factory).
  3. Connect outputs (`onOpenSettings`) in the parent, or delete the About sample screen
     (About/ folder, `.about` route case and its factory case) if the flow needs no modal.
  4. Build, test, and run audit.py.
""")


def cmd_screen(args: argparse.Namespace) -> None:
    src = Path(args.src).expanduser().resolve()
    screen, feature = args.name, args.feature
    entity = args.entity or "Item"
    for kind, value in (("screen", screen), ("feature", feature), ("entity", entity)):
        check_identifier(kind, value)
    plural = args.plural or pluralize(entity)
    feature_dir = src / "Features" / feature
    pattern = args.pattern or detect_pattern(src, feature_dir)
    if not feature_dir.exists():
        sys.exit(f"scaffold: Features/{feature} not found under {src}. Create the feature first.")
    renamer = make_renamer(feature, entity, plural, screen=screen)
    writer = Writer(args.dry_run, args.force)

    print(f"Screen: {screen} in {feature}  pattern: {PATTERNS[pattern]}  entity: {entity}")
    detail = TEMPLATES / pattern / "Features" / "Example" / "Detail"
    copy_tree(detail, feature_dir / screen, renamer, writer)
    writer.report(src)

    case = lower_first(screen)
    if pattern == "vip":
        build = f"{screen}View(scene: {screen}Configurator.make("
    else:
        build = f"{screen}View(viewModel: {screen}ViewModel("
    build += (f"\n                 {lower_first(entity)}ID: id,"
              f"\n                 repository: dependencies.{lower_first(entity)}Repository"
              f"\n             ))")
    print(f"""
Wire it up:
  1. {feature}Route.swift:        case {case}({entity}.ID)
  2. {feature}Coordinator.swift, in view(for:):
         case .{case}(let id):
             {build}
  3. Navigate to it from the screen that leads here: an output closure that calls
     router.push(.{case}(id)) or router.present(.{case}(id)) in the coordinator.
  4. Adapt the generated load logic to what this screen does, then build, test and run audit.py.
""")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--pattern", choices=sorted(PATTERNS), help="mvvmc (default for new projects) or vip")
        p.add_argument("--plural", help="plural of the entity when it isn't <Entity>s (e.g. People)")
        p.add_argument("--dry-run", action="store_true", help="show what would be written")
        p.add_argument("--force", action="store_true", help="overwrite differing files instead of writing .new")

    p = sub.add_parser("project", help="foundation + first feature + ARCHITECTURE.md")
    p.add_argument("src", help="the app target's source folder (the one with Assets.xcassets)")
    p.add_argument("--module", required=True, help="the app's Swift module / target name")
    p.add_argument("--app-name", help="display name for ARCHITECTURE.md (default: module)")
    p.add_argument("--feature", default="Home", help="first feature (default Home)")
    p.add_argument("--entity", default="Item", help="first domain entity (default Item)")
    p.add_argument("--tests", help="unit-test target folder")
    p.add_argument("--root", help="repo root for ARCHITECTURE.md (default: nearest folder with .git or .xcodeproj)")
    p.add_argument("--target", default="26.0", help="deployment target written to ARCHITECTURE.md")
    common(p)
    p.set_defaults(func=cmd_project)

    p = sub.add_parser("feature", help="coordinator + route + flow + list/detail screens (+ tests)")
    p.add_argument("name")
    p.add_argument("--src", required=True)
    p.add_argument("--entity", help="domain entity the feature lists (default Item)")
    p.add_argument("--with-domain", action="store_true", help="also create the entity's Domain, Data and mock files")
    p.add_argument("--tests")
    p.add_argument("--module", help="app module for @testable import in tests")
    common(p)
    p.set_defaults(func=cmd_feature)

    p = sub.add_parser("screen", help="one more screen (or VIP scene) inside a feature")
    p.add_argument("name")
    p.add_argument("--feature", required=True)
    p.add_argument("--src", required=True)
    p.add_argument("--entity", help="entity the screen loads by ID (default Item)")
    common(p)
    p.set_defaults(func=cmd_screen)

    args = parser.parse_args()
    if not TEMPLATES.exists():
        sys.exit(f"scaffold: templates not found at {TEMPLATES}")
    args.func(args)


if __name__ == "__main__":
    main()
