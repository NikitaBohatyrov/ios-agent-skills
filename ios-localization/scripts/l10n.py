#!/usr/bin/env python3
"""
l10n.py - String Catalog (.xcstrings) tool for a translation-ready iOS app.

The catalog is the single store for translations. Code owns the keys and the English
copy (L10n.swift + defaultValue); Xcode extracts them into the catalog on build. This tool
moves translations in and out of the catalog without opening Xcode, and checks that the
project is set up for localisation.

  l10n.py init                       create Localizable.xcstrings in the app folder (English only)
  l10n.py doctor                     check build settings: iOS 26, iPhone-only, portrait, extraction...
  l10n.py status                     languages, counts per state, stale/missing keys
  l10n.py audit [--strict]           catalog lint: comments, key names, placeholders, plurals
  l10n.py export de [--format csv|json] [--all] [--out FILE]
                                     translator template for a language (missing + needs-review rows)
  l10n.py import de FILE [--review] [--dry-run]
                                     merge translations from CSV/JSON back into the catalog
  l10n.py languages                  plural categories per language (CLDR) used by export/import

Options common to all: --catalog PATH (default: the only Localizable.xcstrings under the project).
Writes JSON the way Xcode does (2-space indent, " : " separators, sorted keys) and keeps every
field it doesn't understand. Python 3.9+ stdlib only.
"""

import argparse
import csv
import json
import os
import re
import subprocess
import sys

SKIP_DIRS = {".git", "build", "DerivedData", "Pods", "node_modules", ".build", "artifacts", "design"}

# CLDR plural categories for cardinal numbers (what a translator must fill for "%lld ..." strings).
PLURALS = {
    "en": ["one", "other"], "de": ["one", "other"], "nl": ["one", "other"], "sv": ["one", "other"],
    "da": ["one", "other"], "nb": ["one", "other"], "fi": ["one", "other"], "el": ["one", "other"],
    "hu": ["one", "other"], "tr": ["one", "other"], "bg": ["one", "other"], "et": ["one", "other"],
    "es": ["one", "many", "other"], "fr": ["one", "many", "other"], "it": ["one", "many", "other"],
    "pt": ["one", "many", "other"], "pt-BR": ["one", "many", "other"], "pt-PT": ["one", "many", "other"],
    "ca": ["one", "many", "other"],
    "ru": ["one", "few", "many", "other"], "uk": ["one", "few", "many", "other"],
    "pl": ["one", "few", "many", "other"], "cs": ["one", "few", "many", "other"],
    "sk": ["one", "few", "many", "other"], "lt": ["one", "few", "many", "other"],
    "hr": ["one", "few", "other"], "sr": ["one", "few", "other"], "bs": ["one", "few", "other"],
    "ro": ["one", "few", "other"], "lv": ["zero", "one", "other"],
    "he": ["one", "two", "other"], "sl": ["one", "two", "few", "other"],
    "ar": ["zero", "one", "two", "few", "many", "other"], "cy": ["zero", "one", "two", "few", "many", "other"],
    "ja": ["other"], "zh-Hans": ["other"], "zh-Hant": ["other"], "zh-HK": ["other"], "ko": ["other"],
    "th": ["other"], "vi": ["other"], "id": ["other"], "ms": ["other"],
    "hi": ["one", "other"], "bn": ["one", "other"], "fa": ["one", "other"],
}

SPEC_RE = re.compile(
    r"%(?:(\d+)\$)?(?:\(([A-Za-z_][A-Za-z0-9_]*)\))?[-+ 0#']*(?:\d+|\*)?(?:\.(?:\d+|\*))?"
    r"(hh|h|ll|l|q|L|z|t|j)?([@dDiuUxXoOfFeEgGcCsSpaA%])"
)
KEY_RE = re.compile(r"^[a-z][A-Za-z0-9]*(\.[a-z][A-Za-z0-9]*)+$")


# ---------------------------------------------------------------- catalog io

