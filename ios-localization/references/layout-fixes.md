# Layout fixes: symptom → cause → fix

Read the matrix screenshots (`artifacts/l10n/<screen>/`) and match what you see. iPhone portrait only,
from the smallest iPhone that runs iOS 26 (375 pt wide) to the Pro Max (440 pt). Fix the cause,
not the screenshot: never shrink text or cap Dynamic Type to make a screen "fit".

| Symptom (where to look) | Likely cause | Fix |
|---|---|---|
| Text ends in "…" in `double` or at AX sizes | `.lineLimit(1)` or a fixed `frame(width:)` | Remove the limit, or `.lineLimit(2...3)`; `frame(maxWidth: .infinity, alignment: .leading)` |
| Text cut off with no "…" (bottom clipped) | Fixed `frame(height:)` on a container | `frame(minHeight:)`, padding, or let it hug; `@ScaledMetric` for designed heights |
| Text overlaps a neighbour | `ZStack`/`.overlay`/`.offset` with absolute positions | Put them in a stack with spacing; overlays only for decoration |
| Row with title + value overflows or squeezes the title to one word per line | `HStack` with two flexible texts | `LabeledValueRow` (ViewThatFits), or give one side `.layoutPriority(1)` |
| Icon + label row breaks at AX sizes | `HStack` that should restack | `AdaptiveStack`; icon via `ScaledIcon` so it grows with the text |
| Two buttons side by side, labels truncated | `HStack { Button; Button }` | `AdaptiveStack(spacing: 12)` or `ViewThatFits { HStack; VStack }`; full-width buttons in a VStack |
| Button grows text but not its touch area / or background doesn't grow | `frame(height: 44)` on the button | `.padding(.vertical, 12).frame(maxWidth: .infinity, minHeight: 44)` |
| Content runs off the bottom of a sheet or card | Fixed-height sheet detent or non-scrolling VStack | `ScrollIfNeeded { … }`; `.presentationDetents([.medium, .large])` instead of a fixed height |
| Whole screen can't scroll at AX5 | Root is a `VStack` | Root `ScrollView` for content screens; keep primary actions reachable (`safeAreaInset(edge: .bottom)`) |
| Large title/nav title truncated | Long title in `.navigationTitle` | Shorter copy (comment the limit for translators) or `.navigationBarTitleDisplayMode(.inline)` at AX sizes |
| Tab bar / segmented control labels clipped | System bars cap growth | Keep labels short (comment "max ~10 chars"); `.accessibilityShowsLargeContentViewer()` on custom bars |
| Plain (un-bracketed) text in `bounded` mode | String bypasses the catalog: `Text(stringVar)`, `String(format:)`, hard-coded literal, text in an image | Route through `L10n`; user content stays `verbatim` on purpose - make that explicit |
| Bracket opens but never closes `[# …` | Truncation (the end is cut) | Same as truncation row above |
| Number formatting looks odd in `lang-xx` | `"\(value)"`, `String(format:)`, hard-coded "$" | `Text(value, format: …)`, `DisplayFormat` |
| `rtl`: chevrons point the wrong way | `chevron.right` / `arrow.left` | `chevron.forward` / `arrow.backward`; custom images: `.flipsForRightToLeftLayoutDirection(true)` |
| `rtl`: spacing on the wrong side, misaligned text | `.padding(.left)`, `.offset(x:)`, `alignment: .left` | `.leading`/`.trailing`; remove x-offsets |
| `rtl`: progress/slider/carousel runs the wrong way | Custom drawing with x coordinates | Mirror with `@Environment(\.layoutDirection)`; leave media, logos and phone numbers unmirrored |
| Accented glyphs clipped at top/bottom (`accented`) | Tight line height / custom font metrics, fixed height | Remove fixed heights; don't set negative `lineSpacing`; check custom font ascent/descent |
| Everything fits but feels cramped at AX sizes | Spacing in fixed points | `@ScaledMetric` spacing next to text; keep outer margins fixed |
| Image + caption: image eats the screen at AX sizes | Image height tied to width only | Cap decorative images (`frame(maxHeight:)`) or hide them at AX sizes with `dynamicTypeSize.isAccessibilitySize` |

## Rules of thumb

1. **Grow, then wrap, then restack, then scroll.** In that order. Shrinking (`minimumScaleFactor`) is the last resort and only for short numbers.
2. **Measure the real thing.** `ViewThatFits` decides by actual text width. Prefer it over `if dynamicTypeSize > .xxLarge` when the question is "does it fit?". Use `isAccessibilitySize` when the question is "should this restack for readability?".
3. **One flexible text per row.** Two texts that both want to wrap fight. Give the important one `layoutPriority(1)` or restack.
4. **Leave 30-40% slack** in any horizontal arrangement of text: German, Finnish and Russian are that much longer than English; Chinese and Japanese are shorter but taller.
5. **Capping Dynamic Type** (`.dynamicTypeSize(...)`) is for chrome that physically can't grow (tab bars, badges, small chips). Comment why. Never cap body content.
6. **Portrait only** doesn't mean one width: check the smallest (375 pt) and largest (440 pt) iPhones.
