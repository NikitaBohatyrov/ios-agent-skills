# Springs: make UI feel responsive

Use springs for any state change a person caused: press, toggle, select, expand, collapse, insert, remove, reorder, dismiss. Springs are interruptible. A new target starts from the current position *and velocity*, so a fast double-tap or a mid-flight reversal never jumps. That property, more than the bounce, is what makes iOS feel physical.

## Mental model: two numbers

Since iOS 17, springs are described the same way across Apple frameworks:

- **duration**: the perceptual duration, roughly when the motion feels done.
- **bounce**: `0` means no overshoot (critically damped). `0.1`–`0.3` feels lively. Above `0.4` feels playful or toy-like. Negative values are over-damped and sluggish.

```swift
withAnimation(.spring(duration: 0.35, bounce: 0.2)) { isExpanded.toggle() }

// Presets, each tunable with (duration:extraBounce:)
.smooth   // bounce 0: layout, large surfaces
.snappy   // small bounce: controls, selection
.bouncy   // visible bounce: playful emphasis on small things

// A Spring value, for reuse, inspection, or keyframes
let settle = Spring(duration: 0.4, bounce: 0.15)
settle.settlingDuration          // how long until it is at rest
withAnimation(.spring(settle)) { ... }

// Designer spec in physics terms (Figma, After Effects, Principle)
Spring(mass: 1, stiffness: 220, damping: 22)
Animation.interpolatingSpring(mass: 1, stiffness: 220, damping: 22, initialVelocity: 0)
```

## Picking numbers

| Feel | Animation |
|---|---|
| Press feedback | `.snappy(duration: 0.22)` |
| Toggle, selection, segmented control | `.snappy(duration: 0.3)` |
| Expand/collapse, insert/remove, reorder | `.smooth(duration: 0.38)` |
| Playful emphasis (badge, like, icon) | `.bouncy(duration: 0.45, extraBounce: 0.05)` |
| Gesture release | `.spring(duration: 0.45, bounce: 0.18)`, which inherits velocity (see `gestures.md`) |
| Large surface (panel, full-width card) | `.smooth(duration: 0.5)` |

Bounce belongs to small things. A full-screen panel that overshoots looks broken. A heart icon that overshoots looks happy.

## Three ways to attach a spring

```swift
// 1. Explicit, at the state change. Preferred for user actions.
Button("Add") {
    withAnimation(Motion.layout) { items.append(newItem) }
}

// 2. Value-bound: the view animates whenever `value` changes, wherever the change came from.
Capsule()
    .frame(width: isOn ? 60 : 30)
    .animation(Motion.toggle, value: isOn)

// 3. Scoped (iOS 17+): only the modifiers inside the closure animate.
//    Use this to stop an animation leaking into children such as text or images.
card
    .animation(Motion.press) { content in
        content.scaleEffect(isPressed ? 0.96 : 1)
    }
```

Pick one driver per change. A `withAnimation` plus an `.animation(_:value:)` on the same property gives you two springs fighting.

## Completion and sequencing

```swift
withAnimation(Motion.layout) {
    phase = .collapsed
} completion: {
    // Runs when the animation is logically complete (springs: close enough to rest).
    showSummary = true
}
```

Pass `completionCriteria: .removed` if you need the animation to be fully finished, for example before removing a view that is still settling.

Don't chain delays to sequence steps. If the user taps again mid-sequence, delays keep firing against stale state. For three or more steps, use `PhaseAnimator` or keyframes (`keyframes.md`).

## Interruption is free

```swift
// Tapping rapidly just retargets the spring. Don't guard with "isAnimating" flags.
Button("Toggle") { withAnimation(Motion.toggle) { isOpen.toggle() } }
```

If you find yourself writing `isAnimating` to disable a control, the motion is too long or uses a non-interruptible curve.

## Disabling animation for one change

```swift
var transaction = Transaction(animation: nil)
transaction.disablesAnimations = true
withTransaction(transaction) { scrollTargetID = item.id }
```

Use this for state restoration, initial layout, and programmatic resets that should snap.

## Springs for content, not just geometry

- Numbers: `Text(total, format: .currency(code: "EUR")).contentTransition(.numericText(value: total))` changed inside `withAnimation` rolls the digits.
- Symbols: `.symbolEffect(.bounce, value: count)` fires once per change. `.contentTransition(.symbolEffect(.replace))` morphs between symbols, for example play ↔ pause.
- Colors and gradients interpolate inside `withAnimation` too.

## Custom curves (rarely)

When a brand demands a signature motion, conform to `CustomAnimation` (iOS 17) and expose it as `Animation(MyCurve())`. Start from a spring first. Custom curves lose velocity continuity unless you implement `velocity(value:time:context:)` and `shouldMerge(previous:value:time:context:)`.

## Reduce Motion

Keep the timing, lose the travel and the overshoot. `Motion.reduced` (`.easeInOut(duration: 0.2)`) via `animation.reduced(reduceMotion)` or `withMotion(_:reduceMotion:_:)` from `MotionTokens.swift`. Where the motion was a scale or slide, prefer an opacity change.

## Haptic pairing

- Selection changes: `.sensoryFeedback(.selection, trigger: selection)`.
- Toggles and snaps: `.sensoryFeedback(.impact(weight: .light), trigger: isOn)`.
- Don't add haptics to every button press. System buttons don't have them.

## Template

`templates/Springs.swift` contains `PressableButtonStyle` (spring press, optional haptic) and `SpringSwitchToggleStyle` (the toggle from the cheat sheet: spring knob, selection haptic).
