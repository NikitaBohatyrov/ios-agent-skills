# iOS Agent Skills

Reusable skills for agentic iOS development. Each skill is a folder an AI coding agent loads on demand. It teaches the agent how to make decisions in one area of an iOS app, and ships with references, copy-ready Swift templates and helper scripts.

Skills use the standard `SKILL.md` format. One copy of this folder serves every project.

**Where they run:** the building and review skills work in any agent that reads skill folders. The four workflow skills need [Claude Code](https://claude.com/claude-code): `ios-time-guard` runs on its hooks, `ios-orchestrator` dispatches its subagents or `claude -p`, `ios-review-loop` sends reviewer subagents (its gate and ledger scripts run anywhere), and `ios-project-setup` writes Claude Code config. The manual-only switch on `ios-headless-cli` (`disable-model-invocation`) is a Claude Code field too; other agents only see its description, which says the same.

## Getting started

### All 14 skills at a glance

- **Workflow (Claude Code):** `ios-project-setup` (Mac + project setup), `ios-orchestrator` (ticket → plan → parallel agents), `ios-review-loop` (review → fix loops with lint, format, build, tests), `ios-time-guard` (time budgets, stuck and slow-build detection)
- **Building:** `ios-architecture` (MVVM-C / VIP, scaffold, audit), `ios-figma-snapshot` (Figma → local design files), `ios-animation` (SwiftUI motion and haptics), `ios-localization` (String Catalog, typed keys), `ios-sim-verify` (build, run, test, screenshot from the CLI)
- **Review (third-party, MIT):** `swiftui-pro`, `swift-concurrency-pro`, `swift-testing-pro`, `swiftui-liquid-glass`
- **Opt-in only:** `ios-headless-cli` (logic tests without the simulator; runs only when you type `/ios-headless-cli`)

Details for each are in [Skills](#skills) below.

### What you need

- A Mac with **Xcode 26+** and an iOS 26 simulator runtime
- **Python 3.9+** (the `python3` that comes with Xcode's command line tools is enough)
- **[Claude Code](https://claude.com/claude-code)**, logged in once
- **Homebrew**, only for the one-time machine setup (installs xcbeautify and MobileBuildMCP)
- Optional: a Figma personal access token, only for `ios-figma-snapshot`

### Steps

1. **Put this folder somewhere permanent**, for example `~/Developer/ios-agent-skills` (unzip or clone it there). Installs are symlinks, so don't move the folder afterwards. If you do, run `./install.sh` again.
2. **Install the skills** for every project with `./install.sh`, or for one project with `./install.sh ~/Code/MyApp`. Use `--only` to pick a few ([Install](#install) has all the options).
3. **Check it worked:** `./install.sh --list` shows the 14 skills. Start a new Claude Code session, which picks them up on start.
4. **Set up the Mac once:** `ios-project-setup/scripts/setup-machine.sh`. Add `--check` to only report what's missing.
5. **Set up each project once:** `ios-project-setup/scripts/bootstrap.sh ~/Code/MyApp`, or add `--private` so nothing gets committed. It writes `CLAUDE.md`, build/test scripts, `.agents/config.json`, agent definitions and the time-guard hooks, and links the skills. Then fill any build, test or lint command that `gate.py detect` reports as *skip* in `.agents/config.json`.
6. **Work as usual:** run `claude` in the project and ask, for example "Orchestrate PROJ-123", "review my changes, a few passes" or "time-box this to 45 minutes". Skills load by themselves when a request matches; `ios-headless-cli` runs only when you call it by name.

Only want a few skills (say `swiftui-pro` and `ios-animation`) without the agent workflow? Steps 1–3 are enough.

## Skills

| Skill | What it does |
|---|---|
| [`ios-animation`](ios-animation/SKILL.md) | Picks the right animation technique for the job (springs, keyframes, gestures, physics, paths, layout and hero transitions, Liquid Glass morphing, Rive/Lottie, skeletal rigs, flipbooks and video, particles, Metal shaders) and builds it in SwiftUI for iOS 26+, with haptics, Reduce Motion fallbacks and a quality checklist. |
| [`ios-architecture`](ios-architecture/SKILL.md) | Sets up and maintains the app's architecture: MVVM-C (default) or Clean Swift (VIP) screens on Clean Architecture layers (Domain / Data / Features), one folder layout, coordinators with typed routes, a composition root for dependency injection, Swift 6 isolation per layer. `scaffold.py` creates a new project, a feature or a screen (with tests and `ARCHITECTURE.md`); `audit.py` checks an existing codebase's boundaries and maps legacy folders to the layout. |
| [`ios-sim-verify`](ios-sim-verify/SKILL.md) | Builds, runs, tests and screenshots the app on the Simulator from the CLI. Uses MobileBuildMCP first, with `xcodebuild`/`simctl` scripts as a fallback, xcbeautify-trimmed logs, a DEBUG router that opens any screen directly (`-screen Name -mock YES`) and small/large-iPhone screenshots. |
| [`ios-figma-snapshot`](ios-figma-snapshot/SKILL.md) | Captures a whole Figma file in at most 3 rate-limited API calls: screen PNGs, per-screen layout specs, design tokens, and SVG icons and images as an asset catalog. Then implements SwiftUI screens from those local files. Built for free/Starter/view-only seats (~20 calls a month). |
| [`ios-localization`](ios-localization/SKILL.md) | Builds a translation-ready localisation layer without translating anything yet: String Catalog, typed `L10n` keys with English defaults and translator comments, FormatStyle helpers, Dynamic Type typography and adaptive layouts (iOS 26, iPhone portrait). Finds what breaks with a static lint and a simulator matrix of text sizes × pseudo-languages (doubled, bounded, accented, right-to-left), then fixes it. `l10n.py export/import` takes translations in from CSV/JSON later. |
| [`ios-project-setup`](ios-project-setup/SKILL.md) | Gets a Mac and a project ready for agents in two commands. `setup-machine.sh` checks or installs Xcode, the simulator runtime, xcbeautify, MobileBuildMCP, Claude Code and the Figma token. `bootstrap.sh` detects the scheme, test target and simulators, then writes CLAUDE.md, merged permissions, MCP config, `.kit.env`, the build/test/screenshot scripts and DebugLaunch, links the skills and runs the agent-workflow setup. It runs in team mode (shared config committed, machine-specific files ignored) or `--private`, on new and existing apps. |
| [`ios-headless-cli`](ios-headless-cli/SKILL.md) | Runs and tests app logic without Xcode builds or a simulator (inspired by Shopify's Reflex, Swift only). A core package builds for iOS and macOS, with uniform view models (State/Action/update), navigation and deep links in Core, introspection nodes, an `app-cli` with `ls`/`do`/`expect`, Swift Testing journeys (~10 ms each) and a zero-network guard. `headless.py init/node/check/test/exec`. **Manual only:** agents never load it on their own. Start it with `/ios-headless-cli`, then adopt it one feature at a time. |
| [`ios-time-guard`](ios-time-guard/SKILL.md) | Time budgets and stuck detection through Claude Code hooks. It flags re-reading, repeated build errors, slow builds and tests, and no progress, nudges the agent with a concrete fix, pauses work tools after the budget plus grace, and makes the agent write a reason-coded overrun report. `digest` turns reports into prompt fixes and `learnings.md` candidates. |
| [`ios-review-loop`](ios-review-loop/SKILL.md) | Iterative review: sizes the diff (tier → loops, areas, high-risk code), runs the formatter, linter, build and tests as a gate, sends fresh read-only reviewers (one per area, in parallel, for big changes), tracks findings in a ledger across loops, verifies fixes, and stops on clean, cap or divergence. |
| [`ios-orchestrator`](ios-orchestrator/SKILL.md) | Takes a feature from Jira, Notion, Slack, Figma or docs (through your org's knowledge gateway or MCP connectors) to merged code. It writes a brief and a shared context pack, plans streams with disjoint ownership in waves, decides agents and worktrees, renders, lints and improves sub-agent prompts, dispatches subagents or headless `claude -p`, re-prompts from overrun reports, merges, runs the integration review and records learnings. |

### Third-party skills

Copied from upstream (MIT). Sources and commits are in [THIRD_PARTY.md](THIRD_PARTY.md); refresh with `./vendor.sh`.

| Skill | Author | What it does |
|---|---|---|
| [`swiftui-pro`](swiftui-pro/SKILL.md) | Paul Hudson | Writes and reviews SwiftUI with modern APIs: deprecations, data flow, navigation, accessibility, performance, iOS 27 and iPhone Duo layouts. |
| [`swift-concurrency-pro`](swift-concurrency-pro/SKILL.md) | Paul Hudson | Swift 6.2+ concurrency correctness: actors and reentrancy, structured tasks, cancellation, Sendable diagnostics. |
| [`swift-testing-pro`](swift-testing-pro/SKILL.md) | Paul Hudson | Writes and reviews Swift Testing suites: `#expect`/`#require`, parameterised tests, async tests, confirmations, XCTest migration. |
| [`swiftui-liquid-glass`](swiftui-liquid-glass/SKILL.md) | Thomas Ricouard | iOS 26+ Liquid Glass: `glassEffect`, `GlassEffectContainer`, glass button styles, morphing, fallbacks. |

## Project quickstart

```bash
# once per Mac
ios-project-setup/scripts/setup-machine.sh                 # Xcode, simulator, xcbeautify, MobileBuildMCP, Figma token
# once per project clone (new app: after File > New > Project in Xcode)
ios-project-setup/scripts/bootstrap.sh ~/projects/MyApp     # CLAUDE.md, permissions, MCP, scripts, skills, agent workflow
cd ~/projects/MyApp && python3 scripts/figma_snapshot.py "<figma url>"
claude                                                      # e.g. "Orchestrate PROJ-123"
```

Working to a fixed time box (hackathon, demo, prototype, timed assignment)? Use the orchestrator's deadline mode: `orchestrate.py deadline <run> --in 4h` adds a feature freeze at 75 % and proposes cuts when the plan stops fitting.

## Install

```bash
# clone into a permanent folder first (installs are symlinks into it)
git clone https://github.com/NikitaBohatyrov/ios-agent-skills.git ~/Developer/ios-agent-skills
cd ~/Developer/ios-agent-skills

./install.sh                       # every project: symlinks into ~/.claude/skills
./install.sh ~/Code/MyApp          # one project: symlinks into MyApp/.claude/skills
./install.sh --only ios-architecture,swiftui-pro ~/Code/MyApp   # only the skills you name
./install.sh --copy ~/Code/MyApp   # vendor a copy to commit with the project (shared with a team)
./install.sh --uninstall           # remove the symlinks again
./install.sh --list                # show available skills
```

### Quick sets

Copy the line that fits and change the project path. Leave the path off to install for every project.

```bash
# new app or a refactor: structure, SwiftUI, concurrency, tests
./install.sh --only ios-architecture,swiftui-pro,swift-concurrency-pro,swift-testing-pro ~/Code/MyApp

# UI work: design import, motion, glass, localisation, simulator checks
./install.sh --only ios-figma-snapshot,ios-animation,swiftui-liquid-glass,ios-localization,ios-sim-verify ~/Code/MyApp

# everything (ios-project-setup/scripts/bootstrap.sh does this for you)
./install.sh ~/Code/MyApp

# agent workflow: orchestrate, time-box, review loops, headless verification
./install.sh --only ios-orchestrator,ios-time-guard,ios-review-loop,ios-headless-cli,swiftui-pro,swift-concurrency-pro,swift-testing-pro ~/Code/MyApp
```

## Agent workflow quickstart

The four workflow skills work alone and together:

```
ios-orchestrator ──plans, prompts, dispatches──▶ ios-implementer agents (one worktree each)
      ▲                                              │  ios-time-guard: budget, nudges, overrun report
      │ reports + time digest → better prompts       │  ios-headless-cli (manual): logic in seconds
      └──────────────── merge ◀── ios-review-loop ◀──┘  gate → parallel reviewers → fix → verify
```

```bash
# once per project: bootstrap.sh already ran this; on its own it writes .agents/, .claude/agents/ and time-guard hooks
python3 ~/Developer/ios-agent-skills/ios-orchestrator/scripts/orchestrate.py setup          # add --shared for team-wide hooks
python3 ~/Developer/ios-agent-skills/ios-time-guard/scripts/timeguard.py selftest           # 14 checks, ~2 s
python3 ~/Developer/ios-agent-skills/ios-review-loop/scripts/gate.py detect                # what the gate will run

# then, in Claude Code
#   "Orchestrate PROJ-1234"             -> ios-orchestrator (intake → plan → waves → merge → review)
#   "Review my changes, a few passes"   -> ios-review-loop
#   "Time-box this to 45 minutes"       -> ios-time-guard
#   "/ios-headless-cli"                 -> ios-headless-cli (manual only; never auto-loaded)
```

What lives in the project:

| Path | Commit? | What |
|---|---|---|
| `.agents/config.json` | yes | Build/test/lint commands, review base, orchestrator and time-guard settings |
| `.agents/learnings.md` | yes | Curated facts pasted into every agent prompt |
| `.claude/agents/ios-implementer.md`, `test-writer.md`, `ios-reviewer.md`, `ui-verifier.md` | yes | Subagent definitions |
| `.agents/bin/timeguard.py` | with `--shared` | Hook script (copied by setup) |
| `.agents/runs/`, `.agents/time/`, `.agents/logs/`, `.claude/worktrees/` | no (git-ignored) | Run folders, timers, gate logs, headless worktrees |

## New app quickstart

```bash
# 1. Xcode: File > New > Project > iOS App (SwiftUI, Swift Testing)
# 2. Agent-ready project: CLAUDE.md, permissions, MCP, scripts, skills, agent workflow, first commit
ios-project-setup/scripts/bootstrap.sh ~/Code/MyApp
# 3. Layout, composition root, router, a first working feature with tests, ARCHITECTURE.md
python3 ios-architecture/scripts/scaffold.py project ~/Code/MyApp/MyApp --module MyApp \
  --feature Home --entity Note --tests ~/Code/MyApp/MyAppTests          # add --pattern vip for Clean Swift
# Later: one command per feature or screen, and a boundary check before each PR
python3 ios-architecture/scripts/scaffold.py feature Orders --entity Order --with-domain --src ~/Code/MyApp/MyApp
python3 ios-architecture/scripts/audit.py ~/Code/MyApp/MyApp
```

Existing app: `python3 ios-architecture/scripts/audit.py ~/Code/OldApp/OldApp --map` shows the pattern in use, layer violations and where each folder should move, and `ios-architecture/references/existing-projects.md` gives the step-by-step migration.

Symlinks mean you improve a skill once, here, and every project picks the change up. Use `--copy` when teammates without this folder need the skill inside the project repo.

The agent loads a skill automatically when a request matches its description, for example "make the like button feel more alive" or "add a hero transition from the grid to the detail screen". You can also ask for it by name.

## How a skill is organised

```
ios-animation/
├── SKILL.md                 # always-loaded entry point: workflow, decision table, defaults, rules
├── references/              # one file per technique, read only when that technique is chosen
│   ├── springs.md  keyframes.md  gestures.md  physics.md  paths.md
│   ├── layout-transitions.md  designer-assets.md  skeletal-rigs.md
│   ├── flipbook-video.md  particles.md  shaders.md  combining.md
│   ├── haptics.md           # pairing motion with sensory feedback
│   └── quality-checklist.md # Reduce Motion matrix, performance, verification
├── templates/               # SwiftUI components with #Previews, built on shared motion tokens
│   ├── MotionTokens.swift   # copy this first; every template uses it
│   ├── Springs.swift  Keyframes.swift  Gestures.swift  Physics.swift  Paths.swift
│   ├── LayoutTransitions.swift  SkeletalRig.swift  Flipbook.swift  Particles.swift
│   ├── Shaders.swift  Shaders.metal
│   └── Combined.swift       # move + react + celebrate in one moment
└── scripts/
    └── svg_to_swiftui.py    # SVG → animatable SwiftUI Shape, or evenly sampled morph points
```

This is **progressive disclosure**. The agent always sees only the skill's name and description. `SKILL.md` loads when the skill triggers. References, templates and scripts load only for the technique actually being used, which keeps the agent's context small and focused.

## Baseline

- SwiftUI, iOS 26+, Xcode 26+, Swift 6 strict concurrency.
- APIs newer than iOS 26 (for example iOS 27's `.crossFade` navigation transition and `reorderable()`) are called out with the OS and the Xcode SDK they need, and are kept out of templates so the templates build on Xcode 26.
- UIKit appears only where SwiftUI has no equivalent (a chrome-less looping `AVPlayerLayer`).

## Adding a skill

1. Copy `_template/` to `ios-<area>/` and set `name` to the folder name.
2. Write the `description` as a trigger, in about 300–400 characters: what it does, then when to use it. It is the only text the agent sees before deciding to load the skill, and every installed skill's description sits in every session's context. Avoid `: ` inside it (YAML), and don't claim requests another skill already owns.
3. Keep `SKILL.md` to workflow, decisions, defaults and rules. Put depth in `references/`, runnable code in `templates/`, and repeatable mechanical work in `scripts/`.
4. Every skill covers accessibility and performance.
5. Run `./install.sh` again. New skills are linked automatically.
6. Third-party skills keep their upstream names (no `ios-` prefix) and are listed in `vendor.sh` and `THIRD_PARTY.md`.

Before relying on a new template, build it once in a scratch iOS app target and open its preview.

## Checks

```bash
python3 -m unittest discover -s tests -v                               # ~10 s: frontmatter, shell syntax, every script's --help,
                                                                       # review loop, orchestrator, scaffold + audit, headless, time guard
swift test --package-path ios-headless-cli/templates/AppCore           # headless template journeys
```

CI (`.github/workflows/ci.yml`) runs both on a macOS runner for every push to `main` and every pull request.

## License

MIT for everything except the four third-party skills, which keep their own MIT licenses ([LICENSE](LICENSE), [THIRD_PARTY.md](THIRD_PARTY.md)). `ios-headless-cli` is an independent take on an approach Shopify described; it is not affiliated with Shopify (credit in [THIRD_PARTY.md](THIRD_PARTY.md)).
