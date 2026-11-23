import CoreGraphics

/// Spacing tokens on a 4-pt grid. Feature views use these instead of raw numbers, so a
/// spacing change is one edit. Add colors, typography and shared components next to it.
nonisolated enum Spacing {
    static let xxs: CGFloat = 4
    static let xs: CGFloat = 8
    static let s: CGFloat = 12
    static let m: CGFloat = 16
    static let l: CGFloat = 24
    static let xl: CGFloat = 32
}
