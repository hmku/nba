# Handoff 2026-12-28 - weekly audit (scheduled, unattended, no Yahoo)

Note: `docs/research/weekly_audit_2026-12-28.md`.

## Done
- **T-021 fixed (inseason-0.3.4):** `inseason stream|opportunity --started <teams>`; a pair with either player on a started team moves to tomorrow (#174).
  A pickup with no day left this week gets `no_stint`, never recommended. Quant-reviewed: 2 major findings, both fixed; the fixes were not re-reviewed.
- **T-034 built, not adopted:** `SimParams.healthy_start` (default off). Near-term availability is right with it, but matchup / category Brier did not
  improve on weeks 1-9 and weekly games become too narrow. Not sent to quant-reviewer (off by default); do that before switching it on.
- Default sim output unchanged: 4 week-start sims (10k) match the saved audit predictions exactly. So no rebuild, no re-sim, odds stand.
- `weekly_audit.py` runs its sims in parallel (235 s -> 110 s, same numbers). Three mypy errors fixed (10 -> 7 on all of `src/fantasy`).
- New tasks T-041 (P2), T-042 (P3). T-028, T-034, T-037, T-039 updated.

## Next session
- **Tip-off runs: pass `--started`** (daily-routine section 6, step 8). After noon ET the tools warn when it is missing.
- Unverified: whether Yahoo refuses an add/drop when only one of the two games has started. Log it if a run sees it.

## For the user
- Nothing needs a decision from this audit. T-040 (`week_only` and category gains) is still open in USER_TODO.

## Context updated (mistakes)
- daily-routine section 6 (tool now handles started games; T-042 instead of "queued task"), season-sim skill (known bias), weekly-audit skill (run parts in
  parallel), sim_calibration.md section 10, STATUS.

## Tests
pytest (4 parallel groups), ruff, CI mypy green. vulture clean. Web unchanged. code-review / simplify skills not run (week's code read by hand).
