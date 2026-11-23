# Skeletal rigs: pose a connected character

A rig is a hierarchy of **bones**. Each bone rotates around its own **joint** and carries its children with it. Rotate the shoulder and the forearm, hand and cup follow. Animate a handful of joint angles and you get a waving, sipping, nodding character without drawing every frame.

## Pick the runtime

| Character | Tool |
|---|---|
| Simple 2D mascot: rigid parts (body, arms, head) rotating at joints | **SwiftUI**: nested views with `rotationEffect(_:anchor:)`, poses driven by keyframes |
| Designer-built rig with bending limbs, mesh deformation, many states | **Rive** bones + state machine (`designer-assets.md`) |
| Game-like characters, inverse kinematics toward targets, physics on limbs | **SpriteKit** `SKNode` hierarchy + `SKConstraint` / reach constraints in a `SpriteView` |
| 3D character with skeletal animation clips | **RealityKit**: a USDZ with animations in `RealityView`, played with `entity.playAnimation(_:)` |

## The SwiftUI rig pattern

**1. A pose is just joint angles.**

```swift
struct Pose {
    var lean: Angle = .zero          // whole body, around the feet
    var shoulder: Angle = .degrees(10)
    var elbow: Angle = .degrees(-20)
    var wrist: Angle = .zero
}
```

**2. A bone hangs its child from its far end.** The joint is the bone's top-center, so `anchor: .top` rotates around the joint.

```swift
struct Bone<Child: View>: View {
    var length: CGFloat
    var width: CGFloat
    @ViewBuilder var child: Child

    var body: some View {
        Capsule()
            .frame(width: width, height: length)
            .overlay(alignment: .bottom) {
                // Put the child's top (its joint) at this bone's bottom, overlapping by the radius.
                child.alignmentGuide(VerticalAlignment.bottom) { [width] d in d[.top] + width / 2 }
            }
    }
}
```

**3. Nest bones. Rotation composes down the chain.**

```swift
Bone(length: 56, width: 22) {                      // upper arm
    Bone(length: 50, width: 20) {                  // forearm
        Hand().rotationEffect(pose.wrist)
    }
    .rotationEffect(pose.elbow, anchor: .top)      // around the elbow
}
.rotationEffect(pose.shoulder, anchor: .top)       // around the shoulder
```

**4. Animate poses with keyframes**, one track per joint:

```swift
KeyframeAnimator(initialValue: Pose(), trigger: waveCount) { pose in
    MascotRig(pose: pose)
} keyframes: { _ in
    KeyframeTrack(\.shoulder) {
        SpringKeyframe(.degrees(-140), duration: 0.45, spring: .snappy)   // raise arm
        LinearKeyframe(.degrees(-140), duration: 1.2)                     // hold while waving
        SpringKeyframe(.degrees(10), duration: 0.5, spring: .smooth)      // lower
    }
    KeyframeTrack(\.elbow) { /* oscillate -20° ↔ 25° three times during the hold */ }
}
```

`rotationEffect` doesn't change layout, so the rig never reflows mid-animation, and it is cheap.

## Making it feel alive

- **Follow-through:** start child joints 30–60 ms after their parent and let them settle later. The hand lags the forearm, which lags the arm.
- **Overlapping action:** the body leans slightly *before* the arm moves (anticipation) and settles *after*.
- **Arcs:** combine the shoulder and elbow so the hand moves on a curve, not a straight line.
- **Idle:** a subtle breathing scale (1.0 ↔ 1.02 over ~3 s) or a blink using a `PhaseAnimator` loop. Pause it off-screen and under Reduce Motion.
- **Keep joints believable:** clamp angles to a plausible range. Elbows don't bend backwards.

## Reaching for a point (2-bone IK)

To make a hand reach toward a touch, solve the two joint angles analytically with the law of cosines:

```swift
/// Shoulder and elbow angles (radians, 0 = pointing along +x) so a 2-bone arm
/// with lengths l1 and l2 reaches `target` relative to the shoulder.
func twoBoneIK(target: CGPoint, l1: CGFloat, l2: CGFloat) -> (shoulder: CGFloat, elbow: CGFloat) {
    let d = min(hypot(target.x, target.y), l1 + l2 - 0.001)          // clamp to reachable
    let cosElbow = (d * d - l1 * l1 - l2 * l2) / (2 * l1 * l2)
    let elbow = acos(max(-1, min(1, cosElbow)))
    let shoulder = atan2(target.y, target.x)
        - atan2(l2 * sin(elbow), l1 + l2 * cos(elbow))
    return (shoulder, elbow)
}
```

Convert to the rig's convention (the bones above point down at 0°, so subtract 90°). Animate toward the solution with `Motion.release` so the arm eases instead of snapping. Negate `elbow` to choose the other bend direction.

## Reduce Motion

Show a single expressive pose (the end of the wave). Stop idle loops. If the character communicates state (happy, thinking, error), switch poses with `Motion.reduced` rather than animating through the motion.

## Template

`templates/SkeletalRig.swift`: `Pose`, `Bone`, `MascotRig` (body, face, two-bone arm), and `WavingMascot` (keyframed wave with lean, elbow oscillation and wrist follow-through, gated by Reduce Motion).
