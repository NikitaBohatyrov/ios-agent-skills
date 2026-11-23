---
name: ios-animation
description: Choose and build SwiftUI animations for iOS 26+ - springs, keyframes, gestures, physics, path morphing, hero and zoom transitions, Liquid Glass morphing, Rive/Lottie, particles and Metal shaders, with haptics and Reduce Motion fallbacks. Use for any motion, transition, micro-interaction or animated state, or when a screen should feel more alive, polished or native.
---

# iOS Animation (SwiftUI, iOS 26+)

**Pick by the job. Combine for the feeling.**

Motion in an app always does a job. It gives feedback, keeps continuity between states, follows a finger, shows where something went, draws attention, or celebrates. Choose the technique from the job, not from what looks impressive. Then layer two or three techniques for the final feeling: something **moves**, something **reacts**, and occasionally something **celebrates**.

## Workflow

1. **Read the project before writing motion code.**
   - Deployment target. This skill assumes iOS 26+. If the target is lower, gate APIs with `#available` and tell the user which parts degrade.
   - Existing motion vocabulary. Search for `enum Motion`, `extension Animation`, `.spring(`, `withAnimation`, `sensoryFeedback`, and any design-system docs. Reuse what is there. If nothing exists, add `templates/MotionTokens.swift`, which every other template depends on.
   - For custom frame-driven motion (`TimelineView`, `Canvas`, SpriteKit) on ProMotion iPhones, check that `CADisableMinimumFrameDurationOnPhone` is `YES` in Info.plist. Without it, iPhone caps that work at 60 Hz.
2. **Name the job in one sentence**, e.g. "Confirm the task was saved and show it moving to Done." If you cannot name the job, the motion is probably decoration. Say so, and suggest something smaller.
3. **Choose the techniques** from the table below. Read only the reference files for the techniques you picked. Each one is self-contained.
4. **Build state-first.** An animation is a function of state. Change state inside `withAnimation`, or attach `.animation(_:value:)`, and let SwiftUI interpolate. Don't sequence visual steps with timers, `DispatchQueue.main.asyncAfter`, or `Task.sleep` chains. A cancellable `.task(id:)` that stops a finished timeline or times a side effect such as a haptic is fine.
5. **Add the reaction layer.** Add a haptic and, where it fits, a symbol effect at the moment of commit. See `references/haptics.md`.
6. **Add the Reduce Motion path.** Anything that moves across the screen, zooms, spins, parallaxes, bounces or flashes needs a fallback. The matrix is in `references/quality-checklist.md`.
7. **Verify** against `references/quality-checklist.md`, then report back (see Output).

## Pick by the job

| Job | Technique | Primary APIs (iOS 26+) | Reference | Template |
|---|---|---|---|---|
| Choreograph a sequence (multi-step, multi-property) | Keyframes | `KeyframeAnimator`, `.keyframeAnimator`, `PhaseAnimator`, `KeyframeTimeline` | `keyframes.md` | `Keyframes.swift` |
| Make UI feel responsive (press, toggle, select, expand) | Springs | `.spring(duration:bounce:)`, `.smooth` / `.snappy` / `.bouncy`, `withAnimation(_:_:completion:)` | `springs.md` | `Springs.swift` |
| Follow a finger or scroll | Gestures | `DragGesture` + `Transaction.tracksVelocity`, `predictedEndTranslation`, `scrollTransition`, `visualEffect`, `onScrollGeometryChange` | `gestures.md` | `Gestures.swift` |
| Let forces drive motion (throw, fall, bounce, collide) | Physics | velocity-carrying springs, analytic kinematics in `TimelineView`, `SpriteView` + `SKPhysicsBody` | `physics.md` | `Physics.swift` |
| Draw, morph, or follow a line | SVG paths | `Shape` + `trim`, `@Animatable` shapes, `.symbolEffect(.drawOn)`, `scripts/svg_to_swiftui.py` | `paths.md` | `Paths.swift` |
| Reorder, expand, or connect two places | Layout transitions | `withAnimation` on layout state, custom `Transition`, `matchedGeometryEffect`, `.navigationTransition(.zoom)`, `glassEffectID` | `layout-transitions.md` | `LayoutTransitions.swift` |
| Embed designer-made motion | Rive / Lottie | `RiveRuntime`, `Lottie` (SPM) | `designer-assets.md` | none |
| Pose a connected character | Skeletal rigs | nested `rotationEffect(_:anchor:)` driven by keyframes; Rive bones for deforming rigs | `skeletal-rigs.md` | `SkeletalRig.swift` |
| Play finished frames | Flipbook / video | `TimelineView` frame index, `AVPlayerLooper`, HEVC with alpha | `flipbook-video.md` | `Flipbook.swift` |
| Celebrate with many pieces | Particles | `Canvas` + `TimelineView`; `SKEmitterNode` for heavy bursts | `particles.md` | `Particles.swift` |
| Transform the pixels (dissolve, ripple, wave, glow) | Shaders | `colorEffect` / `distortionEffect` / `layerEffect` + `[[ stitchable ]]` Metal, `MeshGradient` | `shaders.md` | `Shaders.swift`, `Shaders.metal` |
| Make a moment feel finished | Combine them | move + react + celebrate | `combining.md` | `Combined.swift` |

Paths are relative to this skill: references live in `references/`, templates in `templates/`.

### System first

Before going down the table, check whether the platform already does the job. System motion matches the platform feel, adapts to accessibility settings on its own, and costs nothing to maintain.

