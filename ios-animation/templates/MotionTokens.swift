import SwiftUI

// MARK: - Motion tokens
//
// One source of truth for timing. Every other template in this skill uses these names.
// Replace the values with your design system's, but keep the names semantic:
// they describe what the motion is FOR, not how it looks.

enum Motion {
    /// Touch-down / touch-up feedback on custom controls.
    static let press: Animation = .snappy(duration: 0.22)
    /// Toggles, selection changes, small state flips.
    static let toggle: Animation = .snappy(duration: 0.3)
    /// Layout changes: expand/collapse, insert/remove, reorder.
    static let layout: Animation = .smooth(duration: 0.38)
    /// Playful emphasis on small elements (badges, icons, likes). Never on large surfaces.
    static let emphasize: Animation = .bouncy(duration: 0.45, extraBounce: 0.05)
    /// Hand-off after a gesture. Springs keep the velocity SwiftUI tracked during the drag.
    static let release: Animation = .spring(duration: 0.45, bounce: 0.18)
    /// Large surfaces such as panels and full-width cards. No bounce on big things.
    static let surface: Animation = .smooth(duration: 0.5)
    /// Pen-like stroke drawing (trim). Eased on purpose: a pen doesn't overshoot.
    static let draw: Animation = .easeOut(duration: 0.35)

    /// Replaces any of the above when Reduce Motion is on: short, no overshoot.
    static let reduced: Animation = .easeInOut(duration: 0.2)

    /// List and group staggering. Keep the total short so the last item isn't late.
    enum Stagger {
        static let step: Double = 0.03
        static let maxTotal: Double = 0.25
        static func delay(for index: Int) -> Double { min(Double(index) * step, maxTotal) }
    }
}

// MARK: - Reduce Motion helpers

extension Animation {
    /// Returns `Motion.reduced` when Reduce Motion is on, otherwise `self`.
    func reduced(_ reduceMotion: Bool) -> Animation {
        reduceMotion ? Motion.reduced : self
    }
}

/// `withAnimation` that honours Reduce Motion.
/// Read the flag in the calling view with `@Environment(\.accessibilityReduceMotion)`.
@discardableResult
func withMotion<Result>(
    _ animation: Animation,
    reduceMotion: Bool,
    _ body: () throws -> Result
) rethrows -> Result {
    try withAnimation(animation.reduced(reduceMotion), body)
}

extension View {
    /// `.animation(_:value:)` that swaps to `Motion.reduced` when Reduce Motion is on.
    func motion<V: Equatable>(_ animation: Animation, value: V) -> some View {
        modifier(MotionAnimationModifier(animation: animation, value: value))
    }
}

private struct MotionAnimationModifier<V: Equatable>: ViewModifier {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    let animation: Animation
    let value: V

    func body(content: Content) -> some View {
        content.animation(animation.reduced(reduceMotion), value: value)
    }
}

extension AnyTransition {
    /// Scale-and-fade that degrades to a plain fade under Reduce Motion.
    static func pop(reduceMotion: Bool) -> AnyTransition {
        reduceMotion ? .opacity : .scale(scale: 0.92).combined(with: .opacity)
    }
}
