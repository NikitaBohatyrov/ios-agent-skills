# Keyframes: choreograph a sequence

Use keyframes when one moment needs several properties moving on different timings: a like button that squashes, pops, lifts and tilts, an icon that wiggles three times, or a card that dips and settles. Each property gets its own track, so the motion reads as choreography rather than a single curve.

Keyframes are a script. A new trigger restarts the script, so it isn't a spring that can reverse halfway. Use keyframes for **reactions that should play out** (like, celebrate, attention). For state the user can flip back and forth (open/closed, on/off), use springs.

## Choose the tool

| Need | Tool |
|---|---|
| Two to five named states in order, one animation per step | `PhaseAnimator` / `.phaseAnimator` |
| Several properties, independent timing, precise curves | `KeyframeAnimator` / `.keyframeAnimator` |
| Scrub a choreographed motion with a gesture or scroll position | `KeyframeTimeline` evaluated at a progress value |
| A one-off sequence with a callback | `withAnimation(_:_:completion:)` chaining two or three steps |

## PhaseAnimator: named steps

```swift
enum Pulse: CaseIterable { case rest, grow, settle }

Text("New")
    .phaseAnimator(Pulse.allCases, trigger: unreadCount) { content, phase in
        content
            .scaleEffect(phase == .grow ? 1.15 : 1)
            .opacity(phase == .settle ? 0.9 : 1)
    } animation: { phase in
        switch phase {
        case .rest:   .smooth(duration: 0.2)
        case .grow:   .bouncy(duration: 0.25)
        case .settle: .smooth(duration: 0.3)
        }
    }
```

- With `trigger:`, it runs through the phases once per change and returns to the first.
- Without a trigger, it loops forever. That is ambient motion: pause it off-screen and under Reduce Motion.
- Phases can be any `Equatable` values, such as an enum, `[0.0, 1.2, 1.0]`, or a struct.

## KeyframeAnimator: independent tracks

```swift
struct LikePose {
    var scale: CGFloat = 1
    var lift: CGFloat = 0
    var tilt: Angle = .zero
}

heart
    .keyframeAnimator(initialValue: LikePose(), trigger: likeCount) { content, pose in
        content
            .scaleEffect(pose.scale)
            .rotationEffect(pose.tilt)
            .offset(y: pose.lift)
    } keyframes: { _ in
        KeyframeTrack(\.scale) {
            SpringKeyframe(0.8, duration: 0.08, spring: .snappy)   // anticipation
            SpringKeyframe(1.3, duration: 0.18, spring: .bouncy)   // pop
            SpringKeyframe(1.0, duration: 0.30, spring: .smooth)   // settle
        }
        KeyframeTrack(\.lift) {
            CubicKeyframe(-8, duration: 0.18)
            CubicKeyframe(0, duration: 0.25)
        }
        KeyframeTrack(\.tilt) {
            LinearKeyframe(.degrees(-12), duration: 0.08)
            SpringKeyframe(.degrees(10), duration: 0.15, spring: .bouncy)
            SpringKeyframe(.zero, duration: 0.25, spring: .smooth)
        }
    }
```

Keyframe types:
- `LinearKeyframe`: constant speed, or a `timingCurve:`. Good for holds and mechanical motion.
- `CubicKeyframe`: smooth curve through the points (Catmull-Rom-like). Good for organic paths.
- `SpringKeyframe`: arrives with spring physics. Good for overshoot and settling.
- `MoveKeyframe`: jumps instantly. Good for resetting before a loop.

Tracks run in parallel. Total duration is the longest track. Durations inside a track add up.

Use the view form, `KeyframeAnimator(initialValue:trigger:content:keyframes:)`, when the content is a whole view built from the value, for example a rig pose. Use the modifier form to transform existing content. The `repeating:` variants loop forever, which makes them ambient motion that needs pausing.

## The classic principles, applied

- **Anticipation:** a small move opposite to the main action (scale 0.8 before 1.3).
- **Overshoot and settle:** a spring keyframe past the target, then back.
- **Follow-through:** offset child tracks by 30–60 ms so they lag the parent (see `skeletal-rigs.md`).
- **Squash and stretch:** scale X and Y in opposition on impact (`scaleEffect(x: 1.15, y: 0.85)`).
- **Hold:** a `LinearKeyframe` to the same value keeps a pose readable.

## Scrubbing with KeyframeTimeline

```swift
let timeline = KeyframeTimeline(initialValue: LikePose()) {
    KeyframeTrack(\.scale) { CubicKeyframe(1.4, duration: 0.5); CubicKeyframe(1, duration: 0.5) }
}
// progress 0...1 from a drag or scroll position
let pose = timeline.value(progress: progress)
```

This turns any choreography into something a finger can drive, such as onboarding illustrations tied to a scroll position.

## Keep the content closure cheap

The content closure runs every frame. Apply transforms only. Don't build expensive subtrees, format strings, or read environment there. The closure is `@Sendable`, so capture outside values with a capture list.

## Haptics and keyframes

Fire the haptic at the **commit** (the tap), not at a keyframe. The ear and hand forgive a reaction that starts on touch. If a haptic must land on an impact inside the choreography (a drop that hits the floor), drive that step with `withAnimation(_:_:completion:)` and fire in the completion. Don't try to sync a delay to a keyframe time.

## Reduce Motion

Under Reduce Motion, don't run the choreography. Change the end state with `Motion.reduced`, or let a system symbol effect (which adapts itself) carry the reaction. In practice, only increment the keyframe trigger when `reduceMotion` is false. Keep the haptic either way.

## Template

`templates/Keyframes.swift`: `LikeButton` (multi-track keyframes with a Reduce Motion gate and haptic), `PulseBadge` (`PhaseAnimator`), and `ScrubbableKeyframes` (`KeyframeTimeline` driven by a slider).
