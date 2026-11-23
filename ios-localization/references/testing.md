# Testing localisability without translations

Three layers, cheapest first. Run all three before calling a screen done.

## 1. Static: lint (seconds)

```bash
python3 scripts/l10n_lint.py                 # everything
python3 scripts/l10n_lint.py --only S,F      # strings + formatting: must be zero errors
python3 scripts/l10n_lint.py --only T,L      # typography + layout: places to look in the matrix
python3 scripts/l10n.py audit                # catalog: comments, key names, placeholders, plurals
```

Lint findings are leads, not verdicts. Fix errors; for warnings, check the screen in the matrix and either fix or add `// l10n-lint:ignore <reason>`.

## 2. Canvas: previews (instant feedback while building)

`templates/LocalizationPreviews.swift` adds `.l10nStress(_:)`:

```swift
#Preview("Default") { TripView(model: .mock) }
#Preview("AX5") { TripView(model: .mock).l10nStress(.ax5) }
#Preview("RTL") { TripView(model: .mock).l10nStress(.rightToLeft) }
#Preview("SE + AX3", traits: .fixedLayout(width: 375, height: 667)) { TripView(model: .mock).l10nStress(.ax3) }
```

The canvas variants menu also has **Dynamic Type Variants** to see every size at once.

## 3. Simulator: the matrix (real app, real text engine)

```bash
scripts/l10n_matrix.sh trip -screen Trip -mock YES
open artifacts/l10n/trip/index.html
```

Default combos on the smallest iPhone: `l:base l:bounded l:double l:rtl ax3:base ax5:base`. Read each PNG and match problems with `layout-fixes.md`.

What each mode reveals:

| Mode | Launch arguments | Finds |
|---|---|---|
| `bounded` | `-NSSurroundLocalizedStrings YES` | Text *without* `[# #]` isn't localized; `[#` without `#]` is truncated |
| `double` | `-NSDoubleLocalizedStrings YES` | Layouts that can't take long languages |
| `accented` | `-NSAccentuateLocalizedStrings YES` | Clipped ascenders/descenders, fonts missing glyphs |
| `rtl` | `-AppleTextDirection YES -NSForceRightToLeftWritingDirection YES` | Non-mirrored layout, left/right assumptions |
| `lang-de` | `-AppleLanguages (de) -AppleLocale de` | Real translations once they exist |

Text sizes are set per simulator with `xcrun simctl ui <device> content_size <size>` and reset to `large` when the script ends.

The same flags work in Xcode: **Scheme › Run › Options › App Language** (Double-Length, Right-to-Left, Accented, Bounded pseudolanguages) and **Arguments Passed on Launch**.

## 4. Optional: unit tests for the plumbing

```swift
import Testing
@testable import App

struct L10nTests {
    @Test func everyCommonStringHasEnglish() {
        let resources: [LocalizedStringResource] = [L10n.Common.cancel, L10n.Common.retry, L10n.Common.errorTitle]
        for r in resources {
            #expect(!String(localized: r).isEmpty)
            #expect(String(localized: r) != r.key)   // resolved, not the raw key
        }
    }

    @Test func pluralVariantsResolve() {
        // "1 nights" until the catalog has Vary by Plural for example.nights
        #expect(String(localized: L10n.Example.nights(1)) == "1 night")
        #expect(String(localized: L10n.Example.nights(3)) == "3 nights")
    }
}
```

The plural test only passes once the catalog has "Vary by Plural" for that key - which is the point. Run tests with the simulator in English.

## Done criteria (per screen)

- [ ] `l10n_lint.py --only S,F` clean for the screen's files
- [ ] `bounded`: every string bracketed, none truncated (or truncation is intentional and commented)
- [ ] `double` and `ax5`: nothing clipped or overlapping; everything reachable by scrolling
- [ ] `rtl`: mirrored correctly; media/logos not mirrored
- [ ] Preview variants AX5 + RTL compile and look right
