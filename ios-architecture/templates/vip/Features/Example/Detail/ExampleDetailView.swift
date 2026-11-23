import SwiftUI

struct ExampleDetailView: View {
    @State private var scene: ExampleDetailScene

    init(scene: ExampleDetailScene) {
        _scene = State(initialValue: scene)
    }

    var body: some View {
        Group {
            switch scene.store.content {
            case nil:
                ProgressView()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            case .loaded(let title, let detail, let updated)?:
                Form {
                    Section {
                        Text(detail)
                    } header: {
                        Text(title)
                    } footer: {
                        Text("Updated \(updated)")
                    }
                }
                .navigationTitle(title)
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
        .navigationBarTitleDisplayMode(.inline)
        .task {
            await scene.interactor.load(request: .init())
        }
    }
}

#if DEBUG
#Preview("Loaded") {
    NavigationStack {
        ExampleDetailView(scene: ExampleDetailConfigurator.make(
            itemID: Item.samples[0].id,
            repository: MockItemRepository()
        ))
    }
}

#Preview("Not found") {
    NavigationStack {
        ExampleDetailView(scene: ExampleDetailConfigurator.make(
            itemID: UUID(),
            repository: MockItemRepository()
        ))
    }
}
#endif
