import SwiftUI

// Skeletal rigs: pose a connected character.
// A rig is a hierarchy of bones; each rotates around its joint and carries its children.
// Animate a few joint angles with keyframes and the whole character moves.

// MARK: - Pose

/// One pose = one angle per joint. Angles are Animatable, so keyframe tracks can drive them.
struct Pose {
    /// Whole-body lean around the feet.
    var lean: Angle = .zero
    /// 0° = arm hanging straight down. Negative raises it outward and up (counter-clockwise).
    var shoulder: Angle = .degrees(-12)
    var elbow: Angle = .degrees(-18)
    var wrist: Angle = .zero

    static let rest = Pose()
}

// MARK: - Bone

/// A limb segment whose joint is its top-center. The child hangs from this bone's far end,
/// overlapping by the radius so joints look connected. Rotating this bone around
/// `anchor: .top` carries the child with it; that is the whole rig.
struct Bone<Child: View>: View {
    var length: CGFloat
    var width: CGFloat
    var color: Color = .blue
    @ViewBuilder var child: Child

    var body: some View {
        Capsule()
            .fill(color)
            .frame(width: width, height: length)
            .overlay(alignment: .bottom) {
                // computeValue is @Sendable: capture `width` instead of `self`.
                child.alignmentGuide(VerticalAlignment.bottom) { [width] dimensions in
                    dimensions[.top] + width / 2
                }
            }
    }
}

// MARK: - The character

/// A blob mascot with one two-bone arm. `rotationEffect` never changes layout,
/// so the rig can't reflow mid-animation and stays cheap to render.
struct MascotRig: View {
    var pose: Pose
    var bodyColor: Color = .blue

    var body: some View {
        ZStack(alignment: .topLeading) {
            RoundedRectangle(cornerRadius: 56, style: .continuous)
                .fill(bodyColor.gradient)
                .frame(width: 150, height: 180)
                .overlay(alignment: .top) { face.padding(.top, 52) }

            // Upper arm → forearm → hand, attached at the shoulder.
            Bone(length: 46, width: 22, color: bodyColor) {
                Bone(length: 42, width: 20, color: bodyColor) {
                    Circle()
                        .fill(bodyColor)
                        .frame(width: 26, height: 26)
                        .rotationEffect(pose.wrist, anchor: .top)
                }
                .rotationEffect(pose.elbow, anchor: .top)       // around the elbow
            }
            .rotationEffect(pose.shoulder, anchor: .top)        // around the shoulder
            .offset(x: 126, y: 70)                              // shoulder position on the body
        }
        .frame(width: 260, height: 240, alignment: .bottomLeading)
        .rotationEffect(pose.lean, anchor: .bottom)
        .accessibilityElement()
        .accessibilityLabel("Mascot")
    }

    private var face: some View {
        VStack(spacing: 10) {
            HStack(spacing: 26) {
                Capsule().frame(width: 9, height: 16)
                Capsule().frame(width: 9, height: 16)
            }
            Circle()
                .trim(from: 0.1, to: 0.4)                       // lower arc = smile
                .stroke(style: StrokeStyle(lineWidth: 4, lineCap: .round))
                .frame(width: 34, height: 34)
                .offset(y: -20)
        }
        .foregroundStyle(.black.opacity(0.75))
    }
}

// MARK: - Waving: one keyframe track per joint

/// Waves once per trigger change. The body leans first (anticipation), the elbow oscillates
/// while the shoulder holds, and the wrist lags the forearm (follow-through).
struct WavingMascot: View {
    var trigger: Int

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        // Reduce Motion: a constant trigger keeps the rig in its rest pose.
        KeyframeAnimator(initialValue: Pose.rest, trigger: reduceMotion ? 0 : trigger) { pose in
            MascotRig(pose: pose)
        } keyframes: { _ in
            KeyframeTrack(\.lean) {
                SpringKeyframe(.degrees(-4), duration: 0.35, spring: .bouncy)
                LinearKeyframe(.degrees(-4), duration: 1.25)
                SpringKeyframe(.zero, duration: 0.5, spring: .smooth)
            }
            KeyframeTrack(\.shoulder) {
                LinearKeyframe(Pose.rest.shoulder, duration: 0.05)                 // starts after the lean
                SpringKeyframe(.degrees(-145), duration: 0.45, spring: .snappy)    // raise
                LinearKeyframe(.degrees(-145), duration: 1.1)                      // hold while waving
                SpringKeyframe(Pose.rest.shoulder, duration: 0.5, spring: .smooth) // lower
            }
            KeyframeTrack(\.elbow) {
                LinearKeyframe(.degrees(-10), duration: 0.5)
                CubicKeyframe(.degrees(28), duration: 0.18)
                CubicKeyframe(.degrees(-22), duration: 0.18)
                CubicKeyframe(.degrees(28), duration: 0.18)
                CubicKeyframe(.degrees(-22), duration: 0.18)
                CubicKeyframe(.degrees(28), duration: 0.18)
                CubicKeyframe(.degrees(-10), duration: 0.2)
                SpringKeyframe(Pose.rest.elbow, duration: 0.5, spring: .smooth)
            }
            KeyframeTrack(\.wrist) {
                LinearKeyframe(.zero, duration: 0.56)                              // lags the elbow
                CubicKeyframe(.degrees(18), duration: 0.18)
                CubicKeyframe(.degrees(-14), duration: 0.18)
                CubicKeyframe(.degrees(18), duration: 0.18)
                CubicKeyframe(.degrees(-14), duration: 0.18)
                CubicKeyframe(.degrees(18), duration: 0.18)
                SpringKeyframe(.zero, duration: 0.6, spring: .smooth)
            }
        }
    }
}

// MARK: - Two-bone IK (reach toward a point)

/// Shoulder and elbow angles (radians, 0 = pointing along +x) so an arm with bone lengths
/// `l1` and `l2` reaches `target`, given relative to the shoulder. Convert to the rig's
/// convention (bones point down at 0°: subtract π/2) and animate with `Motion.release`.
func twoBoneIK(target: CGPoint, l1: CGFloat, l2: CGFloat) -> (shoulder: CGFloat, elbow: CGFloat) {
    let distance = min(hypot(target.x, target.y), l1 + l2 - 0.001)   // clamp to reachable
    let cosElbow = (distance * distance - l1 * l1 - l2 * l2) / (2 * l1 * l2)
    let elbow = acos(max(-1, min(1, cosElbow)))
    let shoulder = atan2(target.y, target.x) - atan2(l2 * sin(elbow), l1 + l2 * cos(elbow))
    return (shoulder, elbow)
}

// MARK: - Preview

#Preview("Skeletal rig") {
    @Previewable @State var waves = 0

    VStack(spacing: 32) {
        WavingMascot(trigger: waves)
        Button("Say hi") { waves += 1 }
            .buttonStyle(.glassProminent)
    }
    .padding()
}
