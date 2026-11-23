#!/usr/bin/env python3
"""
l10n_lint.py - find code that will break when the app is translated, set to a large text size,
or shown right-to-left. Static, fast, heuristic: every finding is a place to LOOK, with a fix hint.

  python3 scripts/l10n_lint.py                 scan the app sources (auto-detected)
  python3 scripts/l10n_lint.py App/Features    scan a folder or file
  python3 scripts/l10n_lint.py --only S,T      only string (S) and type (T) rules
  python3 scripts/l10n_lint.py --json          machine-readable output
  python3 scripts/l10n_lint.py --strict        exit 1 if any error-level finding

Rule groups: S = strings/localisation, F = formatting (dates, numbers, currency),
T = typography / Dynamic Type, L = layout (truncation, fixed sizes, RTL).
Silence one line with a trailing comment:  // l10n-lint:ignore  (say why next to it).
Skips: L10n.swift, *Tests*, Preview/Mock/Debug files, build output.
"""

import argparse
import json
import os
import re
import sys

UI_CALLS = (r"Text|Button|Label|Toggle|TextField|SecureField|Section|Picker|Menu|Link|NavigationLink|"
            r"Stepper|DatePicker|ContentUnavailableView|ProgressView|Tab|LabeledContent|GroupBox|DisclosureGroup|ShareLink")
UI_MODIFIERS = (r"navigationTitle|navigationSubtitle|alert|confirmationDialog|accessibilityLabel|accessibilityHint|"
                r"accessibilityValue|help|badge|searchable|tabItem|toolbarTitleMenu")
# a string literal that contains at least one letter
LETTERS_LIT = r'"(?=[^"\n]*[A-Za-z])(?:[^"\\\n]|\\.)*"'

RULES = [
    # id, severity, regex, message, fix
    ("S1", "error", re.compile(r"\b(?:" + UI_CALLS + r")\(\s*" + LETTERS_LIT),
     "UI string written inline", "move it to L10n.<Feature> with a semantic key, defaultValue and comment"),
    ("S1", "error", re.compile(r"\.(?:" + UI_MODIFIERS + r")\(\s*" + LETTERS_LIT),
     "UI string written inline in a modifier", "use Text(L10n.<Feature>.<key>) / the LocalizedStringResource overload"),
    ("S1", "error", re.compile(r"\bprompt:\s*" + LETTERS_LIT),
     "prompt text written inline", "prompt: Text(L10n...)"),
    ("S2", "error", re.compile(r"(String\(localized:[^)]*\)|L10n\.[\w.]+(?:\([^)]*\))?)\s*\+\s*[\"A-Za-z(]|"
                               r"[\")]\s*\+\s*(String\(localized:|L10n\.)"),
     "localized pieces concatenated", "one key with placeholders: defaultValue: \"\\(a) of \\(b)\" - word order differs per language"),
    ("S3", "warn", re.compile(r"\bString\(format:"),
     "String(format:) isn't extracted and ignores plural rules", "String(localized: L10n...) with typed interpolation"),
    ("S4", "warn", re.compile(r"\bNSLocalizedString\("),
     "legacy NSLocalizedString", "L10n + LocalizedStringResource"),
    ("S5", "error", re.compile(r"\.(?:uppercased|lowercased)\(\)|\.capitalized\b"),
     "case change in code is not locale-aware for UI text", ".textCase(.uppercase) on the view, or uppercased(with: locale)"),
    ("S6", "warn", re.compile(r'"[^"\n]*\\\([^)]*\)\s+[a-z]+s\b[^"\n]*"'),
     "plural built into a literal (\"\\(n) items\")", "L10n function taking Int; vary by plural in the catalog"),
    ("S7", "info", re.compile(r"\bText\(\s*[a-z_][\w.]*\s*\)"),
     "Text(variable): fine if it's LocalizedStringResource; if it's user data use Text(verbatim:)",
     "make the type explicit"),
    ("F1", "warn", re.compile(r"\bdateFormat\s*=|\bDateFormatter\(\)"),
     "fixed date format / DateFormatter", "Text(date, format: .dateTime...) or date.formatted(...)"),
    ("F2", "warn", re.compile(r"\bNumberFormatter\(\)"),
     "NumberFormatter", "value.formatted(.number / .percent / .currency(code:))"),
    ("F3", "error", re.compile(r'"[^"\n]*(?:[$€£¥₴₽]\s*\\\(|\\\([^)]*\)\s*[$€£¥₴₽])'),
     "currency symbol hard-coded next to a number", "amount.formatted(.currency(code: \"EUR\"))"),
    ("F4", "warn", re.compile(r'\bLocale\(identifier:\s*"'),
     "hard-coded locale", "use Locale.current / @Environment(\\.locale)"),
    ("F5", "warn", re.compile(r'"%(?:\.\d)?[df]"|\\\([^)]*\.description\)'),
     "raw number formatting", "value.formatted() - locale digits, separators"),
    ("T1", "error", re.compile(r"\.font\(\s*\.system\(\s*size:"),
     "fixed font size ignores Dynamic Type", ".font(.body) text styles, or .system(.body, design:, weight:)"),
    ("T2", "error", re.compile(r"\.custom\((?![^)\n]*relativeTo)[^)\n]*\bsize:"),
     "custom font without relativeTo: does not scale", "Font.custom(name, size: 17, relativeTo: .body)"),
    ("T3", "warn", re.compile(r"\bUIFont\.(?:systemFont|boldSystemFont)\(ofSize:"),
     "UIKit fixed font size", "UIFont.preferredFont(forTextStyle:) / UIFontMetrics"),
    ("T4", "info", re.compile(r"\.dynamicTypeSize\("),
     "Dynamic Type is capped here", "only cap chrome that can't grow (tab bars, badges); add a comment why"),
    ("L1", "warn", re.compile(r"\.frame\([^)]*\bheight:\s*\d"),
     "fixed height - text clips at large sizes", "minHeight:, padding, or @ScaledMetric"),
    ("L2", "info", re.compile(r"\.frame\([^)]*\bwidth:\s*\d{2,}"),
     "fixed width - long translations truncate", "maxWidth:, flexible layout, or @ScaledMetric for icons"),
    ("L3", "warn", re.compile(r"\.lineLimit\(\s*1\s*\)"),
     "single line - German/Finnish run 30-40% longer", "allow 2+ lines, .lineLimit(1...2), or ViewThatFits"),
    ("L4", "warn", re.compile(r"\.minimumScaleFactor\("),
     "shrinking text defeats Dynamic Type", "only for short numbers; otherwise wrap or restack"),
    ("L5", "error", re.compile(r"\.padding\(\s*\.(?:left|right)\b|edges:\s*\.(?:left|right)\b|\.(?:left|right)Anchor"),
     "left/right instead of leading/trailing - wrong in RTL", ".leading / .trailing"),
    ("L6", "error", re.compile(r"\b(?:NSTextAlignment|TextAlignment)\.(?:left|right)\b|\.textAlignment\s*=\s*\.(?:left|right)\b"),
     "absolute text alignment", ".natural / .leading"),
    ("L7", "warn", re.compile(r"\.offset\(\s*x:"),
     "horizontal offset is not mirrored in RTL", "padding/alignment, or flip with layoutDirection"),
    ("L8", "warn", re.compile(r'systemName:\s*"(?:chevron|arrow)\.(?:left|right)\b|systemImage:\s*"(?:chevron|arrow)\.(?:left|right)\b'),
     "directional SF Symbol that won't mirror", "chevron.forward / chevron.backward (auto-mirror in RTL)"),
    ("L9", "info", re.compile(r"\bUIScreen\.main\b"),
     "layout from screen size", "containerRelativeFrame / GeometryReader / ViewThatFits"),
    ("L10", "warn", re.compile(r"\.fixedSize\(\s*\)"),
     "fixedSize() on both axes stops wrapping", ".fixedSize(horizontal: false, vertical: true)"),
]