def find_root():
    d = os.getcwd()
    while d != "/":
        if any(n.endswith((".xcodeproj", ".xcworkspace")) for n in os.listdir(d)):
            return d
        d = os.path.dirname(d)
    return os.getcwd()


def find_catalogs(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.endswith((".xcodeproj", ".xcassets"))]
        for f in filenames:
            if f.endswith(".xcstrings"):
                found.append(os.path.join(dirpath, f))
    return sorted(found)


def pick_catalog(path_arg):
    if path_arg:
        return path_arg
    cats = [c for c in find_catalogs(find_root()) if os.path.basename(c) == "Localizable.xcstrings"]
    if len(cats) == 1:
        return cats[0]
    if not cats:
        sys.exit("No Localizable.xcstrings found. Run: l10n.py init")
    sys.exit("Several Localizable.xcstrings found, pass --catalog:\n  " + "\n  ".join(cats))


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(path, data):
    text = json.dumps(data, indent=2, separators=(",", " : "), ensure_ascii=False, sort_keys=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")


# ---------------------------------------------------------------- catalog helpers

def source_lang(cat):
    return cat.get("sourceLanguage", "en")


def units(loc):
    """Yield (variationPath, stringUnit) for a localization entry. Path '' = plain value."""
    if not loc:
        return
    if "stringUnit" in loc:
        yield "", loc["stringUnit"]
    for vtype, cases in (loc.get("variations") or {}).items():
        for case, sub in cases.items():
            for p, u in units(sub):
                yield "%s.%s%s" % (vtype, case, ("." + p) if p else ""), u


def source_units(key, entry, src):
    loc = (entry.get("localizations") or {}).get(src)
    found = list(units(loc))
    if found:
        return found
    return [("", {"state": "translated", "value": key})]  # key-as-value entries (Text("Hello"))


def specs(value):
    out = []
    for m in SPEC_RE.finditer(value or ""):
        if m.group(4) == "%":
            continue
        t = m.group(4)
        t = {"i": "d", "u": "d", "D": "d", "U": "d", "F": "f", "E": "e", "G": "g", "S": "@", "s": "@"}.get(t, t)
        out.append(t)
    return sorted(out)


def specs_ok(value, source, variation):
    """Placeholders must match the source. Plural forms other than 'other' may drop the number
    (e.g. "One night"), so for them a subset of the source placeholders is accepted."""
    return specs_match(specs(value), specs(source), variation)


def specs_match(got, want, variation):
    if got == want:
        return True
    if variation.startswith("plural.") and not variation.startswith("plural.other"):
        remaining = list(want)
        for t in got:
            if t not in remaining:
                return False
            remaining.remove(t)
        return True
    return False


def set_unit(entry, lang, path, value, state):
    locs = entry.setdefault("localizations", {})
    node = locs.setdefault(lang, {})
    if not path:
        node.pop("variations", None)
        node["stringUnit"] = {"state": state, "value": value}
        return
    parts = path.split(".")
    node.pop("stringUnit", None)
    while parts:
        vtype, case = parts[0], parts[1]
        parts = parts[2:]
        node = node.setdefault("variations", {}).setdefault(vtype, {}).setdefault(case, {})
    node["stringUnit"] = {"state": state, "value": value}


def plural_cases(lang):
    return PLURALS.get(lang) or PLURALS.get(lang.split("-")[0]) or ["one", "other"]


def wanted_rows(cat, lang, include_all):
    """Rows a translator should fill for `lang`."""
    src = source_lang(cat)
    rows = []
    for key in sorted(cat.get("strings", {}), key=str.lower):
        entry = cat["strings"][key]
        if entry.get("shouldTranslate") is False or entry.get("extractionState") == "stale":
            continue
        target = {p: u for p, u in units((entry.get("localizations") or {}).get(lang))}
        src_all = source_units(key, entry, src)
        src_map = {p: u for p, u in src_all}
        for path, su in src_all:
            pairs = [(path, su)]
            if path.startswith("plural."):
                # expand to the TARGET language's plural categories; show the matching English form
                if not path.startswith("plural.other"):
                    continue
                rest = path[len("plural.other"):]
                pairs = []
                for c in plural_cases(lang):
                    p = "plural.%s%s" % (c, rest)
                    pairs.append((p, src_map.get(p) or su))
            for p, source_unit in pairs:
                cur = target.get(p) or {}
                state = cur.get("state", "")
                if include_all or state not in ("translated",):
                    rows.append({
                        "key": key, "variation": p, "comment": entry.get("comment", ""),
                        "source": source_unit.get("value", ""), "translation": cur.get("value", ""),
                        "state": state or "missing",
                    })
    return rows


# ---------------------------------------------------------------- commands

def cmd_init(args):
    root = find_root()
    target_dir = args.dir
    if not target_dir:
        candidates = [d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))
                      and not d.startswith(".") and d not in SKIP_DIRS
                      and not d.endswith((".xcodeproj", "Tests", "UITests")) and d not in ("docs", "scripts")]
        swift_dirs = [d for d in candidates if any(f.endswith(".swift") for _, _, fs in os.walk(os.path.join(root, d)) for f in fs)]
        if len(swift_dirs) != 1:
            sys.exit("Can't tell which folder is the app's source folder (%s). Pass --dir." % (", ".join(swift_dirs) or "none"))
        target_dir = os.path.join(root, swift_dirs[0], "Localization")
    os.makedirs(target_dir, exist_ok=True)
    path = os.path.join(target_dir, "Localizable.xcstrings")
    if os.path.exists(path):
        print("exists: " + os.path.relpath(path, root))
        return
    save(path, {"sourceLanguage": args.source, "strings": {}, "version": "1.0"})
    print("created " + os.path.relpath(path, root))
    print("Next: build once - Xcode fills it with every L10n key (Use Compiler to Extract Swift Strings).")


