import Foundation

/// A domain entity: a plain value the app reasons about.
///
/// Domain types never import SwiftUI, UIKit, networking or persistence frameworks.
/// `nonisolated` keeps them usable from any actor even when the target's default
/// actor isolation is `MainActor` (Xcode 26 app targets).
nonisolated struct Item: Identifiable, Hashable, Sendable {
    let id: UUID
    var title: String
    var detail: String
    var updatedAt: Date
}