- **Changing content:** `.contentTransition(.numericText(value:))`, `.contentTransition(.symbolEffect(.replace))`, `.symbolEffect(.bounce / .wiggle / .breathe / .pulse / .rotate)`, and `.transition(.symbolEffect(.drawOn))` (SF Symbols 7, iOS 26).
- **Navigation and sheets:** standard push and sheet transitions, `.navigationTransition(.zoom(sourceID:in:))` from a `matchedTransitionSource` (cells or toolbar items), and on iOS 27 `.navigationTransition(.crossFade)`.
- **Liquid Glass:** `.buttonStyle(.glass)` / `.glassProminent`, and `GlassEffectContainer` morphing.
- **Controls and lists:** `Toggle`, `Picker`, `Slider` and `refreshable` already animate and give haptics. On iOS 27, use `reorderable()` and `swipeActions` instead of hand-rolled drag-to-reorder and swipe rows.

## Decision shortcuts

- "Feels laggy", "feels stiff", "feels cheap" → springs. Replace eased curves on interactive state.
- More than two steps, or properties on different timings → keyframes. A few named states cycling → `PhaseAnimator`.
- A finger is driving → gestures. The finger owns the value while dragging. On release, the spring inherits the finger's velocity.
- Something changes place in the layout, or between screens → a layout transition. Never fake a layout move with `offset`.
- The designer hands over an After Effects timeline → Lottie. The motion needs runtime states, inputs or bones → Rive. If it is UI chrome (buttons, text, layout) → native code, always.
- More than about 150 pieces, or real collisions → SpriteKit. Otherwise `Canvas`.
- Per-pixel looks → shaders. Keep them short-lived or slow, and never put them on glass.

## Defaults when the project has no tokens

`templates/MotionTokens.swift` encodes these. Name tokens by intent, not by curve.

| Intent | Animation | Notes |
|---|---|---|
| `press` | `.snappy(duration: 0.22)` | touch-down and touch-up |
| `toggle` | `.snappy(duration: 0.3)` | selection, switches, small flips |
| `layout` | `.smooth(duration: 0.38)` | expand, collapse, insert, reorder |
| `emphasize` | `.bouncy(duration: 0.45, extraBounce: 0.05)` | small things only: badges, icons, likes |
| `release` | `.spring(duration: 0.45, bounce: 0.18)` | after a gesture; keeps the finger's velocity |
| `surface` | `.smooth(duration: 0.5)` | large panels; no bounce on big things |
| `reduced` | `.easeInOut(duration: 0.2)` | replaces all of the above under Reduce Motion |

Most UI motion lands between 0.2 and 0.5 seconds. Celebrations stay under about 1.2 seconds, and nothing blocks input.

## Rules that keep motion good

1. **Springs by default.** They retarget from the current position and velocity when interrupted, which is what makes iOS feel physical. Use `.linear` only for continuous loops and scrubbing. Use eased curves only for pure opacity fades and for pen-like drawing.
2. **Animate render properties.** `opacity`, `scaleEffect`, `offset`, `rotationEffect` and `visualEffect` are cheap. Animating `frame` or `padding` reruns layout every frame. That is fine for a handful of views and costly in long lists.
3. **Keep identity stable.** Animate modifiers on one view instead of swapping `if`/`else` branches. Use `.id(_:)` only when you want a replacement transition.
4. **Sequence with the animation system.** Use `PhaseAnimator`, `KeyframeAnimator`, or `withAnimation(_:_:completion:)`. Delay-based chains of visual steps break the moment a user interrupts them.
5. **Scope animations.** Use `withAnimation` at the state change, `.animation(_:value:)`, or the scoped `.animation(_:body:)`. Never use bare `.animation(_:)`, and never drive the same change from two places.
6. **Never block input.** Interactions must interrupt and retarget running motion. Don't disable buttons "until the animation finishes".
7. **Keep one source of timing truth.** Use the motion tokens. Hard-coded durations scattered across views drift apart.
8. **Haptics punctuate.** Fire a haptic at commit, snap, success or error, never on appear or every frame. See `references/haptics.md`.
9. **Respect accessibility.** Honour `accessibilityReduceMotion`, `accessibilityPrefersCrossFadeTransitions`, `accessibilityPlayAnimatedImages` and `accessibilityDimFlashingLights`. Give every gesture a button or `accessibilityAction` alternative.
10. **Pause ambient motion.** Stop infinite loops when off-screen, when the scene is inactive, and under Low Power Mode. Don't run `repeatForever` on Liquid Glass. Let glass rest.

## Swift 6 notes

New Xcode 26+ projects default to `@MainActor` isolation and strict concurrency.

- These closures are `@Sendable`: `visualEffect`, `scrollTransition`, the `.keyframeAnimator` modifier's content, `alignmentGuide`, and `onGeometryChange`'s transform. Pass state into them with a capture list (`{ [progress] content, proxy in ... }`) rather than reading `self` inside. `phaseAnimator`, `TimelineView` and `Canvas` closures are not `@Sendable`.
- The `@Animatable` macro (Xcode 26 SDK; it back-deploys) synthesizes `animatableData` from every `VectorArithmetic`/`Animatable` stored property. Mark the rest `@AnimatableIgnored`. Reach for a hand-written `animatableData` with `AnimatableValues` (iOS 26) only when you need clamping or derived values.
- Plain helper types that conform to nonisolated protocols (`RandomNumberGenerator`, custom `VectorArithmetic`) may need `nonisolated struct` under default MainActor isolation.
- Templates use `#Preview` with `@Previewable @State` so each one runs on its own in the canvas.

## Output

When the work is done, report briefly:
- **Job**, then the **technique chosen**, and the runner-up you rejected and why.
- **Files** added or changed, and which tokens were used or added.
- **Reduce Motion** behaviour and **haptics** used.
- **How to verify:** the preview to open, Simulator ▸ Debug ▸ Slow Animations, Reduce Motion on, and an on-device check for haptics and 120 Hz.
