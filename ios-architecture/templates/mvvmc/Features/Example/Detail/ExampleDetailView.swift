import SwiftUI

struct ExampleDetailView: View {
    @State private var viewModel: ExampleDetailViewModel

    init(viewModel: ExampleDetailViewModel) {
        _viewModel = State(initialValue: viewModel)
    }

    var body: some View {
        Group {
            switch viewModel.state {
            case .loading:
                ProgressView()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            case .loaded(let content):
                Form {
                    Section {
                        Text(content.detail)
                    } header: {
                        Text(content.title)
                    } footer: {
                        Text("Updated \(content.updated)")
                    }
                }
                .navigationTitle(content.title)
            case .failed(let message):
                ContentUnavailableView {
                    Label("Couldn't load", systemImage: "exclamationmark.triangle")
                } description: {
                    Text(message)
                } actions: {
                    Button("Try again") {
                        Task { await viewModel.load() }
                    }
                }
            }
        }
        .navigationBarTitleDisplayMode(.inline)
        .task {
            await viewModel.load()
        }
    }
}

#if DEBUG
#Preview("Loaded") {
    NavigationStack {
        ExampleDetailView(viewModel: ExampleDetailViewModel(
            itemID: Item.samples[0].id,
            repository: MockItemRepository()
        ))
    }
}

#Preview("Not found") {
    NavigationStack {
        ExampleDetailView(viewModel: ExampleDetailViewModel(
            itemID: UUID(),
            repository: MockItemRepository()
        ))
    }
}
#endif
