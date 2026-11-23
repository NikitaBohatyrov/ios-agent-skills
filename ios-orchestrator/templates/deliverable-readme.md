# {{App name}}

One sentence on what the app does, for whom, and which parts of the brief it covers.

<!-- For standalone deliverables (prototype, demo, assignment). Team features go in the PR description instead: see references/wrapup.md. -->

<p>
  <img src="docs/screenshots/01.png" width="240"> <img src="docs/screenshots/02.png" width="240"> <img src="docs/screenshots/03.png" width="240">
</p>

## Run it
- Xcode {{version}}, iOS {{target}}+. Open `{{Project}}.xcodeproj` and run the `{{Scheme}}` scheme on any iPhone simulator.
- No API keys needed. *(Or: copy `Config.example.xcconfig` to `Config.xcconfig` and add your key.)*
- Tests: `⌘U`, or `xcodebuild test -scheme {{Scheme}} -destination 'platform=iOS Simulator,name=iPhone 17 Pro'`.

## What's implemented
- [x] Requirement 1 from the brief
- [x] Requirement 2
- [ ] Requirement 3 - see Known limitations

## Architecture
- **SwiftUI + Observation**: `@Observable @MainActor` view models own screen state; views are thin.
- **Services behind protocols** (`TripService`, live + mock), injected through initialisers or the environment, so previews and tests run without network.
- **Swift concurrency** throughout (async/await, structured tasks, cancellation on disappear).
- **Design system** (`DesignSystem/`): colours, typography and spacing tokens taken from the Figma file, plus shared components.
- **Navigation**: `NavigationStack` with typed routes.

```
App/            entry point, root navigation
Features/       one folder per screen: View, ViewModel, subviews
Core/           models, services, networking
DesignSystem/   tokens + reusable components
Tests/          Swift Testing suites
```

## Decisions and trade-offs
- *Decision* - why, and what it costs.
- *Assumption* - the brief didn't say X, so I assumed Y.

## Testing
What's covered (view models: success, empty, error; parsing; business rules), what isn't, and why.

## Known limitations
- Item - one line on how I'd fix it.

## With more time
- Snapshot tests for the main screens, offline cache, accessibility audit with VoiceOver on device, localisation, etc.
