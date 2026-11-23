import Foundation
import Observation

/// The root of the app's object tree: tabs, one flow per tab, and deep-link handling.
///
/// The iOS app and the CLI are both hosts: each builds `Dependencies` (live services or
/// fixtures) and constructs `AppRoot`. Nothing here knows which host it runs in.
@MainActor
@Observable
public final class AppRoot {
    public enum Tab: String, CaseIterable, Codable, Sendable {
        case items
        case settings
    }

    /// Exactly what the app needs from the outside world. Platform capabilities
    /// (Keychain, push, camera) are protocols here, implemented in the app target.
    public struct Dependencies: Sendable {
        public let itemRepository: any ItemRepository

        public init(itemRepository: any ItemRepository) {
            self.itemRepository = itemRepository
        }
    }

    public var selectedTab: Tab = .items
    public let items: ItemsFlow
    public let settings: SettingsViewModel

    public init(dependencies: Dependencies) {
        items = ItemsFlow(repository: dependencies.itemRepository)
        settings = SettingsViewModel()
    }

    public func select(_ tab: Tab) {
        selectedTab = tab
    }

    /// Handles `app://items/<id>`. Returns false for links the app doesn't know.
    @discardableResult
    public func open(_ url: URL) -> Bool {
        let parts = [url.host()].compactMap { $0 } + url.pathComponents.filter { $0 != "/" }
        guard parts.count == 2, parts[0] == "items" else { return false }
        selectedTab = .items
        items.showItem(id: parts[1])
        return true
    }
}
