# app-cli: drive the app from a shell

`app-cli` builds the app with fixtures and prints one JSON object per command. It has no colours, spinners or prompts, so agents and scripts can read it.

## Running

```bash
# quiet build + run (prints build errors only if the build fails)
python3 <skills>/ios-headless-cli/scripts/headless.py exec Packages/AppCore -- "ls" "do onAppear"
python3 <skills>/ios-headless-cli/scripts/headless.py exec Packages/AppCore --fixtures offline -- "do onAppear" "ls"

# direct
swift run --package-path Packages/AppCore app-cli exec --compact "ls" "do select {\"id\":\"item-1\"}"
swift run --package-path Packages/AppCore app-cli run Scenarios/favourite.scenario
printf 'ls\ndo onAppear\n' | swift run --package-path Packages/AppCore app-cli repl --fixtures empty
```

Each `exec`/`run` starts a fresh app. State doesn't persist between invocations, so put a whole flow in one call.

## Commands

| Command | Does | Output |
|---|---|---|
| `ls` | Shows the focused screen | `screen`, `path`, `state`, `actions` (name, title, `example` payload, `lent: true` if from a container) |
| `do <action> [json]` | Runs an action and waits for its effects | `did`, `screen`, `state` (the new focused state) |
| `expect <pointer> <json>` | Waits up to 2 s for a state value | ok, or the actual value and last state |
| `expect-screen <Name>` | Waits up to 2 s for the focused screen | ok, or the actual screen |
| `tree` | Shows every node from root to focus, with state and lent actions | `nodes` |
| `reset [fixtures]` | Rebuilds the app, optionally with another fixture set | `fixtures`, `screen` |
| `fixtures` | Lists the fixture sets | `fixtures`, `current` |

JSON pointers: `/rows/0/title`, `/errorMessage`, `/rows#count` (the length of an array or object).

Exit status is 0 if every command succeeded, else 1. `run` stops at the first failure and reports its `line`. Any network attempt also fails the run.

## Scenario files

A scenario is a plain-text transcript, one command per line, with `#` comments. Keep them in `Packages/AppCore/Scenarios/`:

```
# Favourite an item and come back
do onAppear
expect /rows#count 3
do select {"id":"item-1"}
expect-screen ItemDetail
do onAppear
do toggleFavorite
expect /isFavorite true
do back
expect-screen ItemsList
```

Use scenarios for quick checks and smoke runs in CI. Turn anything worth keeping into a Swift Testing journey: typed assertions survive renames better.

## The agent loop

1. `ls`: what is on screen, what can I do, what payload does each action take?
2. `do …`: act, and read the new state that comes back. No separate `ls` is needed.
3. Compare the state with the acceptance criterion. If it's wrong, fix `update(_:)`, rebuild (`exec` rebuilds incrementally in seconds), and repeat the same command line.
4. When it's right, write the journey test.

Don't open the simulator to check logic. Open it only to look at layout once the logic is green.

## Reproduce a bug

1. Turn the report into data: add a `FixtureSet` (e.g. `bug1234`) holding the data the user had.
2. Write the failing transcript as a scenario. Run it and watch it fail at the line that shows the bug.
3. Fix `update(_:)` or the service mapping. The scenario passes.
4. Turn it into a journey test named after the behaviour ("Reordering skips discontinued items"). Delete the scenario or keep it as a smoke check.

## Adding commands

`CLI.swift` is project code: add commands when the team needs them, e.g. `login <fixture-user>`, `clock advance 3600` (with an injected clock), or `events` (recorded analytics). Keep every command's output a single JSON object.