def cmd_status(args):
    path = pick_catalog(args.catalog)
    cat = load(path)
    src = source_lang(cat)
    strings = cat.get("strings", {})
    langs = sorted({l for e in strings.values() for l in (e.get("localizations") or {})} - {src})
    stale = [k for k, e in strings.items() if e.get("extractionState") == "stale"]
    no_translate = [k for k, e in strings.items() if e.get("shouldTranslate") is False]
    print("%s: %d keys, source '%s', version %s" % (os.path.relpath(path), len(strings), src, cat.get("version")))
    print("  stale (no longer in code): %d%s" % (len(stale), (" e.g. " + ", ".join(stale[:5])) if stale else ""))
    print("  shouldTranslate=false: %d" % len(no_translate))
    if not langs:
        print("  languages: none besides %s (not localised yet - that's fine)" % src)
    for lang in langs:
        rows = wanted_rows(cat, lang, include_all=True)
        counts = {}
        for r in rows:
            counts[r["state"]] = counts.get(r["state"], 0) + 1
        total = len(rows)
        done = counts.get("translated", 0)
        print("  %-8s %3d%%  %s" % (lang, int(100 * done / total) if total else 100,
                                    ", ".join("%s %d" % kv for kv in sorted(counts.items()))))
    regions = known_regions(find_root())
    if regions is not None:
        missing = [l for l in langs if l not in regions]
        print("  project knownRegions: %s" % ", ".join(regions))
        if missing:
            print("  ! not in the project yet: %s -> Project > Info > Localizations > + (keep existing files)" % ", ".join(missing))


