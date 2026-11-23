#if DEBUG
import SwiftUI

// MARK: - Stress variants for #Preview
//
// Dynamic Type and right-to-left can be checked right in the canvas. Pseudo-languages
// (doubled, bounded, accented strings) need a running app: scripts/l10n_matrix.sh.
// The canvas also has a built-in "Dynamic Type Variants" mode in its variants menu.
//
//   #Preview("AX5") { HomeView(model: .mock).l10nStress(.ax5) }
//   #Preview("RTL") { HomeView(model: .mock).l10nStress(.rightToLeft) }
//   #Preview("Small + AX3", traits: .fixedLayout(width: 375, height: 667)) {
//       HomeView(model: .mock).l10nStress(.ax3)
//   }

enum L10nStress: String, CaseIterable, Identifiable {
    case standard, extraSmall, xxxLarge, ax3, ax5, rightToLeft, rightToLeftAX3

    var id: Self { self }
}

extension View {
    @ViewBuilder
    func l10nStress(_ variant: L10nStress) -> some View {
        switch variant {
        case .standard:
            self
        case .extraSmall:
            environment(\.dynamicTypeSize, .xSmall)
        case .xxxLarge:
            environment(\.dynamicTypeSize, .xxxLarge)
        case .ax3:
            environment(\.dynamicTypeSize, .accessibility3)
        case .ax5:
            environment(\.dynamicTypeSize, .accessibility5)
        case .rightToLeft:
            environment(\.layoutDirection, .rightToLeft)
        case .rightToLeftAX3:
            environment(\.layoutDirection, .rightToLeft)
                .environment(\.dynamicTypeSize, .accessibility3)
        }
    }
}
#endif
