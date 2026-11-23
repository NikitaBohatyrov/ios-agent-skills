import SwiftUI

// Particles: celebrate with many pieces.
// Stateless confetti: each particle's position is a pure function of its initial conditions
// and the time since the burst. Nothing is mutated per frame.

// MARK: - Seeded randomness (deterministic bursts, reproducible in previews and tests)

/// `nonisolated` so the conformance works under default MainActor isolation (Swift 6.1+).
nonisolated struct SplitMix64: RandomNumberGenerator {
    private var state: UInt64
    init(seed: UInt64) { state = seed }
    mutating func next() -> UInt64 {
        state &+= 0x9E37_79B9_7F4A_7C15
        var z = state
        z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
        z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
        return z ^ (z >> 31)
    }
}

// MARK: - Particle

struct ConfettiParticle {
    enum Kind: CaseIterable { case rectangle, circle, streamer }

    var velocity: CGVector      // pt/s at launch
    var spin: Double            // rad/s
    var flutter: Double         // rad/s of the fake 3D tumble
    var phase: Double
    var size: CGSize
    var color: Color
    var kind: Kind

    /// Drag (1/s) and gravity (pt/s²). Terminal fall speed is gravity / drag.
    static let drag = 2.2
    static let gravity = 1400.0

    static func random(using rng: inout SplitMix64, colors: [Color]) -> ConfettiParticle {
        let angle = Double.random(in: (-0.85 * .pi)...(-0.15 * .pi), using: &rng)   // upward cone
        let speed = Double.random(in: 450...950, using: &rng)
        let kind = Kind.allCases.randomElement(using: &rng) ?? .rectangle
        let width = Double.random(in: 6...10, using: &rng)
        return ConfettiParticle(
            velocity: CGVector(dx: cos(angle) * speed, dy: sin(angle) * speed),
            spin: Double.random(in: -8...8, using: &rng),
            flutter: Double.random(in: 6...14, using: &rng),
            phase: Double.random(in: 0...(2 * .pi), using: &rng),
            size: kind == .streamer ? CGSize(width: 4, height: width * 2.2) : CGSize(width: width, height: width * 0.6),
            color: colors.randomElement(using: &rng) ?? .pink,
            kind: kind
        )
    }

    /// Exact solution of projectile motion with linear drag.
    func position(at t: Double, from origin: CGPoint) -> CGPoint {
        let k = Self.drag
        let decay = (1 - exp(-k * t)) / k
        return CGPoint(
            x: origin.x + velocity.dx * decay,
            y: origin.y + velocity.dy * decay + Self.gravity / k * (t - decay)
        )
    }

    var path: Path {
        let rect = CGRect(x: -size.width / 2, y: -size.height / 2, width: size.width, height: size.height)
        switch kind {
        case .rectangle: return Path(rect)
        case .circle: return Path(ellipseIn: CGRect(x: -size.width / 2, y: -size.width / 2, width: size.width, height: size.width))
        case .streamer: return Path(roundedRect: rect, cornerRadius: 2)
        }
    }
}

// MARK: - Burst view

/// Place in a full-screen overlay. Pass `emitter` in this view's coordinate space
/// (nil = center). Changing `trigger` fires a burst; the timeline stops when it ends.
struct ConfettiBurst: View {
    var trigger: Int
    var emitter: CGPoint?
    var count = 90
    var duration: TimeInterval = 1.6
    var colors: [Color] = [.pink, .orange, .yellow, .mint, .blue, .purple]

    @State private var burstStart: Date?
    @State private var particles: [ConfettiParticle] = []
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        TimelineView(.animation(paused: burstStart == nil)) { timeline in
            Canvas { context, size in
                guard let burstStart else { return }
                let t = timeline.date.timeIntervalSince(burstStart)
                guard t >= 0, t < duration else { return }
                let origin = emitter ?? CGPoint(x: size.width / 2, y: size.height / 2)
                let fadeStart = duration * 0.7
                let opacity = t < fadeStart ? 1 : max(0, 1 - (t - fadeStart) / (duration - fadeStart))

                for particle in particles {
                    let p = particle.position(at: t, from: origin)
                    var ctx = context                                   // value copy: local transform
                    ctx.opacity = opacity
                    ctx.translateBy(x: p.x, y: p.y)
                    ctx.rotate(by: .radians(particle.spin * t + particle.phase))
                    ctx.scaleBy(x: cos(particle.flutter * t + particle.phase), y: 1)   // fake 3D tumble
                    ctx.fill(particle.path, with: .color(particle.color))
                }
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .onChange(of: trigger) {
            guard !reduceMotion else { return }   // Reduce Motion: the caller shows a static acknowledgement
            var rng = SplitMix64(seed: UInt64(truncatingIfNeeded: trigger) &* 0x2545_F491_4F6C_DD1D)
            particles = (0..<count).map { _ in ConfettiParticle.random(using: &rng, colors: colors) }
            burstStart = .now
        }
        .task(id: burstStart) {
            // Stop the clock after the burst so the timeline doesn't tick forever.
            guard burstStart != nil else { return }
            do {
                try await Task.sleep(for: .seconds(duration))
                burstStart = nil
                particles = []
            } catch {
                return   // a new burst started
            }
        }
    }
}

// MARK: - Preview

#Preview("Confetti") {
    @Previewable @State var bursts = 0

    ZStack {
        Button("Celebrate") { bursts += 1 }
            .buttonStyle(.glassProminent)
            .sensoryFeedback(.success, trigger: bursts)
        ConfettiBurst(trigger: bursts)
    }
    .frame(maxWidth: .infinity, maxHeight: .infinity)
}
