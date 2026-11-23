import SwiftUI

/// Lays out the list screen's state and forwards user intents. No logic lives here.
struct ExampleListView: View {
    @State private var viewModel: ExampleListViewModel

    init(viewModel: ExampleListViewModel) {
        _viewModel = State(initialValue: viewModel)
    }

    var body: some View {
        content
            .navigationTitle("Items")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("About", systemImage: "info.circle") {
                        viewModel.showAbout()
                    }
                }
            }
            .task {
                await viewModel.load()
            }
    }

    @ViewBuilder
    private var content: some View {
        switch viewModel.state {
        case .idle, .loading:
            ProgressView()
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        case .loaded(let rows):
            List(rows) { row in
                Button {
                    viewModel.select(row.id)
                } label: {
                    ExampleRowView(title: row.title, subtitle: row.subtitle)
                }
                .accessibilityHint(Text("Shows details"))
            }
            .refreshable {
                await viewModel.refresh()
            }
        case .empty:
            ContentUnavailableView(
                "Nothing here yet",
                systemImage: "tray",
                description: Text("New items will appear here.")
            )
        case .failed(let message):
            ContentUnavailableView {
                Label("Couldn't load", systemImage: "exclamationmark.triangle")
            } description: {
                Text(message)
            } actions: {
                Button("Try again") {
                    Task { await viewModel.refresh() }
                }
            }
        }
    }
}

/// A row takes plain values, not the view model, so it previews and re-renders cheaply.
private struct ExampleRowView: View {
    let title: String
    let subtitle: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title)
                .font(.headline)
            Text(subtitle)
                .font(.subheadline)
                .foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .combine)
    }
}

#if DEBUG
#Preview("Loaded") {
    NavigationStack {
        ExampleListView(viewModel: ExampleListViewModel(
            fetchItems: FetchItemsUseCase(repository: MockItemRepository()),
            onSelect: { _ in },
            onShowAbout: {}
        ))
    }
}

#Preview("Empty") {
    NavigationStack {
        ExampleListView(viewModel: ExampleListViewModel(
            fetchItems: FetchItemsUseCase(repository: MockItemRepository(result: .success([]))),
            onSelect: { _ in },
            onShowAbout: {}
        ))
    }
}

#Preview("Failed") {
    NavigationStack {
        ExampleListView(viewModel: ExampleListViewModel(
            fetchItems: FetchItemsUseCase(repository: MockItemRepository(result: .failure(.offline))),
            onSelect: { _ in },
            onShowAbout: {}
        ))
    }
}
#endif
