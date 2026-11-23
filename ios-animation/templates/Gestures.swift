import SwiftUI

// Gestures: follow a finger or scroll.
// Requires MotionTokens.swift.

// MARK: - Rubber band

/// iOS-style resistance: the further you pull, the less the content moves.
func rubberBand(_ offset: CGFloat, limit: CGFloat, coefficient: CGFloat = 0.55) -> CGFloat {
    let magnitude = abs(offset)
    let banded = (1 - 1 / (magnitude * coefficient / limit + 1)) * limit
    return offset < 0 ? -banded : banded
}

// MARK: - Swipe card

enum SwipeDirection {
    case left, right
}

/// Direct manipulation done right:
/// - while dragging, the finger owns the offset (no animation; SwiftUI tracks velocity),
/// - commit is decided by the projected end (a fast flick counts),
/// - release hands the tracked velocity to a spring,
/// - vertical travel rubber-bands, crossing the threshold ticks a haptic,
/// - VoiceOver and Switch Control get named actions instead of the gesture.
/// The parent removes the card in `onSwipe`.
struct SwipeCard<Content: View>: View {
    var commitDistance: CGFloat = 120
    var onSwipe: (SwipeDirection) -> Void
    @ViewBuilder var content: Content

    @State private var offset: CGSize = .zero
    @State private var isPastThreshold = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var flyOutDistance: CGFloat { 700 }

    var body: some View {
        content
            .offset(offset)
            .rotationEffect(.degrees(reduceMotion ? 0 : Double(offset.width) / 18), anchor: .bottom)
            .gesture(drag)
            .sensoryFeedback(.impact(weight: .light), trigger: isPastThreshold) { wasPast, isPast in
                !wasPast && isPast
            }
            .accessibilityElement(children: .combine)
            .accessibilityActions {
                Button("Swipe left") { commit(.left) }
                Button("Swipe right") { commit(.right) }
            }
    }

    private var drag: some Gesture {
        DragGesture(minimumDistance: 8)
            .onChanged { value in
                // No withAnimation here: the finger owns the value, and SwiftUI
                // tracks its velocity for the release animation.
                offset = CGSize(
                    width: value.translation.width,
                    height: rubberBand(value.translation.height, limit: 60)
                )
                isPastThreshold = abs(value.translation.width) > commitDistance
            }
            .onEnded { value in
                let projected = value.predictedEndTranslation.width
                if abs(projected) > commitDistance {
                    commit(projected > 0 ? .right : .left)
                } else {
                    isPastThreshold = false
                    withAnimation(Motion.release.reduced(reduceMotion)) {
                        offset = .zero   // starts at the finger's velocity
                    }
                }
            }
    }

    private func commit(_ direction: SwipeDirection) {
        let x = direction == .right ? flyOutDistance : -flyOutDistance
        withAnimation(Motion.release.reduced(reduceMotion)) {
            offset = CGSize(width: x, height: offset.height)
        } completion: {
            onSwipe(direction)
            isPastThreshold = false
        }
    }
}

// MARK: - Carousel: scrollTransition + view-aligned paging

/// Items shrink and fade as they leave the centre. Render-only effects: no state writes per frame.
struct CardCarousel<Item: Identifiable, Card: View>: View {
    let items: [Item]
    @ViewBuilder var card: (Item) -> Card

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        ScrollView(.horizontal) {
            LazyHStack(spacing: 16) {
                ForEach(items) { item in
                    card(item)
                        .containerRelativeFrame(.horizontal)
                        .scrollTransition { [reduceMotion] content, phase in
                            content
                                .scaleEffect(phase.isIdentity || reduceMotion ? 1 : 0.9)
                                .opacity(phase.isIdentity ? 1 : 0.6)
                        }
                }
            }
            .scrollTargetLayout()
        }
        .contentMargins(.horizontal, 32, for: .scrollContent)
        .scrollTargetBehavior(.viewAligned)
        .scrollIndicators(.hidden)
    }
}

// MARK: - Stretchy header: visualEffect, no state

/// Stretches when pulled down past the top and parallaxes when scrolled up.
/// Use it as the first child of a vertical ScrollView.
struct StretchyHeader<Content: View>: View {
    var height: CGFloat = 280
    @ViewBuilder var content: Content

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        content
            .frame(height: height)
            .frame(maxWidth: .infinity)
            .clipped()
            .visualEffect { [reduceMotion] effect, proxy in
                let minY = proxy.frame(in: .scrollView).minY
                let stretch = max(0, minY)                     // pulled down past the top
                let parallax = reduceMotion ? 0 : min(0, minY) * -0.5
                return effect
                    .scaleEffect(1 + stretch / proxy.size.height, anchor: .bottom)
                    .offset(y: parallax)
            }
    }
}

// MARK: - Preview

private struct DemoCard: Identifiable {
    let id: Int
    let color: Color
}

#Preview("Gestures") {
    @Previewable @State var cards = [Color.orange, .pink, .indigo, .teal, .mint]
        .enumerated()
        .map { DemoCard(id: $0.offset, color: $0.element) }

    ScrollView {
        VStack(spacing: 32) {
            StretchyHeader {
                LinearGradient(colors: [.indigo, .pink], startPoint: .top, endPoint: .bottom)
            }

            ZStack {
                ForEach(cards) { card in
                    SwipeCard(onSwipe: { _ in cards.removeAll { $0.id == card.id } }) {
                        RoundedRectangle(cornerRadius: 24, style: .continuous)
                            .fill(card.color.gradient)
                            .frame(width: 260, height: 340)
                            .overlay { Text("Card \(card.id + 1)").font(.title.bold()).foregroundStyle(.white) }
                    }
                }
            }
            .frame(height: 380)

            CardCarousel(items: (0..<5).map { DemoCard(id: $0, color: .blue) }) { item in
                RoundedRectangle(cornerRadius: 20, style: .continuous)
                    .fill(item.color.gradient)
                    .frame(height: 180)
                    .overlay { Text("\(item.id + 1)").font(.largeTitle.bold()).foregroundStyle(.white) }
            }
        }
    }
    .ignoresSafeArea(edges: .top)
}
