import SwiftUI

// MARK: - Type scale that follows Dynamic Type
//
// Every font in the app comes from here. Each role names the system text style it scales with,
// so a custom brand font grows and shrinks exactly like the system font would.
// Replace `family` with the design's font (bundle the .otf/.ttf files and list them under
// "Fonts provided by application" in the target's Info). If the font isn't bundled, iOS
// falls back to the system font silently - check the matrix screenshots.

enum Typography {
    /// PostScript family prefix, e.g. "Inter" for Inter-Regular / Inter-SemiBold. nil = SF Pro.
    static let family: String? = nil

    enum Role {
        case largeTitle, title, title2, headline, body, callout, subheadline, footnote, caption

        /// Design size at the default text size (Large), in points.
        var size: CGFloat {
            switch self {
            case .largeTitle: 34
            case .title: 28
            case .title2: 22
            case .headline: 17
            case .body: 17
            case .callout: 16
            case .subheadline: 15
            case .footnote: 13
            case .caption: 12
            }
        }

        var weight: Font.Weight {
            switch self {
            case .largeTitle, .title, .title2: .bold
            case .headline: .semibold
            default: .regular
            }
        }

        var textStyle: Font.TextStyle {
            switch self {
            case .largeTitle: .largeTitle
            case .title: .title
            case .title2: .title2
            case .headline: .headline
            case .body: .body
            case .callout: .callout
            case .subheadline: .subheadline
            case .footnote: .footnote
            case .caption: .caption
            }
        }
    }

    static func font(_ role: Role) -> Font {
        guard let family else {
            return .system(role.textStyle, weight: role.weight)
        }
        return .custom("\(family)-\(postScriptSuffix(role.weight))", size: role.size, relativeTo: role.textStyle)
    }

    private static func postScriptSuffix(_ weight: Font.Weight) -> String {
        switch weight {
        case .bold: "Bold"
        case .semibold: "SemiBold"
        case .medium: "Medium"
        case .light: "Light"
        default: "Regular"
        }
    }
}

extension View {
    /// `.textRole(.headline)` instead of `.font(.system(size: 17, weight: .semibold))`.
    func textRole(_ role: Typography.Role) -> some View {
        font(Typography.font(role))
    }
}
