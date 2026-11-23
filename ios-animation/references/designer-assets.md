# Rive / Lottie: embed designer-made motion

Some motion is illustration, not interface: a mascot, an onboarding scene, an animated empty state, a brand loader. A motion designer builds it in their tool, and the app plays it. The engineering job is choosing the right runtime, wiring it to app state, and keeping it accessible and cheap.

## Native, Lottie, or Rive?

| Situation | Choose |
|---|---|
| UI chrome: buttons, toggles, text, layout, anything localized or Dynamic Type sized | **Native SwiftUI**, always. Baked text doesn't localize, scale or read in VoiceOver. |
| The designer works in After Effects and the motion is a timeline (play, loop, scrub) | **Lottie** (`lottie-ios`, SwiftUI `LottieView`) |
| The motion must react at runtime (states, inputs, hover or touch, data like a progress value or mood), or uses bones and mesh deformation | **Rive** (`rive-ios`, `RiveRuntime`) with a state machine |
| A short frame-by-frame or photographic loop | Flipbook or video (`flipbook-video.md`) |
| An icon | SF Symbols effects first, then Lottie or Rive |

Rule of thumb: **Lottie plays a movie. Rive runs a little app.**

## Integration rules (both runtimes)

- Add via Swift Package Manager and pin an exact version. Both APIs evolve, so check the current README before writing calls.
- Ship assets in the bundle (`.lottie` / `.json`, `.riv`). Don't download them on first run.
- Bind runtime inputs to app state in one place: Rive state-machine inputs or data binding, and Lottie progress or markers. Views set state. The asset reacts.
- Size with SwiftUI frames. Don't depend on the asset's artboard size.
- Dark mode and brand colors: ask for variants, or drive colors through Rive data binding or Lottie value providers. Never ship a light-only illustration on a dark background.
- **Pause when not visible** (`onScrollVisibilityChange`, `onDisappear`, `scenePhase`). Hidden players still burn CPU.
- Give the view an `accessibilityLabel` describing what it shows, or `accessibilityHidden(true)` if it is decoration.

## Accessibility

- Under Reduce Motion, or when `accessibilityPlayAnimatedImages` is off, show a meaningful static frame: the final state, or a designer-chosen poster frame. Don't show a blank or first-frame placeholder.
- Loops that flash or strobe must respect `accessibilityDimFlashingLights`. Better still, don't flash more than three times per second.

## Hand-off checklist for the designer

1. Which **states** exist (idle, loading, success, error) and what triggers each.
2. **Inputs**: names and types (bool, number, trigger) and their ranges.
3. Loop points, total durations, and which frame is the static poster.
4. Artboard size, safe area, and how it should scale.
5. Light and dark variants, and which colors must stay brand-exact.
6. No baked-in text. Text comes from the app.
7. File size budget (aim under ~200 KB per asset for UI moments).

## Template

None by design. Runtime APIs change between major versions, so generate the integration against the version pinned in the project. Keep the wrapper small: a SwiftUI view that takes app state in and owns the player.
