# Quality checklist

Run this before calling motion work done. Each item explains what to check and how.

## 1. Feel

- [ ] The motion has a nameable **job**. Decorative motion was cut or minimized.
- [ ] Interactive state uses **springs**. Eased curves only for opacity fades and pen-like drawing. Linear only for loops and scrubbing.
- [ ] Durations and springs come from **motion tokens**, with no stray literals.
- [ ] Big things don't bounce. Bounce is reserved for small, playful elements.
- [ ] Nothing waits before reacting: the reaction starts on touch.

## 2. Interruptibility

- [ ] Rapid taps and reversals mid-flight retarget smoothly, with no jumps or queued replays.
- [ ] No `DispatchQueue.main.asyncAfter` or `Task.sleep` sequencing of visual steps. Use `PhaseAnimator`, keyframes or `withAnimation(_:_:completion:)`. A cancellable `.task(id:)` that stops a finished timeline or times a haptic is fine.
- [ ] Controls are never disabled "until the animation finishes".
- [ ] Gestures hand velocity to the release spring. Commits use `predictedEndTranslation`.

## 3. Accessibility

Reduce Motion matrix: what each technique does when `accessibilityReduceMotion` is on.

| Technique | With Reduce Motion |
|---|---|
| Springs | `Motion.reduced` (short ease, no overshoot); slides become fades |
| Keyframes | skip the choreography and set the end state; keep the haptic |
| Gestures | finger-following stays; remove rotation flourishes, parallax and overshoot |
| Physics | show the settled state; no drops, throws or shakes |
| Paths | short draw (≤ 0.15 s) or fade in; morphs cross-fade |
| Layout transitions | `Motion.reduced`; transitions become `.opacity`; consider `.crossFade` (iOS 27) between screens |
| Rive / Lottie | static poster or final frame |
| Skeletal rigs | single expressive pose; idle loops off |
| Flipbook / video | poster frame (also when `accessibilityPlayAnimatedImages` is false) |
| Particles | no burst; static badge or checkmark; keep haptic and announcement |
| Shaders | no distortion or ripple; static color effects ok; dissolve becomes cross-fade |

Also:
- [ ] `accessibilityPrefersCrossFadeTransitions` is honoured for screen transitions where you choose the transition.
- [ ] `accessibilityDimFlashingLights`: nothing flashes or strobes. Nothing flickers faster than 3 Hz in any case.
- [ ] `accessibilityReduceTransparency`: glow and blur overlays degrade to solid.
- [ ] Every gesture has a button or `accessibilityActions` alternative.
- [ ] State that motion communicates is also announced (`AccessibilityNotification.Announcement(...)`) or reflected in labels and values.
- [ ] Decorative animated views are `accessibilityHidden(true)`. Meaningful ones have labels.

Test with Xcode's Environment Overrides (Accessibility ▸ Reduce Motion) on a running app, and with Settings ▸ Accessibility ▸ Motion on a device.

## 4. Performance

- [ ] `CADisableMinimumFrameDurationOnPhone = YES` in Info.plist if the app uses `TimelineView`, `Canvas`, `CADisplayLink` or SpriteKit motion that should reach 120 Hz on ProMotion iPhones.
- [ ] Animated properties are render-only (`opacity`, `scaleEffect`, `offset`, `rotationEffect`, `visualEffect`) wherever possible. No per-frame `frame` or `padding` animation in long lists.
- [ ] No per-frame `@State` writes from scroll or geometry. Use `scrollTransition`, `visualEffect`, or coarse `onScrollGeometryChange` values.
- [ ] `TimelineView` schedules are paused when idle, and throttled (`minimumInterval`) for ambient work.
- [ ] Ambient loops stop off-screen (`onScrollVisibilityChange`, `onDisappear`), when `scenePhase != .active`, and ideally under Low Power Mode (`ProcessInfo.processInfo.isLowPowerModeEnabled`).
- [ ] Many overlapping vector shapes are flattened with `.drawingGroup()`. Don't use it on views containing platform views or glass.
- [ ] Shaders are precompiled for the first-use path (`compile(as:)`) and never applied to glass.
- [ ] Profiled on the **oldest supported device** with Instruments: the SwiftUI template (long view-body updates, update causes) plus Animation Hitches. Fix what shows up there, not what you guess.

## 5. Correctness

- [ ] Identity is stable (real IDs, no `UUID()` in `body`, no accidental `.id` changes).
- [ ] Transitions sit on views that are actually inserted or removed inside an animated transaction.
- [ ] `matchedGeometryEffect` has exactly one source per ID at a time.
- [ ] `@Sendable` effect closures capture values with capture lists (Swift 6).
- [ ] Liquid Glass: morphs live in one `GlassEffectContainer` with `glassEffectID`s. No `repeatForever` on glass.
- [ ] Dark mode, Dynamic Type sizes (especially AX sizes) and right-to-left layouts still look right mid-animation.

## 6. Verification steps (report these)

1. **Preview:** each template has a `#Preview`. Toggle states and scrub with Slow Animations.
2. **Simulator:** Debug ▸ Slow Animations to inspect choreography and overlaps.
3. **Reduce Motion on:** walk the same flow.
4. **Device:** haptics, ProMotion smoothness, thermal behaviour for ambient effects.
5. **Tests:** snapshot and UI tests run with animations disabled (a launch argument that sets `UIView.setAnimationsEnabled(false)`, or `.transaction { $0.disablesAnimations = true }` at the root) so they stay deterministic.

## Code review greps

```bash
grep -rn "asyncAfter\|Task.sleep" --include=*.swift .     # sequencing visual steps by delay? (clock-stopping .task is fine)
grep -rn "\.animation(\.[a-zA-Z]*)$" --include=*.swift .   # bare .animation(_:) without value:
grep -rn "repeatForever" --include=*.swift .               # ambient loops: paused? on glass?
grep -rn "duration: 0\.[0-9]" --include=*.swift .          # literals that should be tokens
grep -L "accessibilityReduceMotion" $(grep -rl "withAnimation\|keyframeAnimator\|phaseAnimator" --include=*.swift .)  # motion without RM handling
```
