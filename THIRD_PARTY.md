# Third-party skills

These folders are copies of open-source skills, kept under their upstream names so `vendor.sh` can refresh them. Each folder keeps its upstream `LICENSE` (all MIT). Only `SKILL.md`, `references/` and `LICENSE` are vendored.

| Folder | Author | Upstream | Commit | Fetched |
|---|---|---|---|---|
| `swiftui-pro` | Paul Hudson | [twostraws/SwiftUI-Agent-Skill](https://github.com/twostraws/SwiftUI-Agent-Skill) | ce32af1 | 2026-10-16 |
| `swift-concurrency-pro` | Paul Hudson | [twostraws/Swift-Concurrency-Agent-Skill](https://github.com/twostraws/Swift-Concurrency-Agent-Skill) | bee3f69 | 2026-10-16 |
| `swift-testing-pro` | Paul Hudson | [twostraws/Swift-Testing-Agent-Skill](https://github.com/twostraws/Swift-Testing-Agent-Skill) | 2d6bba1 | 2026-10-16 |
| `swiftui-liquid-glass` | Thomas Ricouard | [Dimillian/Skills](https://github.com/Dimillian/Skills) | 05ba982 | 2026-10-16 |

Refresh with `./vendor.sh`, then read the diff before relying on the update.

Not vendored on purpose:

- **MobileBuildMCP** (formerly XcodeBuildMCP, by Sentry) is a tool, not a skill. Install it with `ios-project-setup/scripts/setup-machine.sh`. Claude Code reads its server instructions directly, so it needs no skill.
- **figma-to-swiftui** (daetojemax) calls Figma MCP for every screen, which exhausts a free seat's ~20 calls a month. `ios-figma-snapshot` replaces it.

## Ideas credited

- **`ios-headless-cli`** is an independent take on the approach Shopify described in [Reflex: testing app logic without a simulator](https://shopify.engineering/reflex) (Shopify Engineering). No Shopify code is used, and the project is not affiliated with or endorsed by Shopify. The idea it borrows: a UI-free core package, view models with a uniform state/action shape, introspection that exposes each screen as data, and a command-line driver for agents and tests.
