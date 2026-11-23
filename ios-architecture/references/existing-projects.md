# Existing projects: audit and migrate

Never re-architect an app in one pass. Ship features while the structure improves underneath, and keep every step building and green.

## 1. Read before judging (15 minutes)

```bash
python3 <skills>/ios-architecture/scripts/audit.py <AppSourceDir> --map
```

The audit reports the layers it recognises, the pattern in use (view models, coordinators, VIP scenes, view controllers), the default actor isolation, violations, and with `--map` a suggested home for every non-standard folder.

Then look by hand at:
- **Entry point and navigation:** `@main`, root view, how screens are pushed (`NavigationLink(destination:)`, `NavigationPath`, a router, UIKit coordinators).
- **Data access:** where `URLSession`, persistence (`ModelContext`, Core Data, `UserDefaults`) and singletons (`.shared`) are used.
- **State:** `ObservableObject` vs `@Observable`, where view models are created, how errors and loading are shown.
- **Tests:** what is tested today, and what can't be tested because of singletons.
- **Target membership:** synchronised folders or classic groups (`grep -c PBXFileSystemSynchronizedRootGroup *.xcodeproj/project.pbxproj`).

## 2. Write the target down

Create `ARCHITECTURE.md` from `templates/ARCHITECTURE.md` (or with `scaffold.py project --dry-run` to see the defaults) and add a **Current vs target** section:

```markdown
## Current vs target
| Area | Today | Target | Plan |
|---|---|---|---|
| Screens | MVVM, VMs create APIService.shared | MVVM-C, deps injected | per feature, when touched |
| Navigation | NavigationLink in views | coordinator + Router per tab | Notes first (most changes) |
| Data | Services/ mixing protocols, HTTP, caching | Domain protocols + Data impls | extract NotesService first |
```

Match the app's existing pattern unless there's a strong reason. A clean MVVM app becomes MVVM-C; a UIKit VIP app keeps VIP for new SwiftUI scenes (see `clean-swift-vip.md`). Two patterns side by side is acceptable only with a written boundary (per feature) in `ARCHITECTURE.md`.

## 3. Migrate in this order

Each step is small, independently shippable, and makes the next one easier.

1. **Seams for data access.** For the most-used service, define a Domain protocol (`NoteRepository`) with the methods screens use. Make the existing class conform (rename it `LiveNoteRepository` later). Add a `Mock…` in `PreviewSupport/`. No behaviour change.
2. **Composition root.** Create `AppContainer` that builds the live implementation. Replace `.shared` access in one screen at a time with injected protocols. Singletons can stay alive behind the container while screens migrate.
3. **Entities and DTOs.** Where views use `Codable` API models directly, introduce entities in Domain and map in Data. Do it per endpoint, starting with the screens you're about to change.
4. **View models.** Convert `ObservableObject` + `@Published` to `@MainActor @Observable` when you touch the file: `@StateObject` → `@State`, `@ObservedObject` → plain property or `@Bindable`, `@EnvironmentObject` → `@Environment(Type.self)` or injection. Collapse state booleans into one state enum.
5. **Navigation.** Per flow: add `<Feature>Route`, a coordinator with `Router<Route>`, a flow view; replace `NavigationLink(destination:)` with view-model outputs. Start with the flow that has the most navigation bugs or the deep-link requirement.
6. **Folders.** Move files into the layout as you touch them (`git mv`, moves in their own commits). With classic groups, move in Xcode so the project file follows.
7. **Use cases.** When the same rule appears in two view models, extract it to `Domain/UseCases/` with tests.
8. **Modules.** Only when the pain in `modularization.md` shows up.

## Boy-scout rules while migrating

- New features follow the target layout from day one (`scaffold.py feature …`).
- A file you edit for a feature gets moved and modernized in a separate, preceding commit, if the change is small.
- Never mix a pure move with logic changes in one commit.
- Keep the audit's error count going down; never let a new error in. In CI, `audit.py --strict` can gate new code once the backlog is cleared.

## Recipes

**Massive view → screen**
1. List what `body` does besides layout: loading, formatting, validation, navigation.
2. Create `<Screen>ViewModel` with a state enum; move loading and formatting there; inject the repository.
3. Replace navigation with outputs; let the parent coordinator (or, until one exists, the parent view) handle them.
4. Split the remaining layout into subviews that take plain values.

**Massive view model → view model + use cases**
1. Group methods by the rule they implement; anything not about this screen's state is a candidate use case.
2. Move each rule into `Domain/UseCases/` with its own tests; the view model calls it.
3. If the screen still does two jobs, split it into two screens or a parent + child.

**Singleton service → repository**
1. Protocol in Domain with only the methods callers use.
2. `extension APIService: NoteRepository {}` as a bridge, mapped errors.
3. Inject through `AppContainer`; remove `.shared` from screens one by one.
4. When no screen references `APIService` anymore, rename to `LiveNoteRepository` and delete the bridge.

**UIKit coordinators → SwiftUI flows**
Keep the UIKit coordinator as the parent and host SwiftUI flows in `UIHostingController`s it pushes. Inside each hosted flow, use `Router<Route>` + `NavigationStack` only when the whole flow is SwiftUI; otherwise let the UIKit coordinator keep pushing and pass outputs as closures.

## What to report after an audit

- The layout and pattern found, in two lines.
- The top 3–5 risks (singletons in screens, navigation in views, DTOs in UI, untestable rules), each with file examples.
- The target and the first three migration steps, sized so each fits in a normal PR.
- What you deliberately left alone, and why.
