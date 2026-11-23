# Particles: celebrate with many pieces

Particles are for **rare, earned moments**: finishing onboarding, completing the last task, a streak milestone, a purchase. Used on every tap they turn into noise. Think "once per achievement", and keep each burst under about 1.5 seconds.

## Pick the engine

| Burst | Tool |
|---|---|
| Up to ~300 pieces: confetti, sparkles, hearts, emoji | **`Canvas` + `TimelineView`** (pure SwiftUI, template included) |
| Thousands of pieces, continuous emitters (snow, fire, smoke), designer-tuned in a visual editor | **SpriteKit** `SKEmitterNode` from an `.sks` file in a transparent `SpriteView` |
| A few large pieces that need layout or interaction | Regular views with keyframes, not particles |

## Stateless particles

Store **initial conditions** per particle (velocity, spin, color, size, seed) and compute each frame's position as a **pure function of elapsed time**. There is no per-frame state mutation, so nothing accumulates error, the burst is deterministic, and a retrigger restarts cleanly.

Projectile with linear air drag, which has an exact closed form:

```swift
// k: drag (1/s), g: gravity (pt/s²), v0: initial velocity (pt/s)
let decay = (1 - exp(-k * t)) / k
let x = origin.x + v0.dx * decay
let y = origin.y + v0.dy * decay + g / k * (t - decay)   // terminal fall speed = g / k
```

Drag is what makes confetti feel like paper. It shoots out fast, slows, then drifts down at terminal velocity. Good starting values: `k ≈ 2.2`, `g ≈ 1400`, launch speed 450–950 pt/s in an upward cone.

## Drawing fast in Canvas

```swift
TimelineView(.animation(paused: burstStart == nil)) { timeline in
    Canvas { context, size in
        let t = timeline.date.timeIntervalSince(burstStart ?? timeline.date)
        for particle in particles {
            let p = particle.position(at: t, from: origin)
            var ctx = context                         // value copy, so the transform is local
            ctx.translateBy(x: p.x, y: p.y)
            ctx.rotate(by: .radians(particle.spin * t))
            ctx.scaleBy(x: cos(particle.flutter * t), y: 1)   // fake 3D tumble
            ctx.opacity = fade(t)
            ctx.fill(particle.path, with: .color(particle.color))
        }
    }
}
```

- Copy `GraphicsContext` per particle for local transforms. It is a value type.
- For complex particles (SF Symbols, emoji, gradient shapes), draw them once via `Canvas(symbols:)` and `context.resolveSymbol(id:)`, then stamp the resolved symbol.
- Vary size, speed, spin and color a little. Uniform particles look fake.
- Fade out over the last 30% of the lifetime instead of popping.
- **Stop the clock.** Pause the `TimelineView` when the burst ends. An idle `.animation` timeline still ticks every frame.

## Placement

- Particles fly outside their source view, so place the emitter in a **full-screen overlay**. Pass the origin in the overlay's coordinate space (`onGeometryChange` on the source, reading `frame(in: .named("…"))`).
- `.allowsHitTesting(false)` so the overlay never eats taps, and `.accessibilityHidden(true)` because particles are decoration.
- Emit from the thing that caused the celebration (the completed ring, the button). It ties cause to effect.

## SpriteKit emitters

```swift
let scene = SKScene(size: size)
scene.backgroundColor = .clear
if let emitter = SKEmitterNode(fileNamed: "Sparkles") {      // designed in Xcode's particle editor
    emitter.position = origin                                // bottom-left origin: flip Y
    emitter.numParticlesToEmit = 200                         // a burst, not an endless stream
    scene.addChild(emitter)
}
SpriteView(scene: scene, options: [.allowsTransparency])
```

Remove the emitter (or the whole view) after its particles' lifetime.

## Pairing

- Haptic: `.success` at the burst. For a bigger moment, a short Core Haptics pattern of sparkly transients (`haptics.md`).
- Announce the achievement for VoiceOver users: `AccessibilityNotification.Announcement("All tasks done").post()`. The confetti carries no information for them.

## Reduce Motion

Don't burst. Show a static acknowledgement instead (checkmark, badge, short text) with `Motion.reduced`. Keep the haptic and the announcement.

## Template

`templates/Particles.swift`: `ConfettiBurst`, a stateless `Canvas` confetti emitter with drag physics, tumble, fade, a seeded RNG, an auto-stopping timeline and a Reduce Motion gate.
