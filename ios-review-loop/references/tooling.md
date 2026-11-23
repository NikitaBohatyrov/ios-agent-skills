# Gate tooling: formatter, linter, build, tests

`gate.py detect` shows what will run and why. Detection order:

| Step | Detected from | Command (changed Swift files as `{files}`) |
|---|---|---|
| format | `.swiftformat` + `swiftformat` on PATH | check: `swiftformat --lint {files}` · fix: `swiftformat {files}` |
| | `.swift-format` + `swift-format` or Swift 6 toolchain | check: `swift-format lint --strict {files}` · fix: `swift-format format -i {files}` |
| lint | `.swiftlint.yml` + `swiftlint` on PATH | `swiftlint lint --quiet --strict {files}` · fix: `swiftlint --fix --quiet {files}` |
| build | `scripts/build.sh` (`ios-sim-verify` kit) → root `Package.swift` → headless core package | as named |
| test | headless core (`headless.py test`) → `scripts/test.sh` → root `Package.swift` | as named |
| extra | headless core → `headless.py check`; plus `commands.extra` | as named |

A tool that is installed but has no config file is **not** run. The team hasn't opted in, and default rules would flood the review with unrelated violations.

## Configure the project's real commands

Most apps need an explicit build and test command. Put them in `.agents/config.json` (committed):

```json
{
  "commands": {
    "build": "xcodebuild -scheme MyApp -destination 'platform=iOS Simulator,name=iPhone 17' -quiet build",
    "test": "python3 ~/Developer/ios-agent-skills/ios-headless-cli/scripts/headless.py test Packages/AppCore && xcodebuild -scheme MyApp -destination 'platform=iOS Simulator,name=iPhone 17' -quiet -only-testing:MyAppTests test",
    "lint": "swiftlint lint --quiet --strict {files}",
    "lint_fix": "swiftlint --fix --quiet {files}",
    "format": "swiftformat {files}",
    "format_check": "swiftformat --lint {files}",
    "extra": [
      "python3 ~/Developer/ios-agent-skills/ios-architecture/scripts/audit.py MyApp",
      "python3 ~/Developer/ios-agent-skills/ios-localization/scripts/l10n_lint.py MyApp"
    ]
  },
  "review": { "base": "origin/develop" }
}
```

The `headless.py` part of the test command applies only to projects that already adopted a headless core (`/ios-headless-cli`, opt-in).

Tips:

- Use `-quiet` with `xcodebuild`. The gate already keeps only error, warning and failure lines, but a smaller log is faster to scan.
- Prefer the `ios-sim-verify` scripts (`scripts/build.sh`, `scripts/test.sh`). They use their own DerivedData and xcbeautify, and they print errors only.
- If the project uses Mint, mise or a Makefile, point the commands at those (`mint run swiftlint …`, `make lint`).
- Keep the gate's test step fast: headless suite plus unit tests. Run UI and snapshot tests once at integration, not every loop.

## Changed files only

By default, format and lint see only Swift files changed against the review base (committed, uncommitted and untracked). `--all-files` checks everything, which is useful once when adopting a linter, never inside a review loop.

## Pre-existing failures

If the build or tests were already red on the base branch, the gate will fail for reasons this change didn't cause. Check the base (`git stash; gate.py --steps build,test; git stash pop`). Record the pre-existing failure in the ledger as a `wontfix` with `--note "pre-existing on <base>"`, and continue. Don't fix unrelated failures inside a review loop.

## Logs

Every step writes `.agents/logs/gate-<step>.log`, and the console shows at most 12 relevant lines per step plus a by-rule summary for lint. Grep the log for details rather than re-running the step.