def cmd_audit(args):
    path = pick_catalog(args.catalog)
    cat = load(path)
    src = source_lang(cat)
    problems = []
    for key, entry in sorted(cat.get("strings", {}).items()):
        if entry.get("shouldTranslate") is False:
            continue
        if entry.get("extractionState") == "stale":
            problems.append(("warn", key, "stale: no longer used in code - delete it in the catalog"))
            continue
        if not entry.get("comment"):
            problems.append(("error", key, "no translator comment - add comment: in L10n.swift"))
        if "." in key or key[:1].islower():
            if not KEY_RE.match(key):
                problems.append(("warn", key, "key doesn't follow feature.element camelCase segments"))
        else:
            problems.append(("error", key, "English text used as key - move this string into L10n with a semantic key"))
        src_units = source_units(key, entry, src)
        src_specs = {p: specs(u.get("value")) for p, u in src_units}
        plain = src_specs.get("") or (src_specs.get("plural.other") or [])
        for p, u in src_units:
            if not (u.get("value") or "").strip():
                problems.append(("error", key, "empty source value (%s)" % (p or "plain")))
        if any(t in ("d", "lld", "ld") for t in plain) and not any(p.startswith("plural.") for p, _ in src_units):
            if re.search(r"%(?:\d+\$)?(?:ll|l)?d\s+\w", (src_units[0][1].get("value") or "")):
                problems.append(("info", key, "number followed by a noun - consider Vary by Plural in the catalog"))
        for lang, loc in (entry.get("localizations") or {}).items():
            if lang == src:
                continue
            for p, u in units(loc):
                ref = src_specs.get(p) or src_specs.get("plural.other") or src_specs.get("") or []
                if u.get("value") and not specs_match(specs(u["value"]), ref, p):
                    problems.append(("error", key, "%s %s: placeholders %s != source %s" % (lang, p or "", specs(u["value"]), ref)))
            plural_paths = [p for p, _ in units(loc) if p.startswith("plural.")]
            if plural_paths and not any(p.startswith("plural.other") for p in plural_paths):
                problems.append(("error", key, "%s: plural variations without 'other'" % lang))
    order = {"error": 0, "warn": 1, "info": 2}
    problems.sort(key=lambda x: (order[x[0]], x[1]))
    for sev, key, msg in problems:
        print("%-5s %s: %s" % (sev.upper(), key, msg))
    errors = sum(1 for p in problems if p[0] == "error")
    print("\n%d keys, %d errors, %d warnings, %d notes" % (len(cat.get("strings", {})), errors,
          sum(1 for p in problems if p[0] == "warn"), sum(1 for p in problems if p[0] == "info")))
    if args.strict and errors:
        sys.exit(1)


def cmd_export(args):
    path = pick_catalog(args.catalog)
    cat = load(path)
    rows = wanted_rows(cat, args.lang, args.all)
    out = args.out or "translations-%s.%s" % (args.lang, args.format)
    if args.format == "json":
        payload = {"language": args.lang, "sourceLanguage": source_lang(cat),
                   "pluralCategories": plural_cases(args.lang),
                   "instructions": "Fill 'translation'. Keep every %@ / %lld / %1$@ placeholder. "
                                   "Rows with variation plural.<case> are plural forms for that CLDR category.",
                   "strings": rows}
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
    else:
        with open(out, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["key", "variation", "comment", "source", "translation", "state"])
            w.writeheader()
            w.writerows(rows)
    print("wrote %s: %d rows for '%s' (plural categories: %s)" % (out, len(rows), args.lang, ", ".join(plural_cases(args.lang))))


