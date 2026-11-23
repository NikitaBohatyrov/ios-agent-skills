# {{APP_NAME}}

Priorities, in order: **working, verified behaviour > matches the design > tests > polish.**
Work autonomously. Ask only when a decision changes the result and can't be undone cheaply.

## Facts
- Xcode {{XCODE_VERSION}} · {{CONTAINER}} · scheme `{{SCHEME}}` · bundle id `{{BUNDLE_ID}}` · iOS {{DEPLOYMENT_TARGET}}+
- Simulator `{{SIM_NAME}}`; size checks on `{{SHOT_SIMS}}`. Unit-test target: `{{UNIT_TEST_TARGET}}`
- Architecture: `ARCHITECTURE.md`, if present, wins over the defaults below.
- Design: `design/INDEX.md` (from `ios-figma-snapshot`) when present: `design/screens/*.png` are the truth, `design/spec/*.md` have the numbers.
- Agent workflow: `.agents/config.json` (build/test/lint commands), `.agents/learnings.md` (read before planning or prompting).

## Hard rules
1. **Never call Figma MCP or the Figma API unless asked.** Everything is in `design/` (free seats get ~20 calls a month).
2. Build, run and test with **MobileBuildMCP** (defaults preset), or `scripts/build.sh`, `run.sh`, `test.sh`, `shots.sh`. Their output is already trimmed and full logs are in `build/logs/`. Fix the first error first.
3. After each screen or feature: build → launch it with `-screen <Name> -mock YES` → screenshot → compare with the design (two fix rounds at most) → tests → commit. (Skill: `ios-sim-verify`.)
4. Before calling work done, run `ios-review-loop`: the gate, then review loops sized to the change.
5. Small conventional commits (`feat:`, `fix:`, `test:`, `refactor:`, `docs:`). Never push or rewrite history unless asked.
6. No third-party packages without asking first.
7. If something has been blocked for more than 15 minutes: stop, note why (`timeguard.py note`, or the report), then move on or ask.
8. Don't hand-edit `project.pbxproj`. New files in synchronised folders are picked up automatically.
9. Keep `#if DEBUG` code (DebugLaunch, mocks) out of release paths.

## Architecture defaults (unless ARCHITECTURE.md says otherwise)
- SwiftUI, Swift 6 strict concurrency, `@Observable @MainActor` view models, async/await, `NavigationStack` with typed routes.
- Folders and patterns from `ios-architecture` (MVVM-C): `App/` (composition root), `Core/`, `Domain/`, `Data/`, `Features/<Feature>/`, `DesignSystem/`, `PreviewSupport/`, `Resources/`.
- Services sit behind protocols with live and mock implementations, injected through initialisers. Mocks feed previews and `-mock YES`.
- Every screen has loading, empty and error states, a `#Preview` with mock data, VoiceOver labels on icon buttons, Dynamic Type-safe fonts and 44 pt tap targets.
- Design tokens live in `DesignSystem/`: no raw hex values or magic numbers in feature views.
- Every UI string goes through `L10n` (key + English default + comment), fonts through `Typography`, numbers and dates through FormatStyle (`ios-localization`).
- Tests use Swift Testing for view models, services, parsing and business rules (`swift-testing-pro`). The `test-writer` subagent can write them in parallel. If the project already has a headless core, prefer behaviour journeys there.

## Skills
`ios-orchestrator` (multi-agent features) · `ios-time-guard` (budgets, stuck detection) · `ios-review-loop` (gate + review loops) · `ios-headless-cli` (manual-only: use it only when asked) · `ios-architecture` · `ios-figma-snapshot` · `ios-sim-verify` · `ios-localization` · `ios-animation` · `swiftui-pro` · `swift-concurrency-pro` · `swift-testing-pro` · `swiftui-liquid-glass`

## Done means
- A clean build with no warnings in our code.
- All tests green.
- The review loop stopped clean.
- Each screen matches the design on small and large iPhones.
- A tidy commit history.
