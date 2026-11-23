import AppCore
import Foundation

/// Containers: they show nothing of their own, lend a few actions to whatever is focused
/// below them, and point at their child. A stack lends "back"; tabs lend "selectTab".

/// Payload for `do selectTab {"tab": "settings"}`.
public struct SelectTabInput: IntrospectionInput {
    public let tab: AppRoot.Tab
    public init(tab: AppRoot.Tab) { self.tab = tab }
    public static let example = SelectTabInput(tab: .settings)
}

/// Payload for `do openURL {"url": "app://items/item-2"}` (deep links run in Core too).
public struct OpenURLInput: IntrospectionInput {
    public let url: URL
    public init(url: URL) { self.url = url }
    public static let example = OpenURLInput(url: URL(string: "app://items/item-2")!)
}

/// What the app root exposes: which tab is selected.
public struct AppRootState: Encodable, Sendable {
    public let selectedTab: AppRoot.Tab
}

/// What a navigation stack exposes: the routes on screen, as plain strings.
public struct StackState: Encodable, Sendable {
    public let routes: [String]
}

extension AppRoot: Introspectable {
    public var introspection: IntrospectionNode {
        IntrospectionNode(
            name: "App",
            subject: self,
            state: { AppRootState(selectedTab: self.selectedTab) },
            lends: [
                .action("selectTab", "Switch tab", input: SelectTabInput.self) { input in
                    self.select(input.tab)
                    return Task {}
                },
                .action("openURL", "Open a deep link", input: OpenURLInput.self) { input in
                    self.open(input.url)
                    return Task {}
                },
            ],
            child: {
                switch self.selectedTab {
                case .items: self.items.introspection
                case .settings: self.settings.introspection
                }
            }
        )
    }
}

extension ItemsFlow: Introspectable {
    public var introspection: IntrospectionNode {
        IntrospectionNode(
            name: "ItemsFlow",
            subject: self,
            state: { StackState(routes: self.router.visible.map { "\($0)" }) },
            lends: [
                .action("back", "Go back or close the top sheet") {
                    self.router.back()
                    return Task {}
                },
            ],
            child: {
                guard let top = self.router.top else { return self.list.introspection }
                switch self.screen(for: top) {
                case .detail(let viewModel): return viewModel.introspection
                }
            }
        )
    }
}
