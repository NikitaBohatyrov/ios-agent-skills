import SwiftUI

// Keyframes: choreograph a sequence.
// Requires MotionTokens.swift.

// MARK: - Like button: independent keyframe tracks

struct LikePose {
    var scale: CGFloat = 1
    var lift: CGFloat = 0
    var tilt: Angle = .zero
}

/// Squash (anticipation), pop, lift and tilt run on separate tracks, so the reaction
/// reads as choreography. The haptic fires on the tap (commit), not on a keyframe.
struct LikeButton: View {
    @Binding var isLiked: Bool

    @State private var choreographyTrigger = 0
    @State private var hapticTrigger = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Button {
            isLiked.toggle()
            guard isLiked else { return }
            hapticTrigger += 1
            if !reduceMotion { choreographyTrigger += 1 }   // Reduce Motion: symbol swap only
        } label: {
            Image(systemName: isLiked ? "heart.fill" : "heart")
                .font(.title)
                .foregroundStyle(isLiked ? Color.pink : Color.secondary)
                .contentTransition(.symbolEffect(.replace))
                .keyframeAnimator(initialValue: LikePose(), trigger: choreographyTrigger) { content, pose in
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
        }
        .buttonStyle(.plain)
        .sensoryFeedback(.impact(weight: .light), trigger: hapticTrigger)
        .accessibilityLabel(isLiked ? "Unlike" : "Like")
    }
}

// MARK: - Pulse badge: PhaseAnimator for named steps

enum PulsePhase: CaseIterable {
    case rest, grow, settle
}

/// Pulses once each time `count` changes. Use for "something new arrived", not for idle loops.
struct PulseBadge: View {
    var count: Int

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Text(count, format: .number)
            .font(.caption.bold())
            .monospacedDigit()
            .contentTransition(.numericText(value: Double(count)))
            .padding(.horizontal, 8)
            .padding(.vertical, 4)
            .background(.red, in: .capsule)
            .foregroundStyle(.white)
            // A constant trigger under Reduce Motion means the phases never run.
            .phaseAnimator(PulsePhase.allCases, trigger: reduceMotion ? 0 : count) { content, phase in
                content
                    .scaleEffect(phase == .grow ? 1.25 : 1)
                    .opacity(phase == .settle ? 0.92 : 1)
            } animation: { phase in
                switch phase {
                case .rest: .smooth(duration: 0.2)
                case .grow: .bouncy(duration: 0.25)
                case .settle: .smooth(duration: 0.3)
                }
            }
            .animation(Motion.toggle, value: count)
    }
}

// MARK: - Scrubbing: KeyframeTimeline driven by any progress value

/// Evaluates a choreography at an arbitrary progress, e.g. from a slider, drag or scroll.
struct ScrubbableKeyframes: View {
    @State private var progress = 0.0

    private let timeline = KeyframeTimeline(initialValue: LikePose()) {
        KeyframeTrack(\.scale) {
            CubicKeyframe(1.4, duration: 0.5)
            CubicKeyframe(1.0, duration: 0.5)
        }
        KeyframeTrack(\.tilt) {
            CubicKeyframe(.degrees(-20), duration: 0.3)
            CubicKeyframe(.degrees(20), duration: 0.4)
            CubicKeyframe(.zero, duration: 0.3)
        }
        KeyframeTrack(\.lift) {
            CubicKeyframe(-30, duration: 0.5)
            CubicKeyframe(0, duration: 0.5)
        }
    }

    var body: some View {
        let pose = timeline.value(progress: progress)
        VStack(spacing: 40) {
            Image(systemName: "star.fill")
                .font(.system(size: 56))
                .foregroundStyle(.yellow)
                .scaleEffect(pose.scale)
                .rotationEffect(pose.tilt)
                .offset(y: pose.lift)
            Slider(value: $progress, in: 0...1)
                .accessibilityLabel("Animation progress")
        }
        .padding(32)
    }
}

// MARK: - Preview

#Preview("Keyframes") {
    @Previewable @State var isLiked = false
    @Previewable @State var count = 3

    VStack(spacing: 40) {
        LikeButton(isLiked: $isLiked)
        Button("New message") { count += 1 }
            .overlay(alignment: .topTrailing) { PulseBadge(count: count).offset(x: 28, y: -14) }
        ScrubbableKeyframes()
    }
    .padding(32)
}
