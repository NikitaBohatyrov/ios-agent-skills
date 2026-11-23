---
name: ios-localization
description: Make a SwiftUI iPhone app translation-ready without translating yet - String Catalog, typed L10n keys, FormatStyle and Dynamic Type-proof layouts - then stress-test screens with pseudo-languages, right-to-left and AX text sizes and fix what breaks. Use for localisation, i18n, hard-coded strings, translations, Dynamic Type, truncation or right-to-left support.
---

# iOS Localisation Architecture (SwiftUI, iOS 26, iPhone portrait)

**Make every string, number and layout ready for any language and any text size - then prove it with pseudo-languages, before a single translation exists.**

Localisation fails in three places: strings that never reach the catalog, values formatted by hand, and layouts that only fit English at the default size. This skill builds the architecture that prevents all three, keeps English as the only language for now, and gives a one-command path for translations later.

## Workflow

1. **Read the project first.** Deployment target, device family, orientation, existing strings (`grep -rn 'Text("' --include=*.swift`), existing fonts and design tokens, any `.strings`/`.xcstrings` files, default actor isolation. Then run `python3 scripts/l10n.py doctor`. Fix its FIX lines in Xcode, not in `project.pbxproj`: iOS 26.0, iPhone only, Portrait only, Use Compiler to Extract Swift Strings = Yes, String Catalogs preferred.
2. **Lay the foundation** (copy from `templates/`, adapt names):
   - `python3 scripts/l10n.py init` → `<App>/Localization/Localizable.xcstrings` (English only).
   - `L10n.swift` → `<App>/Localization/`. Delete its `Example` enum once real features exist.
   - `Typography.swift` and `AdaptiveLayouts.swift` → `DesignSystem/`. Set `Typography.family` if the design uses a custom font.
   - `Formatting.swift` → `Support/`.
   - `LocalizationPreviews.swift` → anywhere under `#if DEBUG`.
3. **Move every string into `L10n`.** Run `python3 scripts/l10n_lint.py --only S,F`, then work through it file by file: semantic key, English `defaultValue`, a comment for translators, placeholders as typed interpolations, and FormatStyle for numbers, dates and money. Build once; Xcode fills the catalog. Then run `python3 scripts/l10n.py audit` until it shows no errors. Commit.
4. **Make type and layout elastic.** `python3 scripts/l10n_lint.py --only T,L` lists fixed font sizes, fixed frames, single-line limits, left/right assumptions and directional symbols. Replace them with `Typography` roles, `AdaptiveStack`, `LabeledValueRow`, `ScrollIfNeeded`, `ScaledIcon` and `@ScaledMetric`. Commit.
5. **Stress every screen.** `scripts/l10n_matrix.sh <label> -screen <Name> -mock YES` (needs the DEBUG screen router and scripts from `ios-sim-verify`). Read the PNGs, match each problem in `references/layout-fixes.md`, fix, re-run. Add `.l10nStress(.ax5)` and `.rightToLeft` previews to complex views.
6. **Stop before translating.** Add no languages. When translations arrive, follow `references/translations.md`: `l10n.py export de` → translator → `l10n.py import de file.csv` → add the language in Xcode → matrix with `lang-de`.
7. **Report** (see Output).

## Pick by the job

| Job | Approach | Reference | Template / script |
|---|---|---|---|
| Set up the architecture | Catalog + typed `L10n` keys with defaultValue + compiler extraction | `architecture.md` | `L10n.swift`, `l10n.py init`, `l10n.py doctor` |
| Find strings that bypass localisation | Static lint + `bounded` pseudo-language | `testing.md` | `l10n_lint.py --only S`, `l10n_matrix.sh` |
| Numbers, dates, money, units, lists | FormatStyle, explicit currency code | `architecture.md` | `Formatting.swift` |
| Plurals ("1 night / 3 nights") | `Int` interpolation → catalog Vary by Plural | `architecture.md` | `L10n.Example.nights` |
| Text sizes up to AX5 | Text styles, `relativeTo:`, `@ScaledMetric`, restacking | `layout-fixes.md` | `Typography.swift`, `AdaptiveLayouts.swift` |
| Long languages (+30-40%) | Wrap, `ViewThatFits`, no fixed widths/heights | `layout-fixes.md` | `double` mode |
| Right-to-left | leading/trailing, `.forward/.backward` symbols, no x-offsets | `layout-fixes.md` | `rtl` mode, `.l10nStress(.rightToLeft)` |
| Take translations later | CSV/JSON import with placeholder validation, or XLIFF | `translations.md` | `l10n.py export / import / status` |

## Defaults

- Development language English (`en`); no other languages until real translations exist.
- iOS 26.0, iPhone only, portrait only. Check the smallest iPhone (375 pt wide) and the largest (440 pt).
- Keys `feature.element[.qualifier]`; every key has a comment; English lives in `defaultValue`.
- `L10n` members return `LocalizedStringResource`; views use `Text(L10n…)`, other code uses `String(localized:)`.
- Fonts come only from `Typography`. Spacing next to text is `@ScaledMetric`; outer margins stay fixed.
- Dynamic Type is never capped for content. Cap only bars and chips that can't grow, with `.accessibilityShowsLargeContentViewer()`.
- Matrix default: smallest iPhone, `l:base l:bounded l:double l:rtl ax3:base ax5:base`.

## Rules

1. **Never concatenate localized pieces.** Word order changes between languages. Use one key with placeholders. *Why: "from \(a) to \(b)" becomes "\(b)-ból \(a)-ba" in some languages.*
2. **One key per place and meaning**, even when the English matches. *Why: the same English word often needs different translations in different contexts.*
3. **Values go in as values.** Pass `Int`/`Double`/`Date`, or a string already formatted with FormatStyle, never a number baked into a sentence. *Why: plural rules, digits and separators belong to the locale.*
4. **Keep user content out of the catalog.** Names, addresses and API text use `Text(verbatim:)` or a plain `String`. *Why: translating them is wrong, and they inflate the catalog.*
5. **Grow, then wrap, then restack, then scroll; never shrink.** `minimumScaleFactor` is only for short numbers. *Why: shrinking defeats the user's chosen size.*
6. **No left/right.** Use leading/trailing and forward/backward. Mirror custom directional images only; never mirror media, logos or phone numbers.
7. **Don't hand-edit `project.pbxproj` or `.xcstrings` structure.** Settings go through Xcode; the catalog goes through Xcode (build) or `l10n.py`. *Why: both files are machine-owned, and broken JSON or pbxproj stops the build.*
8. **Comments are mandatory.** `l10n.py audit` treats a missing comment as an error. *Why: translators see nothing but the key, the English and the comment.*
9. **Accessibility labels are strings too.** They go through `L10n` like everything else.

## Output

Report: doctor result; the number of strings moved into `L10n` and the catalog key count; lint errors left (should be 0 for S/F); screens run through the matrix with the problems found and fixed (`before → after`); any intentional exceptions (`l10n-lint:ignore`, capped Dynamic Type) with reasons; and the next step for translations (`l10n.py export <lang>`).
