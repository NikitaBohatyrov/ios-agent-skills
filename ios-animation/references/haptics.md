# Haptics pairing

A haptic is punctuation. It confirms that something **happened**: a commit, a snap, a success, an error. Paired with motion at the same instant, it makes UI feel physical. Sprinkled everywhere, it feels like a buzzing phone.

## When to fire

Fire **once**, at the instant of meaning, synchronized with the visual change:
- **Commit:** a toggle flips, a selection changes, an item is added or deleted.
- **Threshold:** a drag crosses the point where release will commit, or snaps into a detent.
- **Result:** success, warning, error.
- **Contact:** a dragged item lands, or a physics body hits hard.

Never on appear, on scroll frames, on hover, on every keyframe, or for errors the user didn't cause.

## Semantic mapping (SwiftUI `sensoryFeedback`, iOS 17+)

| Event | Feedback |
|---|---|
| Selection change (picker, segmented, tab, chip) | `.selection` |
| Toggle, snap to detent, threshold crossed | `.impact(weight: .light)` or `.impact(flexibility: .rigid, intensity: 0.7)` |
| Drag lift / drop | `.impact(weight: .medium)` / `.impact(weight: .light)` |
| Stepper or slider step, value up or down | `.increase` / `.decrease` |
| Task succeeded, purchase complete | `.success` |
| Recoverable problem | `.warning` |
| Failure (validation, network) | `.error` |
| Recording or timer starts / stops | `.start` / `.stop` |
| Soft, rubbery contact | `.impact(flexibility: .soft, intensity: 0.6)` |

Pick by meaning, not by strength. Semantic types stay consistent with the rest of iOS and adapt to the device.

## The three modifier forms

```swift
// 1. Fire whenever the trigger changes
.sensoryFeedback(.success, trigger: savedCount)

// 2. Fire only when a condition on old/new values holds (e.g. crossing a threshold, not returning)
.sensoryFeedback(.impact(weight: .light), trigger: isPastThreshold) { old, new in !old && new }

// 3. Choose the feedback from the change (nil = no haptic)
.sensoryFeedback(trigger: result) { old, new in
    switch new {
    case .saved:  .success
    case .failed: .error
    default:      nil
    }
}
```

Design triggers so the *same* feedback can fire twice in a row. Use a counter (`successCount += 1`) rather than a Bool that is already `true`.

## Synchronizing with motion

- **At the start (most cases):** change the state and the trigger together. The haptic and the animation start in the same frame.
- **At the end (landing, contact):** fire in the animation's completion: `withAnimation(Motion.release) { … } completion: { landingCount += 1 }`.
- **At a threshold during a gesture:** a derived `Bool` state plus the condition form (form 2).
- **One haptic per beat.** If two would fire within ~100 ms, keep the more meaningful one (`.success` beats `.impact`).

## Core Haptics for signature moments

For a celebration pattern (a rumble and sparkle) use Core Haptics. Keep one engine for the screen's lifetime and check hardware support:

```swift
import CoreHaptics

guard CHHapticEngine.capabilitiesForHardware().supportsHaptics else { return }
let engine = try CHHapticEngine()
engine.resetHandler = { [weak engine] in try? engine?.start() }   // the system may reset it
try engine.start()

let sparkles = (0..<6).map { i in
    CHHapticEvent(eventType: .hapticTransient,
                  parameters: [.init(parameterID: .hapticIntensity, value: 0.5 + Float(i) * 0.08),
                               .init(parameterID: .hapticSharpness, value: 0.9)],
                  relativeTime: 0.12 + Double(i) * 0.06)
}
let swell = CHHapticEvent(eventType: .hapticContinuous,
                          parameters: [.init(parameterID: .hapticIntensity, value: 0.6),
                                       .init(parameterID: .hapticSharpness, value: 0.2)],
                          relativeTime: 0, duration: 0.18)
let player = try engine.makePlayer(with: CHHapticPattern(events: [swell] + sparkles, parameters: []))
try player.start(atTime: CHHapticTimeImmediate)
```

Design longer patterns as `.ahap` files, which a designer can tweak without code changes. Keep custom patterns under about 0.6 s.

## Settings and accessibility

- `sensoryFeedback` and `UIFeedbackGenerator` respect the user's System Haptics setting automatically. Core Haptics is your responsibility: offer an in-app toggle if you use it heavily.
- **Reduce Motion does not turn haptics off.** With motion reduced, the haptic often becomes the main confirmation, so keep it.
- Haptics never carry information alone. Pair them with a visual change, and with an announcement for VoiceOver when the change isn't otherwise spoken.

## Testing

The Simulator has no haptics. Test on a device, with sound off, and ask whether each haptic answers "what just happened?". If you can't say, remove it.
