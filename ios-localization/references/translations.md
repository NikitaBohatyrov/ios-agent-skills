# Taking translations in (when they exist)

The code never changes for a new language. Translations go into the String Catalog, the language is
added to the project, and the matrix checks layouts in that language.

## Path A - CSV/JSON (fast: spreadsheets, agencies, LLM drafts)

```bash
python3 scripts/l10n.py export de                 # translations-de.csv: rows still missing / needing review
python3 scripts/l10n.py export de --format json   # same, JSON with plural categories and instructions
# translator fills the "translation" column / field
python3 scripts/l10n.py import de translations-de.csv --dry-run   # validate first
python3 scripts/l10n.py import de translations-de.csv             # state = translated
python3 scripts/l10n.py import de llm-draft.json --review         # state = needs_review (machine drafts)
python3 scripts/l10n.py status
```

Columns: `key, variation, comment, source, translation, state`.

- `variation` is empty for plain strings. Plural strings get one row per CLDR category of the *target* language (`plural.one`, `plural.few`, `plural.many`, `plural.other`…). `l10n.py languages` lists them.
- The import rejects any row whose placeholders don't match the English (`%@`, `%lld`, `%1$@`), except that non-`other` plural forms may drop the number ("Eine Nacht").
- Unknown keys are skipped: the catalog (fed by `L10n.swift`) is the source of truth.
- Also accepted: a flat JSON map `{"trip.nights": {"plural.one": "%lld Nacht", "plural.other": "%lld Nächte"}, "home.title": "Guten Morgen"}`.

## Path B - XLIFF / .xcloc (agencies and TMS tools)

```bash
xcodebuild -exportLocalizations -project App.xcodeproj -localizationPath ./Localizations -exportLanguage de
# send Localizations/de.xcloc; get it back translated
xcodebuild -importLocalizations -project App.xcodeproj -localizationPath ./Localizations/de.xcloc
```

This path also adds the language to the project for you. Comments travel with the strings (`from="auto-generated"` marks Xcode-written ones).

## Path C - Xcode's own tools

- Xcode 26: right-click rows → **Generate Comment** writes translator comments from usage context.
- Xcode 27: in the catalog, add a language and choose **Generate Translations** for machine drafts; review them before shipping. Treat them like `--review` imports.

## After importing a language

1. Add it to the project if Path A was used: **Project › Info › Localizations › +**, choose the language, keep existing files. (`l10n.py status` warns when a catalog language isn't in `knownRegions`.)
2. Build. `l10n.py status` should show the percentage translated.
3. Matrix in the real language: `COMBOS="l:lang-de ax3:lang-de" scripts/l10n_matrix.sh <screen> -screen <Name> -mock YES`. For right-to-left languages: `lang-ar`, `lang-he`.
4. If the app name or permission prompts need translating, create `InfoPlist.xcstrings` (File › New › String Catalog named InfoPlist) - Xcode fills it with `CFBundleDisplayName` and `NS…UsageDescription` keys.
5. App Store metadata (name, subtitle, screenshots) is separate: App Store Connect.

## Partial translations

Untranslated keys fall back to the English `defaultValue` because every `L10n` entry carries one. That's the reason this architecture uses defaultValue keys instead of catalog-only generated symbols, which show the raw key for missing translations.
