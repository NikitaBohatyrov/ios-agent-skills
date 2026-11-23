# Physics: let forces drive motion

"Physics" covers a range, from a spring that remembers the finger's speed to a world of colliding bodies. Use the lightest level that produces the feeling. Each step up costs more code, more CPU, and more ways to go wrong.

| Level | Feels like | Tool | Cost |
|---|---|---|---|
| 1. Momentum | throw-to-dismiss, flick a sheet, fling a carousel | spring with tracked velocity (`gestures.md`) | free |
| 2. Scripted forces | a badge drops in and bounces, a coin arcs into a wallet | closed-form kinematics as a function of time in `TimelineView` | tiny, deterministic |
| 3. Small simulation | magnets, tethered blobs, a few interacting dots | fixed-step integrator in an `@Observable` model, stepped by `TimelineView` | moderate |
| 4. Rigid-body world | many objects colliding, stacking, joints, tilt-to-roll | SpriteKit `SpriteView` + `SKPhysicsBody` | engine |

Ninety percent of app work is level 1 or 2.

## Level 2: closed-form, stateless physics

When the motion is scripted (it always plays the same way), compute position as a pure function of elapsed time. There is no per-frame state, so it can't explode, and it is trivially interruptible: restart from `t = 0`.

```swift
/// Height above the floor `t` seconds after dropping from `h` (gravity g, restitution e).
func bounceHeight(at t: Double, from h: Double, g: Double = 2400, e: Double = 0.55) -> Double {
    let fall = (2 * h / g).squareRoot()
    if t < fall { return h - 0.5 * g * t * t }
    var time = t - fall
    var v = g * fall * e                       // launch speed after the first impact
    while v > 30 {                             // stop when bounces become imperceptible
        let flight = 2 * v / g
        if time < flight { return v * time - 0.5 * g * time * time }
        time -= flight
        v *= e
    }
    return 0
}
```

Drive it from `TimelineView(.animation(paused:))` and pause the timeline once the motion settles, so it isn't ticking forever (see the `BounceDrop` template).

Projectile with air drag (confetti, thrown items) has a closed form too: with drag `k`, `x(t) = x0 + vx0 * (1 - e^(-k t)) / k`. `particles.md` uses this.

Units: SwiftUI points, seconds. Gravity of about 2000–3000 pt/s² reads as "real" on a phone screen. Restitution of 0.4–0.6 gives a satisfying bounce.

## Level 3: a small simulation

```swift
@Observable @MainActor
final class Simulation {
    var bodies: [Body] = []
    var isAtRest: Bool { bodies.allSatisfy(\.isSleeping) }
    private var last: Date?
    private var accumulator = 0.0
    private let step = 1.0 / 120.0

    func advance(to now: Date) {
        defer { last = now }
        guard let last else { return }
        accumulator += min(now.timeIntervalSince(last), 1.0 / 30.0)   // clamp after a hitch
        while accumulator >= step {
            integrate(step)                                            // semi-implicit Euler
            accumulator -= step
        }
    }
    private func integrate(_ dt: Double) { /* v += a*dt; p += v*dt; resolve constraints */ }
}

TimelineView(.animation(paused: simulation.isAtRest)) { timeline in
    Canvas { context, size in /* draw simulation.bodies */ }
        .onChange(of: timeline.date) { _, now in simulation.advance(to: now) }
}
```

Rules that prevent "exploding" physics:
- **Fixed timestep** with an accumulator. Variable `dt` makes springs unstable.
- **Clamp `dt`** after hitches (app switch, breakpoint). Otherwise objects tunnel through walls.
- **Semi-implicit Euler** (update velocity, then position with the new velocity) is stable enough for UI. Add damping (`v *= 0.98`) to bleed energy.
- **Sleep** bodies under a velocity threshold and pause the `TimelineView` when everything sleeps.

## Level 4: SpriteKit physics world

```swift
final class PlaygroundScene: SKScene {
    override func didMove(to view: SKView) {
        backgroundColor = .clear
        physicsWorld.gravity = CGVector(dx: 0, dy: -9.8)
    }
    override func didChangeSize(_ oldSize: CGSize) {
        physicsBody = SKPhysicsBody(edgeLoopFrom: frame)   // walls follow the view size
    }
}

SpriteView(scene: scene, options: [.allowsTransparency])
```

- Keep the scene in `@State` so it survives view updates. With `scaleMode = .resizeFill` the scene size tracks the view.
- SpriteKit's origin is bottom-left. Flip Y when converting a SwiftUI tap location.
- Use `SKSpriteNode` with textures for anything beyond a few dozen nodes. `SKShapeNode` is slow at scale.
- Cap the number of bodies and remove off-screen ones.
- Tilt-to-roll: feed `CMMotionManager` device-motion gravity into `physicsWorld.gravity`. Stop updates when the view disappears.
- Contact haptics: implement `SKPhysicsContactDelegate` and fire a light impact for contacts above an impulse threshold, at most one every ~80 ms.

## When not to simulate

If the user can't influence the outcome and it plays the same way each time, it is choreography: use keyframes or the closed form. Simulations are for motion that depends on input or on many interacting parts.

## Reduce Motion

Show the end state (badge in place, items settled), or replace the drop with a short fade and scale. User-driven physics such as a tap-to-drop playground can stay, without camera shake or screen-wide motion.

## Template

`templates/Physics.swift`: `BounceDrop` (closed-form drop with a paused timeline) and `PhysicsPlayground` (SpriteKit world with tap-to-drop, edge walls and a node cap).
