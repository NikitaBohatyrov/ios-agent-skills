# Review checklist (iOS, Swift 6)

Reviewers check these in order and stop at a dozen findings, highest severity first. Style and formatting are out of scope: the gate's linter and formatter handle them.

## 1. Correctness and behaviour (blocker/major)

- Does the change do what the acceptance criteria say? Check each criterion against the code path.
- All states handled: idle, loading, loaded, **empty**, **error**, **offline**, **cancelled**, partial (pagination), and stale data during refresh.
- Edge input: empty strings, zero/negative numbers, very long text, duplicates, missing optional fields, time zones and locales for dates and numbers.
- Regressions: callers of changed functions, protocols with new requirements, default values that changed, removed cases in switches over public enums.
- Error mapping: transport and decoding errors become domain errors, `CancellationError` is not shown to the user, retries are bounded.
- Persistence: migrations for model changes, no data loss on upgrade, writes on the right context or actor.

## 2. Concurrency (blocker/major)

- UI types `@MainActor`. Domain and Data `Sendable`. No `@unchecked Sendable` without a lock and a comment.
- No `Task {}` fire-and-forget where cancellation matters. Use `.task {}`, structured children, or a stored task cancelled on disappear.
- No state written after an `await` without re-checking it's still valid (reentrancy in actors and view models).
- No blocking work on the main actor: decoding, image processing and big sorts go into `@concurrent`/actor code.
- `AsyncStream` continuations finished. No leaked observers or timers.

Depth: `swift-concurrency-pro`.

## 3. Architecture (major)

- Layer rules: Domain imports nothing platform. Features don't import Data implementations or other features. Navigation lives in coordinators/flows.
- Dependencies injected through initialisers, no new singletons. `AppContainer` is the only place that picks live vs mock.
- One state owner per screen. Views take values and closures, not view models of other screens.
- With a headless core: no SwiftUI/UIKit in Core, every view model has an introspection node, and nodes have no logic (`headless.py check`).

Depth: `ios-architecture` (`references/quality-checklist.md`) and `audit.py`.

## 4. SwiftUI (major/minor)

- `@State` owns, `@Bindable` binds, and there's no `ObservableObject` in new code.
- Stable identity in `ForEach` (no `\.self` on non-unique values, no indices for mutable lists).
- No heavy work in `body`. Formatters are cached or produced by the view model.
- Deprecated APIs (`NavigationView`, `onChange(of:perform:)` with old signature, `foregroundColor`).

Depth: `swiftui-pro`.

## 5. Accessibility and localisation (major for unusable controls, else minor)

- Icon-only buttons have labels. Custom controls have traits and values. Tap targets are ≥ 44 pt.
- Dynamic Type: no fixed font sizes, and layouts that don't truncate essential text.
- Every user-facing string localised (`String(localized:)` / `L10n`), with no string concatenation for sentences and with formatters for numbers and dates.

Depth: `ios-localization`.

## 6. Security and privacy (blocker/major)

- No secrets, tokens or keys in code, logs or analytics. Personal data is not logged.
- Tokens in Keychain with the right accessibility. Nothing sensitive in `UserDefaults`.
- URL handling validates deep-link input. No arbitrary URL opening from server data without an allow-list.

## 7. Tests (major when missing for new logic)

- New or changed logic has tests at behaviour level: view model journeys, use cases, mapping.
- Tests are deterministic: injected clocks, fixtures, no sleeps, no network.
- Tests assert outcomes (state, output), not implementation details (call counts, unless the call is the behaviour).

Depth: `swift-testing-pro`.

## 8. Performance (major when users notice)

- Lists: lazy containers, no full reloads on every change, images sized and cached.
- No O(n²) work on main-actor paths with user data.
- Launch path: no new synchronous work at app start.

## Severity guide

| Severity | Use when | Examples |
|---|---|---|
| blocker | The app crashes, loses data, leaks secrets, or the main path is wrong | Force-unwrap on server data; data race on shared cache; migration drops a column |
| major | An edge path is wrong, the architecture is broken in a way that spreads, an important test is missing, or a control is inaccessible | Offline shows a spinner forever; view model pushes routes; no test for the price rule |
| minor | Maintainability, small duplication, unclear naming that misleads | Two near-identical mappers; a 400-line view |
| nit | Taste | Ordering of modifiers |

Report at most 12 findings per reviewer per loop. Prefer three findings you're sure of over ten you're not.
