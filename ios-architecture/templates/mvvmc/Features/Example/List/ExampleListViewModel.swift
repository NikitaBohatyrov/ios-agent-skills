import Foundation
import Observation

/// State and intents of the Example list screen.
///
/// The view model turns domain data into display-ready values (strings, rows, messages),
/// so the view only lays them out. It reports navigation as outputs and never imports SwiftUI.
@MainActor
@Observable
final class ExampleListViewModel {
    enum State: Equatable {
        case idle
        case loading
        case loaded([Row])
        case empty
        case failed(message: String)
    }

    struct Row: Identifiable, Equatable {
        let id: Item.ID
        let title: String
        let subtitle: String
    }

    private(set) var state: State = .idle

    private let fetchItems: FetchItemsUseCase
    private let onSelect: (Item.ID) -> Void
    private let onShowAbout: () -> Void

    init(
        fetchItems: FetchItemsUseCase,
        onSelect: @escaping (Item.ID) -> Void,
        onShowAbout: @escaping () -> Void
    ) {
        self.fetchItems = fetchItems
        self.onSelect = onSelect
        self.onShowAbout = onShowAbout
    }

    // MARK: Intents

    /// Loads once. Coming back to the screen doesn't reload; pull to refresh does.
    func load() async {
        guard state == .idle else { return }
        await reload()
    }

    func refresh() async {
        await reload()
    }

    func select(_ id: Item.ID) {
        onSelect(id)
    }

    func showAbout() {
        onShowAbout()
    }

    // MARK: Private

    private func reload() async {
        // Keep showing current rows while a refresh runs; show a spinner otherwise.
        let isShowingRows = if case .loaded = state { true } else { false }
        if !isShowingRows {
            state = .loading
        }
        do {
            let items = try await fetchItems()
            state = items.isEmpty ? .empty : .loaded(items.map { Self.row(for: $0) })
        } catch is CancellationError {
            // The screen went away mid-load; the next appearance starts again.
            if state == .loading { state = .idle }
        } catch {
            state = .failed(message: Self.message(for: error))
        }
    }

    private static func row(for item: Item) -> Row {
        Row(
            id: item.id,
            title: item.title,
            subtitle: item.updatedAt.formatted(.relative(presentation: .named))
        )
    }

    private static func message(for error: any Error) -> String {
        switch error as? DomainError {
        case .offline?:
            String(localized: "You're offline. Check your connection and try again.")
        case .unauthorized?:
            String(localized: "Your session has expired. Sign in again.")
        default:
            String(localized: "Something went wrong. Try again.")
        }
    }
}