def read_rows(path):
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and "strings" in data and isinstance(data["strings"], list):
            return data["strings"]
        if isinstance(data, dict):  # simple {"key": "translation"} or {"key": {"plural.one": "...", ...}}
            rows = []
            for k, v in data.items():
                if isinstance(v, dict):
                    rows += [{"key": k, "variation": p, "translation": t} for p, t in v.items()]
                else:
                    rows.append({"key": k, "variation": "", "translation": v})
            return rows
        return data
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def cmd_import(args):
    path = pick_catalog(args.catalog)
    cat = load(path)
    src = source_lang(cat)
    strings = cat.get("strings", {})
    state = "needs_review" if args.review else "translated"
    applied, skipped, rejected = 0, [], []
    for row in read_rows(args.file):
        key = (row.get("key") or "").strip()
        value = row.get("translation")
        var = (row.get("variation") or "").strip()
        if not key or value is None or not str(value).strip():
            continue
        if key not in strings:
            skipped.append(key)
            continue
        entry = strings[key]
        src_map = dict(source_units(key, entry, src))
        ref = src_map.get(var) or src_map.get("plural.other") or src_map.get("") or {}
        if not specs_ok(value, ref.get("value"), var):
            rejected.append("%s%s: %s vs source %s" % (key, (" " + var) if var else "", specs(value), specs(ref.get("value"))))
            continue
        set_unit(entry, args.lang, var, str(value), state)
        applied += 1
    if not args.dry_run:
        save(path, cat)
    print("%s %d values into %s as '%s'%s" % ("would import" if args.dry_run else "imported", applied,
                                               args.lang, state, " (dry run)" if args.dry_run else ""))
    if skipped:
        print("skipped %d unknown keys (catalog is the source of truth): %s" % (len(skipped), ", ".join(sorted(set(skipped))[:10])))
    if rejected:
        print("REJECTED %d rows with placeholder mismatches:" % len(rejected))
        for r in rejected:
            print("  " + r)
    regions = known_regions(find_root())
    if regions is not None and args.lang not in regions:
        print("Next: add '%s' in Xcode > Project > Info > Localizations (choose to keep existing files)." % args.lang)
    print("Then check layouts in the real language: COMBOS=\"l:lang-%s ax3:lang-%s\" scripts/l10n_matrix.sh <label> -screen <Name> -mock YES"
          % (args.lang, args.lang))


def cmd_languages(_args):
    for lang, cases in sorted(PLURALS.items()):
        print("%-8s %s" % (lang, ", ".join(cases)))


# ---------------------------------------------------------------- doctor

def known_regions(root):
    projs = [os.path.join(root, d, "project.pbxproj") for d in os.listdir(root) if d.endswith(".xcodeproj")]
    if not projs or not os.path.isfile(projs[0]):
        return None
    text = open(projs[0], encoding="utf-8", errors="replace").read()
    m = re.search(r"knownRegions\s*=\s*\(([^)]*)\)", text)
    if not m:
        return None
    return [r.strip().strip('"') for r in m.group(1).split(",") if r.strip()]


