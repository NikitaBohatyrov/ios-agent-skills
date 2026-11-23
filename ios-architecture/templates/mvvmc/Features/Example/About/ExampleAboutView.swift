import SwiftUI

/// A screen with no logic gets no view model: plain values in, closures out.
struct ExampleAboutView: View {
    let onOpenSettings: () -> Void
    let onDone: () -> Void

    var body: some View {
        List {
            Section {
                Text("This flow shows the MVVM-C pattern: a coordinator, a router, and one view model per screen.")
            }
            Section {
                Button("Open Settings", systemImage: "gear", action: onOpenSettings)
            }
        }
        .navigationTitle("About")
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button("Done", action: onDone)
            }
        }
    }
}

#if DEBUG
#Preview {
    NavigationStack {
        ExampleAboutView(onOpenSettings: {}, onDone: {})
    }
}
#endif
