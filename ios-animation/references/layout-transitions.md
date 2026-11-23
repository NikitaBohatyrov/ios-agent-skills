# Layout transitions: reorder, expand, connect

When something changes **where it is** (moves in a list, grows into a detail view, goes from one screen to another), the motion should show that it is the same thing. That continuity is the job. The tools differ by distance:

| Distance | Tool |
|---|---|
| Same view, new size or position | `withAnimation` around the state change. SwiftUI animates the frames. |
| Appearing or disappearing | `.transition(...)`, a custom `Transition`, or `contentTransition` for in-place content |
| Between two views on one screen | `matchedGeometryEffect` |
| Between a layout and another layout | `AnyLayout` switch (identity is preserved) |
| Between screens (push, sheet, cover) | `matchedTransitionSource` + `.navigationTransition(.zoom(sourceID:in:))` |
| Between Liquid Glass shapes | `GlassEffectContainer` + `glassEffectID` |

## Implicit layout animation

```swift
withAnimation(Motion.layout) {
    items.move(fromOffsets: source, toOffset: destination)   // rows slide to new places
    isExpanded.toggle()                                      // frames grow and shrink
}
```

Requirements: stable identity (`Identifiable` with real IDs, never `id: \.self` on mutable values, never `UUID()` created in `body`), and the change made inside the animation transaction.

## Insert and remove: transitions

```swift
if showBanner {
    Banner()
        .transition(.move(edge: .top).combined(with: .opacity))
}
```

Built-ins: `.opacity`, `.scale`, `.move(edge:)`, `.push(from:)`, `.slide`, `.blurReplace`, `.asymmetric(insertion:removal:)`, `.symbolEffect`.

A custom transition (iOS 17+) describes the view at each phase:

```swift
struct RiseAndBlur: Transition {
    func body(content: Content, phase: TransitionPhase) -> some View {
        content
            .opacity(phase.isIdentity ? 1 : 0)
            .blur(radius: phase.isIdentity ? 0 : 6)
            .offset(y: -12 * phase.value)     // willAppear: -1 → +12 (rises in); didDisappear: 1 → -12
    }
}
```

Gotchas:
- A transition runs only when the view is **inserted or removed** inside an animated transaction. Toggling `opacity` is not a transition.
- Removed views can render behind siblings mid-transition. Give them `.zIndex(1)` in a `ZStack`.
- To stagger a list's insertions, attach a delayed animation to each row's transition and cap the total: `.transition(.opacity.animation(Motion.layout.delay(Motion.Stagger.delay(for: index))))`.

## In-place content: contentTransition

Use this when the view stays but its content changes:
- `.contentTransition(.numericText(value:))` for counters, prices and timers.
- `.contentTransition(.symbolEffect(.replace))` for symbol swaps.
- `.contentTransition(.interpolate)` for text style changes such as weight or color.

## matchedGeometryEffect: connect two views on one screen

```swift
@Namespace private var ns

if selected == tab {
    Capsule().matchedGeometryEffect(id: "indicator", in: ns)   // the tab underline slides
}
```

- Exactly one view per `id` should be the source at any time. If both exist simultaneously, mark one `isSource: false`.
- Use `.geometryGroup()` (iOS 17) on the moving container when children animate oddly. It makes them resolve geometry from the parent's animated frame.
- For a card that expands into a detail overlay, match the **background shape** and let content cross-fade. Matching text views directly distorts glyphs.

## AnyLayout: change the layout, keep identity

```swift
let layout = isVertical ? AnyLayout(VStackLayout(spacing: 12)) : AnyLayout(HStackLayout(spacing: 12))
layout { ForEach(items) { ItemView(item: $0) } }
    .animation(Motion.layout, value: isVertical)
```

The same views move to new positions instead of being destroyed and recreated, as they would be with `if isVertical { VStack } else { HStack }`.

## Between screens: the zoom transition

```swift
@Namespace private var zoom

NavigationLink(value: item) {
    Thumbnail(item).matchedTransitionSource(id: item.id, in: zoom)
}
.navigationDestination(for: Item.self) { item in
    DetailView(item: item)
        .navigationTransition(.zoom(sourceID: item.id, in: zoom))
}
```

- It works for `navigationDestination`, `.sheet` and `.fullScreenCover`, and includes interactive swipe-to-dismiss.
- **iOS 26: morph a sheet out of a toolbar button.** Put `.matchedTransitionSource(id:in:)` on the `ToolbarItem` and `.navigationTransition(.zoom(sourceID:in:))` on the sheet content. Give the sheet a partial detent (`.presentationDetents([.medium, .large])`) so it keeps the floating glass look, and don't override `presentationBackground`.
- Style the source during the transition with `matchedTransitionSource(id:in:configuration:)` (corner radius, background).
- **iOS 27 (Xcode 27 SDK):** `.navigationTransition(.crossFade)` fades a sheet or cover in over the content. Wrap transitions in `AnyNavigationTransition` to choose at runtime, for example cross-fade when `accessibilityPrefersCrossFadeTransitions` is on. Custom `NavigationTransition` conformances are still not supported.

## Liquid Glass morphing (iOS 26)

```swift
@Namespace private var glass

GlassEffectContainer(spacing: 16) {          // spacing = how close shapes must be to merge
    HStack(spacing: 12) {
        if isOpen {
            ForEach(actions) { action in
                ActionButton(action)
                    .glassEffect(.regular.interactive(), in: .circle)
                    .glassEffectID(action.id, in: glass)
            }
        }
        ToggleButton()
            .glassEffect(.regular.interactive(), in: .circle)
            .glassEffectID("toggle", in: glass)
    }
}
// Change `isOpen` inside withAnimation(Motion.emphasize): the glass blobs split and merge.
```

- Morphing needs: one shared container, a `glassEffectID` per element in one namespace, and the state change inside `withAnimation`.
- `.glassEffectTransition(.materialize)` fades glass in place instead of morphing. `.matchedGeometry` is the default.
- `.glassEffectUnion(id:namespace:)` joins distant elements into one glass shape.
- Don't run continuous animations on glass. It is meant to rest, and Reduce Motion and Reduce Transparency already change how it renders.

## Lists and reordering

- `List` animates row moves between sections when the change happens inside `withAnimation`.
- **iOS 27 (Xcode 27 SDK):** `.reorderable()` on `ForEach` plus `.reorderContainer(for:)` on any container (stack, grid, custom layout) gives system drag-to-reorder with a lift and a drop placeholder. Prefer it to custom drag code.

## Reduce Motion

- Moves and expansions: keep them but use `Motion.reduced` (short, no overshoot). For big jumps, cross-fade instead.
- Transitions: swap to `.opacity` (`AnyTransition.pop(reduceMotion:)` in `MotionTokens.swift`).
- Zoom between screens: test with Reduce Motion on. On iOS 27 you can explicitly choose `.crossFade`.

## Template

`templates/LayoutTransitions.swift`: `TabIndicatorBar` (`matchedGeometryEffect` with a selection haptic), `ZoomHeroGrid` (zoom navigation transition), `GlassActionMenu` (glass morph), `RiseAndBlur` (custom transition) with a staggered list demo, and `LayoutSwitcher` (`AnyLayout`).
