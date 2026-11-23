---
name: ios-skill-name
description: What the skill does, in one sentence, then when to use it. Name the user phrases and situations that should trigger it, including ones that don't use the obvious keyword ("...even if they never say X"). This text is always in the agent's context and is the only thing that decides whether the skill loads, so make it specific.
---

# Skill title (SwiftUI, iOS 26+)

**One-line principle that captures how to think about this area.**

One short paragraph: what problem this skill solves, and what "good" looks like.

## Workflow

1. **Read the project first.** Name what to look for: deployment target, existing helpers or tokens, conventions, design-system docs.
2. **Decide** using the table below. Read only the references you need.
3. **Build**, following the rules.
4. **Verify** with `references/quality-checklist.md`.
5. **Report** (see Output).

## Pick by the job

| Job | Approach | Primary APIs | Reference | Template |
|---|---|---|---|---|
| ... | ... | ... | `references/....md` | `templates/....swift` |

## Defaults

The values or choices to use when the project doesn't define its own.

## Rules

Numbered rules. Each one says **why**, so the agent can handle cases the rule didn't foresee.

## Output

What to tell the user when finished: decisions, files touched, accessibility behaviour, how to verify.

<!--
Conventions for skills in this folder (delete this comment in a real skill):
- Folder name == `name` in the frontmatter: lowercase, hyphenated, prefixed `ios-`.
- SKILL.md stays under ~300 lines. Detail goes in references/ (one file per topic, self-contained).
- templates/: Swift files that compile on their own (plus any shared tokens file they declare),
  each with a #Preview using @Previewable state so it runs in the canvas.
- scripts/: deterministic helpers (standard library only) for work the agent would otherwise
  redo by hand every time.
- Baseline: SwiftUI, iOS 26+, Swift 6 strict concurrency. Mark newer APIs with the OS and the
  Xcode SDK they need.
- Every skill covers accessibility and performance explicitly.
-->
