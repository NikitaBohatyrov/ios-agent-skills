# Combine them: move + react + celebrate

Single techniques make motion. Combinations make a **moment**. The polished feeling of top apps rarely comes from one clever animation. It comes from three plain ones landing together, each with a clear role.

## Three layers

| Layer | Role | Typical techniques | Frequency |
|---|---|---|---|
| **React** | The thing you touched answers you, *now* | spring press or scale, symbol effect, haptic | every interaction |
| **Move** | The state change shows where things went | layout transition, matched geometry, zoom, keyframes | every state change |
| **Celebrate** | The app marks an achievement | particles, shader burst, character pose, success haptic | rare, earned |

Most interactions need React + Move. Add Celebrate only for milestones.

## Timing choreography

```
t = 0 ms        React: haptic + press spring + symbol effect start together on touch
t ≈ 0–50 ms     Move: the state change starts (same transaction or the next one)
t ≈ 60–70%      Celebrate: begins as the move lands (completion handler), never before
total           ≤ ~1 s for the whole moment; input never blocked
```

- **React is instant.** Delaying the reaction to "wait for the move" makes the app feel deaf.
- **Celebrate after the move lands.** Use `withAnimation(_:_:completion:)` on the move and trigger the celebration in the completion. It reads as cause → effect, and it can't drift out of sync the way a delay can.
- **One hero per moment.** If the confetti is the hero, the row move stays quiet (`Motion.layout`, no bounce), and the other way round.
- **Stagger groups, cap the total.** 20–40 ms per item, at most ~250 ms overall (`Motion.Stagger`).
- **One haptic per beat.** If the last task also triggers celebration, play `.success` instead of the per-row impact, not both.

## Worked example: completing the last task

1. **React:** the checkbox scales 1 → 0.82 → 1.12 → 1 (`phaseAnimator`), the checkmark draws on (`trim`), and a soft impact haptic fires.
2. **Move:** the row slides from *To do* to *Done* (`List` section move in `withAnimation(Motion.layout)`). The progress ring fills and its counter rolls (`numericText`).
3. **Celebrate:** if that was the last task, then in the completion of the move, confetti bursts from the ring, `.success` plays, and VoiceOver hears "All tasks done".
4. **Reduce Motion:** the checkmark appears, the row moves with `Motion.reduced`, and the ring fills without a burst. The haptic and announcement still happen.

This is `templates/Combined.swift`.

## Recipes

| Moment | React | Move | Celebrate |
|---|---|---|---|
| Add to cart | button spring + `.impact(.light)` | thumbnail flies to the cart (`FollowPath` or matched geometry), badge `numericText` | badge `.bounce` on the first item only |
| Send a message | send symbol `.replace` | bubble inserts with a custom transition from the input field | none |
| Onboarding complete | button spring | pages collapse into the home layout (zoom transition) | mascot waves (rig) + confetti |
| Pull to refresh done | `.refreshable` handles it | new rows stagger in | none |
| Error on submit | field shakes (keyframes: x offset ±8 pt, 3 cycles, 0.4 s) + `.error` haptic | inline message transitions in | none |
| Streak milestone | ring completes | counter rolls | flame Lottie or Rive + sparkle particles + `.success` |

## Smells

- Everything bounces → nothing feels important. Keep bounce for the hero.
- Celebration on every action → users stop seeing it and it slows them down.
- Motion that starts after a pause "for effect" → the app feels slow.
- Parallel motions with unrelated timings → visual noise. Share tokens so they feel like one system.
