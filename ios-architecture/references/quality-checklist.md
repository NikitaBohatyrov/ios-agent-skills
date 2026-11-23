# Architecture quality checklist

Walk it before calling a project setup, a new feature or a migration step done. Anything left unchecked goes in the report with a reason.

## Structure
- [ ] `ARCHITECTURE.md` exists, names the pattern, and its decision log covers anything unusual.
- [ ] Every Swift file sits in a standard layer (`audit.py` shows no unknown folders, or each is explained).
- [ ] One primary type per file; file names match type names; no `Manager`/`Helper`/`Utils`.
- [ ] New feature = one folder under `Features/`; deleting it breaks only the parent coordinator, the route case and the `AppContainer` property.

## Boundaries
- [ ] `audit.py` reports 0 errors. Remaining warnings are listed with reasons.
- [ ] Domain imports Foundation only; no I/O types in Domain.
- [ ] Features never reference `Live…`, `APIClient`, DTOs or another feature.
- [ ] `.shared` / `.standard` / `.default` singletons appear only in `App/`.
- [ ] Repository protocols are small and expressed in domain terms (`notes()`, not `get(path:)`).

## Screens
- [ ] Each screen has one state owner (view model or VIP store) held in `@State`.
- [ ] State is one enum covering loading, content, empty and failure; each has a real view (spinner, list, `ContentUnavailableView`, retry).
- [ ] Views contain no formatting, networking, persistence or navigation calls.
- [ ] View models / presenters don't import SwiftUI; their strings are localized.
- [ ] Async work starts in `.task` / `.refreshable`; cancellation isn't shown as an error.
- [ ] VIP only: the cycle is one-way, the presenter holds the store weakly, the scene is kept in `@State`.

## Navigation
- [ ] Every `NavigationStack` has one `Router<Route>` owned by its coordinator; routes carry IDs.
- [ ] Screens navigate only through output closures; no `NavigationLink(destination:)` to other screens.
- [ ] Tabs keep their stacks (child coordinators created once).
- [ ] Deep links parse into `DeepLink` and route through `AppCoordinator.handle(_:)`, with tests.

## Dependencies
- [ ] `AppContainer` is the only place choosing implementations; `live()` and `mock()` both build.
- [ ] Each feature declares a `Dependencies` struct with protocols / use cases only.
- [ ] The app launches with `-mock YES` on mock data (for UI tests and screenshots).

## Concurrency
- [ ] UI types are `@MainActor`; Domain, Data and mocks are `nonisolated` and `Sendable`.
- [ ] Decoding, mapping of large collections, image and persistence work run in `@concurrent` functions or actors.
- [ ] Builds with no concurrency warnings in Swift 6 language mode.

## Tests
- [ ] Use cases, repositories (with a stub transport), view models or interactors/presenters, and coordinators have tests.
- [ ] Tests are deterministic (fixed samples, no sleeps, no network) and run in seconds.
- [ ] Every screen has previews for loaded, empty and failed states.

## Accessibility and performance
- [ ] DesignSystem components support Dynamic Type and expose correct traits; icon-only buttons have labels.
- [ ] Rows combine their elements for VoiceOver where it reads better; hints describe what happens.
- [ ] No view model or heavy object is created inside `body`; list rows take plain values; IDs are stable.
- [ ] No file over ~400 lines without a stated reason.
