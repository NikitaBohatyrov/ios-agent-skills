# Plan: {{SLUG}}

Run `{{RUN}}`. The machine-readable version is `plan.json`. This file explains the shape for humans.

## Approach

<fill: the technical approach in 3-6 lines: layers touched, new types, reuse>

## Waves

```
wave 0  contract (protocols, models, fixtures)        ──┐
wave 1  stream A (screen)   stream B (screen)  ...    ◀─┘  parallel, disjoint files
wave 2  integration (wiring, navigation, deep links)
```

## Why this split

<fill: why these streams can run in parallel (disjoint files, contract landed first), and why not more or fewer agents>

## Risks

- <fill: risk -> mitigation (spike, extra review loop, human check)>
