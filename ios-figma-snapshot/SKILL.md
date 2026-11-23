---
name: ios-figma-snapshot
description: Capture a Figma file as local design files in at most 3 API calls (screen PNGs, layout specs, tokens, SVG icons and images as an asset catalog), then build SwiftUI screens from them. Use when the user shares a Figma link or asks to match a design, especially on free, Starter or view-only seats where Figma API calls are capped.
---

# Figma Snapshot → SwiftUI (iOS 26+)

**Fetch the design once. Build from local files forever.**

On a Starter plan or a View/Collab seat, Figma allows about **20 Tier-1 REST calls and 20 MCP tool calls per month**. One careless "get design context" per screen burns that in minutes. This skill spends at most 3 Tier-1 calls on the whole file, caches everything in `design/`, and then builds screens from the PNGs and specs at zero cost.

## Workflow

1. **Check for an existing snapshot.** If `design/INDEX.md` exists, use it. Do not call Figma again unless the user says the design changed.
2. **Snapshot** (needs `FIGMA_TOKEN` in `.env`, env, or `~/.figma_token`; scopes `file_content:read` + `current_user:read`):
   ```bash
   python3 scripts/figma_snapshot.py "<figma url>"            # 3 Tier-1 calls
   python3 scripts/figma_snapshot.py "<figma url>" --no-icons # 2 calls; use SF Symbols instead
   ```
   The script lives in this skill's `scripts/` folder (bootstrap also copies it to the project's `scripts/`). It is cached: re-running costs 0 calls; `--force` refetches. It logs every call to `design/.figma_calls.log`. On HTTP 429 it stops and prints Retry-After - **never retry in a loop.**
3. **Read `design/INDEX.md`**: screens, prototype links (the navigation graph), fonts, palette, type scale, radii, spacing, shadows, and the components used across screens. If a font is not SF Pro, ask the user for the font files or permission to use SF Pro, once.
4. **Build the design system first** (`DesignSystem/`): `Color` tokens from the palette (use the Figma style names when present, semantic names otherwise), `Font` helpers from the type scale (custom fonts with `relativeTo:` so Dynamic Type works), a spacing/radius enum, and one SwiftUI view per repeated component in INDEX (buttons, cards, rows, chips). Never hard-code hex values in feature views.
5. **Add assets.** Copy the imagesets you need from `design/DesignAssets.xcassets` into the app's `Assets.xcassets` (SVGs preserve vector data). Prefer an SF Symbol when an icon clearly matches one.
6. **Implement one screen at a time.** For each screen read `design/spec/NN-name.md` (numbers) and look at `design/screens/NN-name.png` (truth). Map:
   - `[VStack gap g pad …]` → `VStack(spacing: g)` + `.padding(...)`; `HStack` likewise; `main:space_between` → `Spacer()` between children; `cross:center` → `alignment: .center`.
   - `w:fill` → `.frame(maxWidth: .infinity)`; `w:hug` → intrinsic size; fixed sizes only where the design really fixes them (avatars, icons, buttons' heights).
   - `@(x,y)` (no auto-layout) → prefer stacks and alignment that reproduce the result; use `ZStack`/`.overlay`/`.offset` only for real overlaps.
   - `background-blur` → `.glassEffect()` on iOS 26+ (see the `swiftui-liquid-glass` skill) or a Material.
   - `shadow #000 @12% x0 y8 blur24` → `.shadow(color: .black.opacity(0.12), radius: 12, y: 8)` (SwiftUI radius ≈ Figma blur / 2).
   - Line height: `.lineSpacing(lineHeight - fontSize)` only if it visibly matters; letter spacing → `.tracking()`.
   - Prototype links → `NavigationStack` destinations, sheets for overlays, `dismiss()` for back.
   Then verify with the `ios-sim-verify` skill (launch the screen directly, screenshot, compare with the PNG).
7. **States the design forgot.** Add loading, empty and error states in the same visual language; mention them in the README.

## Budget rules

1. Snapshot the **whole file** once (the default) rather than one node at a time: 1 call returns every screen.
2. Figma MCP is a **reserve**, not the main path. Use it only when the user asks, e.g. one `get_screenshot` of a frame that failed to render. Each MCP read tool call counts toward the monthly 20.
3. Limits are tracked per user, per plan that owns the file. Calls on your own drafts don't use up a company file's allowance, and vice versa.
4. If the API is blocked or exhausted, fall back to a manual export: select the frames in Figma → Export → PNG 2x into `design/screens/`, and write specs by reading the PNGs (slower, less exact). If someone can send you the file JSON, run `--from-json file.json` (0 calls).

## Rules

1. **PNG beats spec when they disagree.** Specs come from layer data that designers often leave messy (hidden layers, detached instances); the render is what the reviewer compares against.
2. **Don't port Figma literally.** Figma groups, absolute positions and fixed widths become flexible SwiftUI stacks that adapt to every iPhone width and Dynamic Type. Reproduce the result, not the layer tree.
3. **Reuse before you build.** If INDEX lists a component more than once, it's a reusable view.
4. **Keep `design/` out of the public repo** unless the user says otherwise (it's the client's design). Bootstrap adds it to `.git/info/exclude`.

## Output

Tell the user: how many API calls were spent (from `.figma_calls.log`), how many screens, icons and images were captured, which fonts need attention, and the screen build order you suggest (follow the prototype links: entry screen first).
