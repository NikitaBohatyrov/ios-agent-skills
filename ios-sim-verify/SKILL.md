---
name: ios-sim-verify
description: Build, run, test and screenshot an iOS app on the Simulator from the command line with short output - MobileBuildMCP first, xcodebuild/simctl scripts as fallback, direct-to-screen DEBUG launches, small and large iPhone screenshots. Use to compile, launch or run tests, check a screen against its design, or fix a failing build or test.
---

# iOS Simulator Verify (Xcode 26+, iOS 26+)

**Every change ends with proof: it builds, it launches on the screen you changed, and it looks like the design.**

An agent that edits SwiftUI without looking at the result drifts away from the design and ships broken layouts. This skill makes the build → launch → screenshot → compare loop cheap enough to run after every screen: one command, short output, straight to the right screen.

## Workflow

1. **Know the project.** Read `.kit.env` (written by `ios-project-setup/scripts/bootstrap.sh`; re-run it if the file is missing): project, scheme, bundle id, simulator, unit-test target. If MobileBuildMCP tools are available, call `session_show_defaults` once; defaults are preset in `.mobilebuildmcp/config.yaml`, so don't run discovery.
2. **Build.** Prefer the MCP `build_sim` / `build_run_sim`. Fallback: `./scripts/build.sh`. Fix the **first** error only, then rebuild - later errors are usually cascades. The full log is in `build/logs/last-build.log`; grep it instead of rereading.
3. **Launch straight onto the screen you changed.** Make sure the app has the DEBUG router from `templates/DebugLaunch.swift` (copy it into the app once, register screens with mock data). Then `./scripts/run.sh -screen <Name> -mock YES`, or MCP `launch_app_sim` with the same args. No tapping through onboarding.
4. **Look.** MCP `screenshot` (or `xcrun simctl io booted screenshot /tmp/s.png`) and read the image next to `design/screens/<NN-name>.png`. Use `snapshot_ui` for the accessibility tree with frames when you need exact positions or need to tap.
5. **Compare** in this order: layout and hierarchy → spacing and sizes → typography → colours → icons and images → states. Fix, relaunch, re-check. **Max 2 polish rounds per screen**, then note leftovers and move on.
6. **Check sizes** before calling a screen done: `./scripts/shots.sh <label> -screen <Name> -mock YES` screenshots the small and large iPhones from `SHOT_SIMS`. Look for truncation, overlaps, safe-area and keyboard problems. `APPEARANCE=dark` when the design has dark mode.
7. **Test.** `./scripts/test.sh` (unit tests only, fast), `./scripts/test.sh all` before wrap-up, `./scripts/test.sh Target/Suite` for one suite. MCP `test_sim` is fine too.
8. **Commit** once it builds, looks right and tests pass.

## Tools

| Need | MobileBuildMCP tool | Script fallback |
|---|---|---|
| Build | `build_sim` | `scripts/build.sh` (`clean` to clean first) |
| Build + launch | `build_run_sim` | `scripts/run.sh [-screen X -mock YES]` |
| Launch only | `launch_app_sim` | `NO_BUILD=1 scripts/run.sh ...` |
| Screenshot | `screenshot` | `xcrun simctl io booted screenshot f.png` |
| UI tree / tap / type / swipe | `snapshot_ui`, `tap`, `type_text`, `swipe`, `batch` | - |
| Multi-device shots | - | `scripts/shots.sh label [launch args]` |
| Tests | `test_sim` | `scripts/test.sh [all \| Target/Suite]` |
| Appearance, location, status bar | `set_sim_appearance`, `set_sim_location`, `sim_statusbar` | `xcrun simctl ui/location/status_bar` |
| Push notification | - | `xcrun simctl push booted <bundle id> payload.apns` |
| Open a URL / deep link | - | `xcrun simctl openurl booted myapp://path` |
| Crash / logs | `debug_attach_sim`, `debug_stack` | `xcrun simctl spawn booted log stream --predicate 'process == "App"'` |
| SwiftUI preview render (Xcode open) | Xcode MCP `RenderPreview` | - |
| Apple docs (Xcode open) | Xcode MCP `DocumentationSearch` | - |

The scripts live in this skill's `scripts/` folder; `ios-project-setup`'s bootstrap copies them into the project's `scripts/`. They need `.kit.env` and use their own DerivedData (`build/DerivedData`), so they never fight Xcode's own build.

## Design check without filling your context

`templates/agents/ui-verifier.md` is a read-only subagent (bootstrap installs it in `.claude/agents/`). Give it a screen name and its design PNG, and it launches the screen, screenshots it and returns at most 10 concrete differences with SwiftUI fixes. Use it after building a screen, so the screenshots stay out of the main context.

## Rules

1. **Short output in, details on demand.** Never paste a whole xcodebuild log into context. The scripts print errors only; grep `build/logs/last-*.log` for anything else. *Why: build logs blow the context and hide the one line that matters.*
2. **One build at a time.** Don't build from Xcode and the CLI at once, and don't run two scripts in parallel - they share DerivedData. If you see "database is locked", wait for the other build or run `scripts/build.sh` again.
3. **Mock data in DEBUG, never in Release.** `DebugLaunch` and mocks stay behind `#if DEBUG`. *Why: reviewers grep for leftover test code.*
4. **Simulator only.** Don't touch signing or devices. Simulator builds need no signing.
5. **Don't edit `project.pbxproj` by hand.** New Xcode projects use folder-synchronised groups: files added to the app folder build automatically. If a file is not picked up, tell the user instead of editing the project file.
6. **Accessibility is part of "looks right".** Check `snapshot_ui` labels on icon-only buttons, and check the largest Dynamic Type size on at least one screen (`xcrun simctl ui booted content_size accessibility-extra-extra-extra-large`, then reset with `large`).
7. **Stop polishing at diminishing returns.** Two rounds per screen. Spend leftover time on the next screen, states or tests.

## Troubleshooting

- *Unable to find a destination*: the simulator name in `.kit.env` doesn't exist. `xcrun simctl list devices available`, then fix `SIM_NAME`.
- *App launches to the old UI*: you launched without building, or the build failed. Check the script's last line.
- *Blank screen on `-screen X`*: X isn't registered in `DebugLaunch.screens`, or the name doesn't match.
- *Tests hang*: a UI test target is included. Use `scripts/test.sh` (unit only), or add `-only-testing`.
- *MobileBuildMCP tool missing*: its workflow isn't enabled. Add it to `enabledWorkflows` in `.mobilebuildmcp/config.yaml` and restart the session.

## Output

After each verification, report in two or three lines: what was built, which screen and devices were checked, what differs from the design (or "matches"), test result, and the commit made.
