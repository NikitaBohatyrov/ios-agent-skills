Review loop {{LOOP}} of {{MAX_LOOPS}} for **{{AREA}}** ({{TIER}} change).

## Scope
- Base: `{{BASE}}` (merge base `{{MERGE_BASE}}`). Diff only these files:
{{FILES}}
- Feature intent and acceptance criteria:
{{CRITERIA}}
- Focus for this area: {{FOCUS}}
- High-risk code in this change: {{HIGH_RISK}}

## Verify these fixes from the previous loop
{{VERIFY_IDS}}
(For each id: read the current code at the location and report `fixed` or `still-open`. The details are in {{PREVIOUS_LOOP_MD}}.)

## Don't report
- Anything a linter or formatter catches (the gate already passed).
- Findings already marked wontfix or invalid: {{WAIVED}}.
- Work outside these files, except where it breaks because of these files.

## Output
Write the findings JSON to `{{OUTPUT}}` (format in your agent instructions). At most 12 findings. Reply with one line: counts by severity and the path.