SKIP_FILE = re.compile(
    r"(^|/)(L10n|LocalizationPreviews|DebugLaunch)\.swift$"      # the localisation layer itself
    r"|(^|/)[^/]*(Preview|Mock)[^/]*\.swift$"                    # preview / mock files
    r"|(^|/)[^/]*Tests(/|$)|Tests?\.swift$"                      # test targets and test files
)
SKIP_DIRS = {".git", "build", "DerivedData", "Pods", ".build", "artifacts", "design", "scripts", "docs"}
IGNORE = "l10n-lint:ignore"


def strip_comments(line):
    # drop // comments that are not inside string literals (good enough for Swift UI code)
    out, in_str, i = [], False, 0
    while i < len(line):
        c = line[i]
        if c == '"' and (i == 0 or line[i - 1] != "\\"):
            in_str = not in_str
        if not in_str and line.startswith("//", i):
            break
        out.append(c)
        i += 1
    return "".join(out)


def find_sources(root):
    files = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS and not d.endswith((".xcodeproj", ".xcassets", ".xcstrings"))]
        for f in fn:
            path = os.path.join(dp, f)
            if f.endswith(".swift") and not SKIP_FILE.search(os.path.relpath(path, root)):
                files.append(path)
    return sorted(files)


def default_root():
    return os.getcwd()


def scan(paths, only):
    findings = []
    for path in paths:
        try:
            lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        preview_depth = 0
        for n, raw in enumerate(lines, 1):
            if preview_depth > 0 or raw.strip().startswith("#Preview"):
                preview_depth = max(0, preview_depth + raw.count("{") - raw.count("}"))
                continue
            if IGNORE in raw:
                continue
            line = strip_comments(raw)
            if not line.strip():
                continue
            seen = set()
            for rid, sev, rx, msg, fix in RULES:
                if only and rid[0] not in only:
                    continue
                if rid in seen:
                    continue
                if rx.search(line):
                    seen.add(rid)
                    findings.append({"file": path, "line": n, "rule": rid, "severity": sev,
                                     "message": msg, "fix": fix, "code": raw.strip()[:140]})
    return findings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--only", default="", help="rule groups, e.g. S,L")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--no-info", action="store_true", help="hide info-level findings")
    args = ap.parse_args()
    only = {g.strip().upper() for g in args.only.split(",") if g.strip()}
    root = default_root()
    files = []
    for p in args.paths or [root]:
        files += [p] if os.path.isfile(p) else find_sources(p)
    findings = scan(files, only)
    if args.no_info:
        findings = [f for f in findings if f["severity"] != "info"]
    if args.json:
        print(json.dumps(findings, indent=1))
    else:
        order = {"error": 0, "warn": 1, "info": 2}
        findings.sort(key=lambda f: (order[f["severity"]], f["rule"], f["file"], f["line"]))
        current = None
        for f in findings:
            head = "%s %s - %s -> %s" % (f["severity"].upper(), f["rule"], f["message"], f["fix"])
            if head != current:
                print("\n" + head)
                current = head
            print("  %s:%d  %s" % (os.path.relpath(f["file"], root), f["line"], f["code"]))
        counts = {s: sum(1 for f in findings if f["severity"] == s) for s in ("error", "warn", "info")}
        print("\n%d files scanned: %d errors, %d warnings, %d notes" % (len(files), counts["error"], counts["warn"], counts["info"]))
    if args.strict and any(f["severity"] == "error" for f in findings):
        sys.exit(1)


if __name__ == "__main__":
    main()
