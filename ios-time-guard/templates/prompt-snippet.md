## Time budget ({{BUDGET}})

Your budget for this workstream is **{{BUDGET}}**. A time guard watches your tool calls and will tell you when you re-read files, repeat an error, wait on slow builds or stop making progress. When it speaks, change your next action.

1. First command, before anything else:
   `python3 {{TIMEGUARD}} start --agent {{AGENT}} --task "{{TASK}}" --budget {{BUDGET}} --run {{RUN}} --phase recon --phase-budget {{RECON}}`
2. Move through phases: `python3 {{TIMEGUARD}} phase implement --budget {{IMPLEMENT}}`, then `phase verify --budget {{VERIFY}}`, then `phase review --budget {{REVIEW}}`.
3. When you look something up that you will need again, save it: `python3 {{TIMEGUARD}} note "<fact>"`. After a compaction, run `python3 {{TIMEGUARD}} notes` before reopening files.
4. Finishing on time: `python3 {{TIMEGUARD}} finish`.
5. Over budget or stuck: commit what works, run `python3 {{TIMEGUARD}} report`, fill in *Why it took longer* (reason codes with evidence), *What would have made it fast* and *State of the work*, then `python3 {{TIMEGUARD}} finish --status overrun` (or `--status blocked`) and stop. Don't push past the budget. The orchestrator will re-plan.
6. End your final message with `Time: <used>/<budget> (<status>)` and the report path if you wrote one.
