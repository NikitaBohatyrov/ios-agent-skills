import SpriteKit
import SwiftUI

// Physics: let forces drive motion.
// Level 1 (momentum) lives in Gestures.swift. This file covers level 2 (closed-form,
// stateless kinematics) and level 4 (a SpriteKit rigid-body world).

// MARK: - Level 2: closed-form bounce

/// Drops its content from `dropHeight` and bounces it to rest, computed as a pure function
/// of time: no per-frame state, nothing to explode, restartable at any moment.
struct BounceDrop<Content: View>: View {
    /// Change this to replay the drop.
    var trigger: Int
    var dropHeight: CGFloat = 240
    /// Points per second squared. About 2000–3000 reads as "real" on a phone.
    var gravity: Double = 2400
    /// Fraction of speed kept per bounce, 0...1.
    var restitution: Double = 0.55
    @ViewBuilder var content: Content

    @State private var start: Date?
    @State private var landingCount = 0
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        TimelineView(.animation(paused: start == nil)) { timeline in
            let elapsed = start.map { timeline.date.timeIntervalSince($0) } ?? .infinity
            content.offset(y: -height(at: elapsed))
        }
        .onChange(of: trigger) {
            // Reduce Motion: no drop, the content just stays at rest.
            start = reduceMotion ? nil : .now
        }
        .task(id: start) {
            // Stop the timeline once the motion has settled, so it doesn't tick forever.
            // The haptic lands on the computed impact time; a retrigger cancels this task.
            guard start != nil else { return }
            do {
                try await Task.sleep(for: .seconds(firstImpactTime))
                landingCount += 1
                try await Task.sleep(for: .seconds(settleTime - firstImpactTime))
                start = nil
            } catch {
                return   // cancelled by a new drop
            }
        }
        .sensoryFeedback(.impact(weight: .medium), trigger: landingCount)
    }

    private var firstImpactTime: Double {
        (2 * Double(dropHeight) / gravity).squareRoot()
    }

    /// Clamped so the bounce loop always terminates.
    private var bounciness: Double { min(max(restitution, 0), 0.95) }

    /// Height above the resting position `t` seconds after the drop.
    private func height(at t: Double) -> CGFloat {
        let fall = firstImpactTime
        if t < fall { return dropHeight - CGFloat(0.5 * gravity * t * t) }
        var time = t - fall
        var speed = gravity * fall * bounciness    // launch speed after the first impact
        while speed > 30 {                         // stop when bounces are imperceptible
            let flight = 2 * speed / gravity
            if time < flight { return CGFloat(speed * time - 0.5 * gravity * time * time) }
            time -= flight
            speed *= bounciness
        }
        return 0
    }

    /// Total time until the last perceptible bounce ends.
    private var settleTime: Double {
        var total = firstImpactTime
        var speed = gravity * firstImpactTime * bounciness
        while speed > 30 {
            total += 2 * speed / gravity
            speed *= bounciness
        }
        return total
    }
}

// MARK: - Level 4: SpriteKit rigid-body world

/// A transparent physics world whose walls follow the view's size.
final class PhysicsPlaygroundScene: SKScene {
    private let maxBodies = 80

    override func didMove(to view: SKView) {
        backgroundColor = .clear
        physicsWorld.gravity = CGVector(dx: 0, dy: -9.8)
        physicsBody = SKPhysicsBody(edgeLoopFrom: frame)
    }

    override func didChangeSize(_ oldSize: CGSize) {
        super.didChangeSize(oldSize)
        physicsBody = SKPhysicsBody(edgeLoopFrom: frame)
    }

    /// Drops a ball at a point in SpriteKit coordinates (origin bottom-left).
    func dropBall(at point: CGPoint, color: UIColor) {
        let radius = CGFloat.random(in: 14...26)
        let ball = SKShapeNode(circleOfRadius: radius)   // fine for dozens; use SKSpriteNode beyond that
        ball.fillColor = color
        ball.strokeColor = .clear
        ball.position = point

        let body = SKPhysicsBody(circleOfRadius: radius)
        body.restitution = 0.5
        body.friction = 0.3
        body.linearDamping = 0.2
        ball.physicsBody = body
        addChild(ball)

        // Cap the world so performance stays flat.
        if children.count > maxBodies { children.first?.removeFromParent() }
    }
}

/// Tap anywhere to drop a ball. Balls fall, bounce, collide and stack.
struct PhysicsPlayground: View {
    @State private var scene: PhysicsPlaygroundScene = {
        let scene = PhysicsPlaygroundScene()
        scene.scaleMode = .resizeFill
        return scene
    }()

    @State private var dropCount = 0
    private static let palette: [UIColor] = [.systemPink, .systemOrange, .systemTeal, .systemIndigo, .systemMint]

    var body: some View {
        SpriteView(scene: scene, preferredFramesPerSecond: 120, options: [.allowsTransparency])
            .onTapGesture { location in
                // SwiftUI's origin is top-left; SpriteKit's is bottom-left.
                let point = CGPoint(x: location.x, y: scene.size.height - location.y)
                scene.dropBall(at: point, color: Self.palette.randomElement() ?? .systemTeal)
                dropCount += 1
            }
            .sensoryFeedback(.impact(weight: .light), trigger: dropCount)
            .accessibilityLabel("Physics playground")
            .accessibilityHint("Double-tap to drop a ball")
    }
}

// MARK: - Preview

#Preview("Physics") {
    @Previewable @State var drops = 0

    VStack(spacing: 24) {
        BounceDrop(trigger: drops) {
            Image(systemName: "star.circle.fill")
                .font(.system(size: 64))
                .foregroundStyle(.yellow)
        }
        .frame(height: 300, alignment: .bottom)

        Button("Drop") { drops += 1 }
            .buttonStyle(.glassProminent)

        PhysicsPlayground()
            .frame(height: 320)
            .background(.quaternary, in: .rect(cornerRadius: 24))
    }
    .padding()
}
