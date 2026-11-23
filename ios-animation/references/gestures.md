# Gestures: follow a finger or scroll

Direct manipulation is the most "iOS" motion there is. The content stays glued to the finger, then carries the finger's momentum when released. Get these four things right and everything else is polish:

1. **During the drag, the finger owns the value.** Set state directly, with no animation. Any lag reads as sluggish.
2. **On release, hand off to a spring that keeps the finger's velocity.**
3. **Decide by projection, not position.** A short, fast flick should commit.
4. **Resist at the edges** (rubber-band) instead of stopping dead.

## Velocity hand-off, the iOS 17+ way

SwiftUI tracks velocity for you. Gesture `onChanged` and `updating` callbacks automatically set `Transaction.tracksVelocity = true`. Any animated change you make in `onEnded` starts from the tracked velocity. So:

```swift
@State private var offset: CGSize = .zero

DragGesture()
    .onChanged { value in
        offset = value.translation              // no withAnimation here
    }
    .onEnded { value in
        withAnimation(Motion.release) {         // spring starts at the finger's speed
            offset = shouldDismiss(value) ? flyOut(value) : .zero
        }
    }
```

For changes that don't come from a gesture (a slider streaming values, server-driven scrubbing), set it yourself:

```swift
var transaction = Transaction()
if change.isFinal { transaction.animation = Motion.release } else { transaction.tracksVelocity = true }
withTransaction(transaction) { position = change.value }
```

When you need the velocity number itself (choosing a snap point, tuning a throw), use `value.velocity` (a `CGSize` in points per second) and `value.predictedEndTranslation`.

## Decide by projection

```swift
let projected = value.predictedEndTranslation.width
if abs(projected) > commitDistance { commit(projected > 0 ? .right : .left) }
```

`predictedEndTranslation` includes momentum. A flick that only travelled 40 pt but was moving fast projects past the threshold, and that matches what the user meant.

For snapping between detents, pick the detent nearest the **projected** end, not the current position.

## Rubber-banding

```swift
/// iOS-style resistance: the further you pull, the less it moves.
func rubberBand(_ offset: CGFloat, limit: CGFloat, coefficient: CGFloat = 0.55) -> CGFloat {
    let magnitude = abs(offset)
    let banded = (1 - 1 / (magnitude * coefficient / limit + 1)) * limit
    return offset < 0 ? -banded : banded
}
```

Apply it to the out-of-bounds part only (`bound + rubberBand(raw - bound, limit:)`). On release, spring back with `Motion.release`.

## @GestureState vs @State

- `@GestureState` resets automatically when the gesture ends or is cancelled (for example, when the system interrupts it). Use it for transient values such as press highlight or live pinch scale. To animate the reset: `@GestureState(resetTransaction: Transaction(animation: Motion.release)) var drag = CGSize.zero`.
- `@State` persists after release. Use it when the end position matters (dismissed, snapped to detent).

## Thresholds and haptics

Give feedback when the gesture **crosses** a meaningful line, not continuously:

```swift
.sensoryFeedback(.impact(weight: .light), trigger: isPastThreshold) { old, new in !old && new }
```

Let the visual change at the threshold too, by tinting, scaling an icon, or swapping a symbol, so sound-off users get the same signal.

## Scroll-driven motion

Prefer these over reading offsets into `@State`. They're render-only and don't re-run `body` per frame.

```swift
// Per-item effects as items enter and leave the visible region
card.scrollTransition { content, phase in
    content
        .scaleEffect(phase.isIdentity ? 1 : 0.9)
        .opacity(phase.isIdentity ? 1 : 0.6)
}

// Geometry-aware effects (parallax, stretch) without state
header.visualEffect { content, proxy in
    let minY = proxy.frame(in: .scrollView).minY
    return content
        .scaleEffect(1 + max(0, minY) / proxy.size.height, anchor: .bottom)   // stretch on pull
        .offset(y: min(0, minY) * -0.5)                                       // parallax on scroll
}
```

When you do need a value in state (collapsing a header into the nav bar, showing a "back to top" button), use `onScrollGeometryChange(for:of:action:)` and map to a **coarse** value such as a `Bool` or a clamped progress. That way state changes rarely, not every frame:

```swift
.onScrollGeometryChange(for: Bool.self) { geo in
    geo.contentOffset.y + geo.contentInsets.top > 120
} action: { _, isScrolled in
    withAnimation(Motion.layout) { showsCompactHeader = isScrolled }
}
```

Other scroll tools:
- Paging and snapping: `.scrollTargetBehavior(.paging)` or `.viewAligned` with `.scrollTargetLayout()`.
- `onScrollPhaseChange` to react when scrolling settles. `onScrollVisibilityChange` to start or pause media.
- System chrome: `.tabBarMinimizeBehavior(.onScrollDown)` (iOS 26). Let the system own bar motion.

## Pinch and rotate

`MagnifyGesture` and `RotateGesture` give `magnification` / `rotation` plus velocity. Combine them with `.simultaneously(with:)`. Anchor scale at `value.startAnchor` so the content zooms around the fingers.

## Gesture conflicts

- A `DragGesture` inside a `ScrollView` steals scrolling. Give it a `minimumDistance`, check the dominant axis in `onChanged`, or attach it with `.simultaneousGesture`.
- iOS 27 adds `GestureInputKinds` to restrict a gesture to touch, pencil or pointer, and system `reorderable()` / `swipeActions` on any container. Prefer those to custom drag code. They need the Xcode 27 SDK.
- If you need UIKit-level control (failure requirements, `UIPanGestureRecognizer` behaviour), use `UIGestureRecognizerRepresentable` (iOS 18).

## Accessibility

Every gesture needs a non-gesture path. VoiceOver, Switch Control and Voice Control users can't flick.

```swift
.accessibilityActions {
    Button("Archive") { commit(.left) }
    Button("Keep") { commit(.right) }
}
```

Under Reduce Motion, direct manipulation stays. Following the finger is motion the user asked for. Remove overshoot, rotation flourishes and parallax, and keep snaps short.

## Template

`templates/Gestures.swift`: `SwipeCard` (velocity hand-off, projection, rubber-band, threshold haptic, accessibility actions), `CardCarousel` (`scrollTransition` + view-aligned paging), and `StretchyHeader` (`visualEffect` stretch and parallax).
