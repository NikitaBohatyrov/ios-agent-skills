import SwiftUI

// Layout transitions: reorder, expand, connect.
// Requires MotionTokens.swift.

// MARK: - Connect two views on one screen: matchedGeometryEffect

/// A tab bar whose underline slides between tabs, with a selection haptic.
struct TabIndicatorBar: View {
    let tabs: [String]
    @Binding var selection: String

    @Namespace private var indicator
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        HStack(spacing: 24) {
            ForEach(tabs, id: \.self) { tab in
                Button {
                    withMotion(Motion.toggle, reduceMotion: reduceMotion) { selection = tab }
                } label: {
                    Text(tab)
                        .fontWeight(selection == tab ? .semibold : .regular)
                        .foregroundStyle(selection == tab ? Color.primary : Color.secondary)
                        .padding(.vertical, 8)
                        .overlay(alignment: .bottom) {
                            if selection == tab {
                                Capsule()
                                    .frame(height: 3)
                                    .matchedGeometryEffect(id: "indicator", in: indicator)
                            }
                        }
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(selection == tab ? .isSelected : [])
            }
        }
        .sensoryFeedback(.selection, trigger: selection)
    }
}

// MARK: - Connect two screens: zoom navigation transition

struct HeroItem: Identifiable, Hashable {
    let id: Int
    let title: String
    let color: Color
}

/// A grid whose cells zoom into their detail screen (with interactive swipe-to-dismiss).
struct ZoomHeroGrid: View {
    let items: [HeroItem]
    @Namespace private var zoom

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 110), spacing: 12)], spacing: 12) {
                    ForEach(items) { item in
                        NavigationLink(value: item) {
                            RoundedRectangle(cornerRadius: 20, style: .continuous)
                                .fill(item.color.gradient)
                                .aspectRatio(1, contentMode: .fit)
                                .overlay(alignment: .bottomLeading) {
                                    Text(item.title).font(.headline).foregroundStyle(.white).padding(10)
                                }
                                .matchedTransitionSource(id: item.id, in: zoom)
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding()
            }
            .navigationTitle("Gallery")
            .navigationDestination(for: HeroItem.self) { item in
                HeroDetail(item: item)
                    .navigationTransition(.zoom(sourceID: item.id, in: zoom))
            }
        }
    }
}

private struct HeroDetail: View {
    let item: HeroItem

    var body: some View {
        ScrollView {
            RoundedRectangle(cornerRadius: 32, style: .continuous)
                .fill(item.color.gradient)
                .frame(height: 360)
                .padding()
            Text(item.title).font(.largeTitle.bold())
        }
        .navigationTitle(item.title)
        .navigationBarTitleDisplayMode(.inline)
    }
}

// MARK: - Liquid Glass morph (iOS 26)

struct GlassAction: Identifiable {
    let id: String
    let title: String
    let symbol: String
}

/// A glass "+" that splits into action buttons and merges back.
/// Requirements: one GlassEffectContainer, a glassEffectID per element, the change inside an animation.
struct GlassActionMenu: View {
    var actions: [GlassAction] = [
        GlassAction(id: "photo", title: "Photo", symbol: "camera"),
        GlassAction(id: "note", title: "Note", symbol: "note.text"),
        GlassAction(id: "voice", title: "Voice memo", symbol: "waveform"),
    ]
    var onSelect: (GlassAction) -> Void = { _ in }

    @State private var isOpen = false
    @Namespace private var glass
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        GlassEffectContainer(spacing: 16) {
            HStack(spacing: 12) {
                if isOpen {
                    ForEach(actions) { action in
                        Button {
                            onSelect(action)
                            withMotion(Motion.emphasize, reduceMotion: reduceMotion) { isOpen = false }
                        } label: {
                            Label(action.title, systemImage: action.symbol)
                                .labelStyle(.iconOnly)
                                .frame(width: 48, height: 48)
                        }
                        .glassEffect(.regular.interactive(), in: .circle)
                        .glassEffectID(action.id, in: glass)
                    }
                }

                Button {
                    withMotion(Motion.emphasize, reduceMotion: reduceMotion) { isOpen.toggle() }
                } label: {
                    Label(isOpen ? "Close" : "Create", systemImage: isOpen ? "xmark" : "plus")
                        .labelStyle(.iconOnly)
                        .font(.title3.weight(.semibold))
                        .contentTransition(.symbolEffect(.replace))
                        .frame(width: 56, height: 56)
                }
                .glassEffect(.regular.interactive(), in: .circle)
                .glassEffectID("toggle", in: glass)
            }
        }
        .sensoryFeedback(.impact(weight: .light), trigger: isOpen)
    }
}

// MARK: - Insert / remove: a custom Transition

/// Rises in from below with a blur, leaves upward. Use `.pop(reduceMotion:)` style fallbacks
/// (plain opacity) under Reduce Motion.
struct RiseAndBlur: Transition {
    func body(content: Content, phase: TransitionPhase) -> some View {
        content
            .opacity(phase.isIdentity ? 1 : 0)
            .blur(radius: phase.isIdentity ? 0 : 6)
            .offset(y: -12 * phase.value)   // willAppear (-1): +12, didDisappear (1): -12
    }
}

/// Rows insert with a capped stagger (via the transition's own animation) and the custom transition.
struct StaggeredList: View {
    @State private var rows: [Int] = []
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Array(rows.enumerated()), id: \.element) { index, row in
                Text("Row \(row + 1)")
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding()
                    .background(.quaternary, in: .rect(cornerRadius: 14))
                    .transition(
                        // The animation attached to the transition carries the per-row delay.
                        (reduceMotion ? AnyTransition.opacity : AnyTransition(RiseAndBlur()))
                            .animation(Motion.layout.reduced(reduceMotion).delay(Motion.Stagger.delay(for: index)))
                    )
            }
            Button(rows.isEmpty ? "Load rows" : "Clear") {
                withMotion(Motion.layout, reduceMotion: reduceMotion) {
                    rows = rows.isEmpty ? Array(0..<6) : []
                }
            }
            .buttonStyle(.glass)
        }
    }
}

// MARK: - Change the layout, keep identity: AnyLayout

struct LayoutSwitcher: View {
    @State private var isVertical = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        let layout = isVertical
            ? AnyLayout(VStackLayout(spacing: 12))
            : AnyLayout(HStackLayout(spacing: 12))

        VStack(spacing: 20) {
            layout {
                ForEach([Color.pink, .orange, .teal], id: \.self) { color in
                    RoundedRectangle(cornerRadius: 14).fill(color.gradient).frame(width: 64, height: 64)
                }
            }
            Button("Switch layout") {
                withMotion(Motion.layout, reduceMotion: reduceMotion) { isVertical.toggle() }
            }
        }
    }
}

// MARK: - Preview

#Preview("Layout transitions") {
    @Previewable @State var tab = "Today"

    ScrollView {
        VStack(spacing: 40) {
            TabIndicatorBar(tabs: ["Today", "Week", "Month"], selection: $tab)
            LayoutSwitcher()
            StaggeredList()
            GlassActionMenu()
        }
        .padding()
    }
}

#Preview("Zoom hero") {
    ZoomHeroGrid(items: (0..<12).map { index in
        HeroItem(id: index, title: "Item \(index + 1)", color: [Color.indigo, .pink, .orange, .teal][index % 4])
    })
}
