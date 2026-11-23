# Wrap-up checklist

Run this once the last wave is merged and the integration review loop has stopped. Under a deadline, start it at the freeze plus about 10 % of the time box. Work top to bottom, and end each step with a commit.

## 1. Requirements

- [ ] Re-read `feature.md` line by line. Tick every AC in `summary.md` with evidence: a journey or test name, a scenario, or a screenshot.
- [ ] If something explicit is missing and takes under 10 minutes, do it now. Otherwise list it under known limitations, with the AC id.
- [ ] Every new screen is reachable through real navigation, not only through `-screen` or `app-cli`.

## 2. Code health

- [ ] A clean build passes with no warnings from our code (`scripts/build.sh clean`, or the project's build command).
- [ ] The full test suite is green, including simulator tests skipped during the loops.
- [ ] `gate.py` passes, and `findings.py summary` lists no open blocker or major.
- [ ] No leftover `print(` debugging, context-free `TODO`s, commented-out code, force unwraps on outside data, or hard-coded secrets. Mocks and DebugLaunch stay under `#if DEBUG`.

## 3. Product check

- [ ] Launch normally (no flags) on small and large iPhones: `scripts/shots.sh final`. Look at the first screen and one deep screen.
- [ ] Icon-only buttons have VoiceOver labels, and the largest Dynamic Type size doesn't break the main screen.
- [ ] Dark mode and RTL pseudo-language, if the feature ships to them (`l10n_matrix.sh`).

## 4. Describe the change

- **Team repo, a PR:** what changed and why, a link to the brief/ticket, the AC checklist with evidence, screenshots (before/after), how to test, `findings.py summary` (open minors, waived findings), known limitations and follow-ups, and the feature flags involved.
- **Standalone deliverable** (prototype, demo, assignment): a README from `templates/deliverable-readme.md`, with how to run it, what's implemented, architecture, decisions and trade-offs, testing, known limitations, next steps, and 2–4 screenshots in `docs/screenshots/`.

## 5. Git

- [ ] `git status` is clean. Agent tooling is committed only where intended (team mode: config and agents yes; `.agents/runs/` never).
- [ ] The log reads like a story (`feat:`/`fix:`/`test:`/`docs:`), with no "wip" at the tip. Squash agent noise only if the team prefers.
- [ ] Building from a fresh clone works (`git clone . /tmp/check && open /tmp/check/*.xcodeproj`), to catch files that exist only locally.
- [ ] Don't push or open the PR unless the user asked.

## 6. Learn

- [ ] `timeguard.py digest --run <run> --write`, then curate `.agents/learnings.md`.
- [ ] `orchestrate.py cleanup <run> --branches`.
