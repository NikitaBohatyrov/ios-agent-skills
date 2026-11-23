import SwiftUI

/// Renders the store and sends requests to the interactor and the router. No logic lives here.
struct ExampleListView: View {
    @State private var scene: ExampleListScene

    init(scene: ExampleListScene) {
        _scene = State(initialValue: scene)
    }

    var body: some View {
        content
            .navigationTitle("Items")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("About", systemImage: "info.circle") {
                        scene.router.routeToAbout()
                    }
                }
            }
            .task {
                guard scene.store.content == nil else { return }
                await scene.interactor.load(request: .init())
            }
    }

    @ViewBuilder
    private var content: some View {
        switch scene.store.content {
        case nil:
            ProgressView()
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        case .rows(let rows)?:
            List(rows) { row in
                Button {
                    scene.router.routeToDetail(id: row.id)
                } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(row.title)
                            .font(.headline)
                        Text(row.subtitle)
                            .font(.subheadline)
                            .foregroundStyle(.secondary)
                    }
                    .accessibilityElement(children: .combine)
                }
                .accessibilityHint(Text("Shows details"))
            }
            .refreshable { @MainActor in
                await scene.interactor.load(request: .init())
            }
        case .empty(let title, let message)?:
            ContentUnavailableView(title, systemImage: "tray", description: Text(message))
        case .failed(let message)?:
            ContentUnavailableView {
                Label("Couldn't load", systemImage: "exclamationmark.triangle")
            } description: {
                Text(message)
            } actions: {
                Button("Try again") {
                    Task { await scene.interactor.load(request: .init()) }
                }
            }
        }
    }
}

#if DEBUG
#Preview("Loaded") {
    NavigationStack {
        ExampleListView(scene: ExampleListConfigurator.make(
            fetchItems: FetchItemsUseCase(repository: MockItemRepository()),
            showDetail: { _ in },
            showAbout: {}
        ))
    }
}

#Preview("Failed") {
    NavigationStack {
        ExampleListView(scene: ExampleListConfigurator.make(
            fetchItems: FetchItemsUseCase(repository: MockItemRepository(result: .failure(.offline))),
            showDetail: { _ in },
            showAbout: {}
        ))
    }
}
#endif
