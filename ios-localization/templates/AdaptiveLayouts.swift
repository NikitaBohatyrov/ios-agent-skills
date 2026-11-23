import SwiftUI

// MARK: - Layouts that survive long translations and large text
//
// Every component here keeps working from the smallest text size to AX5, with text twice as long
// as English, and in right-to-left languages. Reach for them whenever text sits next to other
// content horizontally.

/// HStack that becomes a VStack at accessibility text sizes (AX1-AX5).
/// Use for icon + text rows, button pairs, and stat tiles side by side.
struct AdaptiveStack<Content: View>: View {
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    private let horizontalAlignment: HorizontalAlignment
    private let verticalAlignment: VerticalAlignment
    private let spacing: CGFloat?
    private let content: Content

    init(
        horizontalAlignment: HorizontalAlignment = .leading,
        verticalAlignment: VerticalAlignment = .center,
        spacing: CGFloat? = nil,
        @ViewBuilder content: () -> Content
    ) {
        self.horizontalAlignment = horizontalAlignment
        self.verticalAlignment = verticalAlignment
        self.spacing = spacing
        self.content = content()
    }

    var body: some View {
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: horizontalAlignment, spacing: spacing))
            : AnyLayout(HStackLayout(alignment: verticalAlignment, spacing: spacing))
        layout { content }
    }
}

/// Label and value side by side when they fit, stacked when they don't
/// (long translation, large text, small iPhone). Decided by the real text, not the text size.
struct LabeledValueRow<Title: View, Value: View>: View {
    private let title: Title
    private let value: Value

    init(@ViewBuilder title: () -> Title, @ViewBuilder value: () -> Value) {
        self.title = title()
        self.value = value()
    }

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(alignment: .firstTextBaseline, spacing: 12) {
                title
                Spacer(minLength: 8)
                value.multilineTextAlignment(.trailing)
            }
            VStack(alignment: .leading, spacing: 4) {
                title
                value
            }
        }
    }
}

/// Content that only scrolls when it doesn't fit: cards, sheets and fixed areas that are
/// fine in English at the default size but overflow at AX sizes.
struct ScrollIfNeeded<Content: View>: View {
    private let axes: Axis.Set
    private let content: Content

    init(_ axes: Axis.Set = .vertical, @ViewBuilder content: () -> Content) {
        self.axes = axes
        self.content = content()
    }

    var body: some View {
        ViewThatFits(in: axes) {
            content
            ScrollView(axes) { content }
        }
    }
}

/// An SF Symbol or icon that grows with the text next to it.
struct ScaledIcon: View {
    private let systemName: String
    @ScaledMetric private var side: CGFloat

    init(systemName: String, size: CGFloat = 24, relativeTo textStyle: Font.TextStyle = .body) {
        self.systemName = systemName
        _side = ScaledMetric(wrappedValue: size, relativeTo: textStyle)
    }

    var body: some View {
        Image(systemName: systemName)
            .resizable()
            .scaledToFit()
            .frame(width: side, height: side)
            .accessibilityHidden(true)
    }
}

extension View {
    /// At least 44x44 pt to tap, growing with content instead of clipping it.
    func minimumTapTarget() -> some View {
        frame(minWidth: 44, minHeight: 44).contentShape(.rect)
    }

    /// Multi-line text that wraps instead of truncating inside stacks that propose a fixed width.
    func wrapsVertically() -> some View {
        fixedSize(horizontal: false, vertical: true)
    }
}

// Spacing that grows with text (put next to the view that uses it):
//   @ScaledMetric(relativeTo: .body) private var rowSpacing: CGFloat = 12
//
// Bars that can't grow (custom tab bar, compact toolbars): cap the size and keep the
// Large Content Viewer so people with large text can still read the items:
//   .dynamicTypeSize(...DynamicTypeSize.accessibility1)
//   .accessibilityShowsLargeContentViewer()
