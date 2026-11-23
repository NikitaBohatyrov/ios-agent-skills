# Localisation architecture (iOS 26, Xcode 26+)

## The shape

```
App/
├── Localization/
│   ├── L10n.swift               typed keys: one enum per feature, English in defaultValue
│   ├── L10n+<Feature>.swift     optional split once a feature passes ~30 strings
│   ├── Localizable.xcstrings    String Catalog: filled by Xcode on build, translations land here
│   └── InfoPlist.xcstrings      only when needed: app name, permission prompts
├── DesignSystem/
│   ├── Typography.swift         every font scales with Dynamic Type
│   └── AdaptiveLayouts.swift    AdaptiveStack, LabeledValueRow, ScrollIfNeeded, ScaledIcon
└── Support/Formatting.swift     DisplayFormat: FormatStyle helpers (money, dates, units, lists)
```

Data flow for one string:

```
L10n.Trip.nights(3)  ──build──▶  Localizable.xcstrings   ──translators──▶  de / fr / ar values
 key + English + comment         "trip.nights": "%lld nights"               (l10n.py import / XLIFF)
        │                                                                          │
        └──────────── Text(L10n.Trip.nights(3)) at runtime ◀── Bundle lookup ◀──────┘
                      (missing translation → English defaultValue, never the raw key)
```

## Decisions and why

| Decision | Why | Alternative and when to switch |
|---|---|---|
| **String Catalog** (`.xcstrings`) as the only translation store | Apple's current format: one JSON file per table holding every language, plural and device variations, translation state, comments; Xcode keeps it in sync with code | Legacy `.strings`/`.stringsdict` only for existing projects mid-migration |
| **Semantic keys** (`trip.nights`) with **English `defaultValue` in code** | Copy can be reworded without breaking translations; reviewers read real English in code; a half-translated language falls back to English, not the key | Xcode 26 **generated symbols** (manual keys in the catalog → `Text(.tripNights)`): good for multi-module apps, but a partially translated language shows the raw key (Apple forum thread 815229) and the copy lives only in the catalog. Both can coexist; don't define the same key both ways |
| **Typed accessors** (`L10n.Feature.member`) returning `LocalizedStringResource` | Compile-time checked, autocompletes, arguments are typed (`Int` → plural-aware `%lld`), `Sendable`, resolves lazily in the view's locale | `Text("Literal")` extraction - fastest to write, fine for prototypes; the lint flags them so they don't ship |
| **Compiler extraction** (`SWIFT_EMIT_LOC_STRINGS = YES`) | No manual key management: build = catalog in sync; removed keys turn *stale* | Manual catalog editing |
| **FormatStyle** for every number, date, unit, list, name | Locale digits, separators, word order, units, calendars | Never `DateFormatter.dateFormat`, never `"$\(x)"` |
| **Plurals in the catalog** ("Vary by Plural") | Languages have 1-6 plural forms (CLDR); code passes the number only | `^[\(n) night](inflect: true)` automatic grammar agreement works for English, French, German, Italian, Portuguese, Spanish - useful as a stopgap, not a replacement |
| **Copy only in the presentation layer** | Models and services return data and typed errors; views/view models map them to `L10n` | Strings in models make tests and translation harder |
| **`.leading`/`.trailing`, `.forward`/`.backward` symbols** | Free right-to-left support | - |

## Key naming

- `<feature>.<element>[.<qualifier>]`, lowerCamelCase segments: `home.title`, `trip.nights`, `checkout.payButton`, `common.error.offline`, `onboarding.page2.body`.
- Name the **meaning and place**, not the words: `trip.deleteConfirm.title`, not `areYouSure`.
- One key per place, even when English is identical: "Open" (a door) and "Open" (a file) translate differently. `common.*` only for truly generic UI (Cancel, Done, Retry).
- Accessibility strings get their own keys: `trip.share.a11yLabel`.
- Never reuse a key for different copy. Change the key when the *meaning* changes; keep it when only wording changes.

## Comments (translators see nothing else)

Say where it appears, what kind of UI element it is, what each placeholder holds, and any length limit: `"Button on the booking summary that pays for the trip. Max ~20 characters."` `"%1$@ is the departure city, %2$@ the arrival city."`

## Placeholders

| Swift interpolation | Catalog specifier | Notes |
|---|---|---|
| `\(name)` (String) | `%@` | |
| `\(count)` (Int) | `%lld` | enables Vary by Plural |
| `\(rating)` (Double) | `%lf` | prefer formatting first, pass String |
| two or more | `%1$@ %2$@` | translators may reorder; comment each |

Pass values, not sentences: `L10n.Trip.total(DisplayFormat.price(…))` is fine, `L10n.Trip.total + price` is not.

## What lives where

- `Text`, `Button`, `Label`, `navigationTitle`, `alert`, `accessibilityLabel`: take `Text(L10n…)`.
- View models: expose `LocalizedStringResource` (or values the view formats), not `String`, so previews and tests can switch locale.
- Notifications, App Intents, widgets, Live Activities: `LocalizedStringResource` is the native type; resolve with `String(localized:)` only at the boundary.
- User content (names, places from the API): `Text(verbatim:)` or a plain `String` - never through the catalog.
- Permission prompts and the app's display name: `InfoPlist.xcstrings` (add when the first translation arrives).
- Swift packages: `defaultLocalization: "en"` in `Package.swift`, catalog as a processed resource, and `bundle: #bundle` (Xcode 26) or `.atURL(Bundle.module.bundleURL)` on `LocalizedStringResource`.
- With Default Actor Isolation = MainActor (new Xcode 26 projects), `L10n` is main-actor. That's intended: copy belongs to presentation. Mark a member `nonisolated` if a background service genuinely needs it.

## Not localising yet

The development language is English and stays the only language until translations exist. Do **not** add languages "for later": an empty language ships as English-with-holes and App Store lists it as supported. The architecture is ready when: `l10n.py doctor` is green, `l10n_lint.py --only S,F` has no errors, `l10n.py audit` has no errors, and the matrix (`bounded` mode) shows every string bracketed.