def cmd_doctor(args):
    root = find_root()
    env = {}
    kit = os.path.join(root, ".kit.env")
    if os.path.isfile(kit):
        for line in open(kit):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                env[k] = v.strip('"')
    project = args.project or env.get("PROJECT")
    scheme = args.scheme or env.get("SCHEME")
    if not project:
        projs = [d for d in os.listdir(root) if d.endswith(".xcodeproj")]
        project = projs[0] if projs else None
    if not project:
        sys.exit("No .xcodeproj found; pass --project")
    cmd = ["xcodebuild", "-showBuildSettings", "-json", "-project", os.path.join(root, project)]
    if scheme:
        cmd += ["-scheme", scheme]
    cmd += ["-destination", "generic/platform=iOS Simulator"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        sys.exit("xcodebuild -showBuildSettings failed: %s" % e)
    entries = json.loads(out)
    app = next((e["buildSettings"] for e in entries if e["buildSettings"].get("WRAPPER_EXTENSION") == "app"), None)
    if app is None:
        sys.exit("No app target in build settings output")
    checks = [
        ("IPHONEOS_DEPLOYMENT_TARGET", lambda v: v == args.ios, args.ios,
         "Target > General > Minimum Deployments > iOS %s" % args.ios),
        ("TARGETED_DEVICE_FAMILY", lambda v: v == "1", "1 (iPhone)",
         "Target > General > Supported Destinations: keep only iPhone"),
        ("INFOPLIST_KEY_UISupportedInterfaceOrientations_iPhone", lambda v: v.strip() == "UIInterfaceOrientationPortrait",
         "UIInterfaceOrientationPortrait", "Target > General > Deployment Info > iPhone Orientation: Portrait only"),
        ("SWIFT_EMIT_LOC_STRINGS", lambda v: v == "YES", "YES",
         "Build Settings > Use Compiler to Extract Swift Strings = Yes"),
        ("LOCALIZATION_PREFERS_STRING_CATALOGS", lambda v: v == "YES", "YES",
         "Build Settings > Localization Prefers String Catalogs = Yes"),
        ("LOCALIZED_STRING_SWIFTUI_SUPPORT", lambda v: v in ("YES", ""), "YES",
         "Build Settings > Localized String SwiftUI Support = Yes"),
        ("DEVELOPMENT_LANGUAGE", lambda v: v in ("en", "English", ""), "en",
         "Project > Info > Localizations: Development Language = English"),
    ]
    bad = 0
    print("Target %s (%s)" % (app.get("TARGET_NAME"), app.get("PRODUCT_BUNDLE_IDENTIFIER")))
    for key, ok, want, fix in checks:
        val = app.get(key, "")
        good = ok(val)
        bad += 0 if good else 1
        print("  %s %-55s %-32s%s" % ("OK " if good else "FIX", key, val or "(unset)",
                                      "" if good else "  want %s -> %s" % (want, fix)))
    sym = app.get("STRING_CATALOG_GENERATE_SYMBOLS")
    if sym is not None:
        print("  ·   %-55s %s (fine either way; L10n uses defaultValue keys, not generated symbols)"
              % ("STRING_CATALOG_GENERATE_SYMBOLS", sym))
    cats = find_catalogs(root)
    print("  %s String Catalogs: %s" % ("OK " if cats else "FIX", ", ".join(os.path.relpath(c, root) for c in cats) or "none -> l10n.py init"))
    regions = known_regions(root)
    if regions is not None:
        print("  ·   knownRegions: %s" % ", ".join(regions))
    l10n_swift = [os.path.join(dp, f) for dp, dn, fs in os.walk(root) for f in fs if f == "L10n.swift"
                  and not any(s in dp for s in ("/build/", "/.git/", "DerivedData"))]
    print("  %s L10n.swift: %s" % ("OK " if l10n_swift else "FIX", ", ".join(os.path.relpath(p, root) for p in l10n_swift)
                                 or "missing -> copy ios-localization/templates/L10n.swift into the app"))
    if bad or not cats or not l10n_swift:
        print("\nFix the FIX lines in Xcode (don't hand-edit project.pbxproj), then rerun doctor.")
        sys.exit(1)
    print("\nAll good.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalog", help="path to a .xcstrings file")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--dir", help="folder for Localizable.xcstrings (default <App>/Localization)")
    p.add_argument("--source", default="en")
    sub.add_parser("status")
    p = sub.add_parser("audit")
    p.add_argument("--strict", action="store_true", help="exit 1 on errors")
    p = sub.add_parser("export")
    p.add_argument("lang")
    p.add_argument("--format", choices=["csv", "json"], default="csv")
    p.add_argument("--all", action="store_true", help="include already translated rows")
    p.add_argument("--out")
    p = sub.add_parser("import")
    p.add_argument("lang")
    p.add_argument("file")
    p.add_argument("--review", action="store_true", help="mark imported values needs_review instead of translated")
    p.add_argument("--dry-run", action="store_true")
    sub.add_parser("languages")
    p = sub.add_parser("doctor")
    p.add_argument("--project")
    p.add_argument("--scheme")
    p.add_argument("--ios", default="26.0")
    args = ap.parse_args()
    {"init": cmd_init, "status": cmd_status, "audit": cmd_audit, "export": cmd_export,
     "import": cmd_import, "languages": cmd_languages, "doctor": cmd_doctor}[args.cmd](args)


if __name__ == "__main__":
    main()
