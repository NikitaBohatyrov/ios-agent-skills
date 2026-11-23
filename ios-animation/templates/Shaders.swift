import SwiftUI

// Shaders: transform the pixels.
// Requires Shaders.metal in the app target and MotionTokens.swift.

// MARK: - Dissolve: a shader parameter that animates with springs and transitions

/// `progress` animates with any `withAnimation`, so this works as a modifier or a transition.
@Animatable
struct DissolveEffect: ViewModifier {
    /// 0 = visible, 1 = gone.
    var progress: Double
    @AnimatableIgnored var grain: Double = 14
    @AnimatableIgnored var edgeColor: Color = .orange

    func body(content: Content) -> some View {
        content.colorEffect(
            ShaderLibrary.dissolve(.float(progress), .float(grain), .color(edgeColor)),
            isEnabled: progress > 0
        )
    }
}

extension AnyTransition {
    /// Dissolves out on removal, appears with a fade. Under Reduce Motion, a plain fade.
    static func dissolve(reduceMotion: Bool) -> AnyTransition {
        guard !reduceMotion else { return .opacity }
        return .asymmetric(
            insertion: .opacity,
            removal: .modifier(active: DissolveEffect(progress: 1), identity: DissolveEffect(progress: 0))
        )
    }
}

// MARK: - Wave: time-driven distortion

/// Gently waves the content like a flag while `isActive`. Paused under Reduce Motion.
struct WaveEffect: ViewModifier {
    var isActive = true
    var amplitude: CGFloat = 6
    var wavelength: CGFloat = 24

    @State private var start = Date.now
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func body(content: Content) -> some View {
        let active = isActive && !reduceMotion
        TimelineView(.animation(paused: !active)) { timeline in
            // Time since start, not since 2001: shaders use 32-bit floats.
            let time = timeline.date.timeIntervalSince(start)
            content.distortionEffect(
                ShaderLibrary.wave(.float(time), .float(amplitude), .float(wavelength)),
                maxSampleOffset: CGSize(width: 0, height: amplitude),
                isEnabled: active
            )
        }
    }
}

// MARK: - Ripple: layer effect from the touch point

private struct RippleModifier: ViewModifier {
    var origin: CGPoint
    var elapsed: TimeInterval
    var duration: TimeInterval
    var amplitude: CGFloat = 12

    func body(content: Content) -> some View {
        content.layerEffect(
            ShaderLibrary.ripple(
                .float2(origin),
                .float(elapsed),
                .float(amplitude),   // amplitude (pt)
                .float(15),          // frequency
                .float(8),           // decay
                .float(1200)         // speed (pt/s)
            ),
            maxSampleOffset: CGSize(width: amplitude, height: amplitude),
            isEnabled: elapsed > 0 && elapsed < duration
        )
    }
}

/// Ripples the content from wherever it's tapped. A one-shot keyframe animation from 0 to
/// `duration` supplies the elapsed time. Under Reduce Motion, taps still work but don't ripple.
struct RippleOnTap: ViewModifier {
    var duration: TimeInterval = 1.2
    var onTap: () -> Void = {}

    @State private var origin: CGPoint = .zero
    @State private var trigger = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func body(content: Content) -> some View {
        content
            .keyframeAnimator(initialValue: 0.0, trigger: trigger) { [origin, duration] view, elapsed in
                view.modifier(RippleModifier(origin: origin, elapsed: elapsed, duration: duration))
            } keyframes: { _ in
                MoveKeyframe(0.0)
                LinearKeyframe(duration, duration: duration)
            }
            .onTapGesture { location in
                onTap()
                guard !reduceMotion else { return }
                origin = location
                trigger += 1
            }
    }
}

extension View {
    func rippleOnTap(duration: TimeInterval = 1.2, onTap: @escaping () -> Void = {}) -> some View {
        modifier(RippleOnTap(duration: duration, onTap: onTap))
    }

    func wave(isActive: Bool = true, amplitude: CGFloat = 6, wavelength: CGFloat = 24) -> some View {
        modifier(WaveEffect(isActive: isActive, amplitude: amplitude, wavelength: wavelength))
    }
}

// MARK: - Aurora: an animated MeshGradient (no Metal needed)

/// A slowly breathing mesh-gradient background. Throttled to 30 fps, paused under
/// Reduce Motion and when the scene isn't active. Keep it behind content, never on glass.
struct AuroraBackground: View {
    var colors: [Color] = [
        .indigo, .purple, .pink,
        .blue, .mint, .purple,
        .indigo, .teal, .blue,
    ]

    @State private var start = Date.now
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        let animating = !reduceMotion && scenePhase == .active
        TimelineView(.animation(minimumInterval: 1.0 / 30.0, paused: !animating)) { timeline in
            let t = animating ? timeline.date.timeIntervalSince(start) : 0
            MeshGradient(width: 3, height: 3, points: points(at: t), colors: colors)
        }
        .ignoresSafeArea()
        .accessibilityHidden(true)
    }

    /// Corner points stay fixed; edge points slide along their edge; the center wanders.
    private func points(at t: Double) -> [SIMD2<Float>] {
        let a = Float(sin(t * 0.6)) * 0.12
        let b = Float(cos(t * 0.45)) * 0.12
        return [
            SIMD2(0, 0), SIMD2(0.5 + a, 0), SIMD2(1, 0),
            SIMD2(0, 0.5 + b), SIMD2(0.5 + b, 0.5 + a), SIMD2(1, 0.5 - a),
            SIMD2(0, 1), SIMD2(0.5 - b, 1), SIMD2(1, 1),
        ]
    }
}

// MARK: - Preview

#Preview("Shaders") {
    @Previewable @State var showCard = true
    @Previewable @State var taps = 0

    ZStack {
        AuroraBackground()

        VStack(spacing: 28) {
            if showCard {
                RoundedRectangle(cornerRadius: 28, style: .continuous)
                    .fill(.white)
                    .frame(width: 240, height: 150)
                    .overlay { Text("Dissolve me").font(.title2.bold()).foregroundStyle(.black) }
                    .transition(.dissolve(reduceMotion: false))
            }
            Button(showCard ? "Dissolve" : "Bring back") {
                withAnimation(.easeIn(duration: 0.9)) { showCard.toggle() }
            }
            .buttonStyle(.glass)

            Text("Tap to ripple")
                .font(.title.bold())
                .foregroundStyle(.white)
                .frame(width: 260, height: 120)
                .background(.indigo, in: .rect(cornerRadius: 24))
                .rippleOnTap { taps += 1 }
                .sensoryFeedback(.impact(flexibility: .soft, intensity: 0.6), trigger: taps)

            Text("Waving")
                .font(.largeTitle.bold())
                .foregroundStyle(.white)
                .padding()
                .wave()
        }
    }
}
