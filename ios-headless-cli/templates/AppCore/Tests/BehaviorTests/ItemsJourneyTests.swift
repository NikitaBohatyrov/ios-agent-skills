import AppCore
import AppCoreFixtures
import AppCoreIntrospection
import Testing

/// Behaviour tests: real view models, flows and navigation; fixtures only at the edges.
/// One test per journey, written as what the user did and what they saw.
@MainActor
@Suite("Items journeys")
struct ItemsJourneyTests {
    @Test("Browse the list, open an item, favourite it, go back")
    func browseAndFavorite() async throws {
        let session = BehaviorSession(fixtures: .standard)
        let driver = session.driver

        try await driver.perform("onAppear")
        #expect(driver.screen == "ItemsList")
        #expect(try driver.value(at: "/rows#count") as? Int == 3)

        try await driver.perform("select", SelectItemInput(id: "item-1"))
        try await driver.expectScreen("ItemDetail")
        try await driver.perform("onAppear")
        let detail = try driver.focused(as: ItemDetailViewModel.self)
        #expect(detail.state.title == "Milk")
        #expect(detail.state.isFavorite == false)

        try await driver.perform("toggleFavorite")
        #expect(detail.state.isFavorite == true)

        try await driver.perform("back")
        try await driver.expectScreen("ItemsList")
        try session.finish()
    }

    @Test("An empty account shows the empty state")
    func emptyList() async throws {
        let session = BehaviorSession(fixtures: .empty)
        try await session.driver.perform("onAppear")
        let list = try session.driver.focused(as: ItemsListViewModel.self)
        #expect(list.state.phase == .empty)
        try session.finish()
    }

    @Test("Offline shows an error that names the problem")
    func offline() async throws {
        let session = BehaviorSession(fixtures: .offline)
        try await session.driver.perform("onAppear")
        let list = try session.driver.focused(as: ItemsListViewModel.self)
        #expect(list.state.phase == .failed)
        #expect(list.state.errorMessage?.contains("offline") == true)
        try session.finish()
    }

    @Test("A deep link opens the item on the items tab")
    func deepLink() async throws {
        let session = BehaviorSession(fixtures: .standard)
        try await session.driver.perform("selectTab", SelectTabInput(tab: .settings))
        #expect(session.driver.screen == "Settings")

        try await session.driver.perform("openURL", json: #"{"url": "app://items/item-2"}"#)
        try await session.driver.expectScreen("ItemDetail")
        #expect(session.driver.path == ["App", "ItemsFlow", "ItemDetail"])
        try session.finish()
    }

    @Test("Actions that aren't on screen are refused with the list of what is")
    func unknownAction() async throws {
        let session = BehaviorSession(fixtures: .standard)
        await #expect(throws: DriverError.self) {
            try await session.driver.perform("toggleFavorite")
        }
        await #expect(throws: IntrospectionError.self) {
            try await session.driver.perform("select", json: #"{"identifier": 1}"#)
        }
        try session.finish()
    }
}
