# Handoff 2026-12-14 - weekly audit (scheduled, unattended, no Yahoo)

Note: `docs/research/weekly_audit_2026-12-14.md`. First audit that finished since 11-09.

## Done
- **season-sim-0.10.0** (T-018, T-024): real category records banked, only the remaining weeks simulated; players listed out return by fitted
  hazards; net extra games fitted (0.22). Quant-reviewed twice (first version rejected, second approved).
- Odds, same inputs: 89.1 / 21.8 % -> **96.4 +- 0.2 / 23.1 +- 0.4 %** playoffs / title (simulated, `sim-20261214152833-ee474e`, live on the dashboard).
- New: `fantasy league standings [--write]`, `data/manual/league_standings_2026-27.json`, `scripts/sim_calibration/`.
- Projections not rebuilt (no projection code changed; this morning's build already has Sunday's games). Lineup plan not re-run: it doesn't use the season sim.

## Next session
- **Mondays: `fantasy league standings --write` before any sim or `inseason` tool** (added to daily-routine step 7). Commit the JSON.
- Old verdict numbers (0.9.0) are not comparable: effects on P(playoffs) are now smaller because only the remaining weeks count.
- T-033 (P1) is the best next model fix; then T-034, T-035. T-036 must be done before 2027-03-08.

## Context updated (mistakes of this run)
- model-eval: check simulated vs actual by subgroup after any window/status change; the published scenario label must start with "post-draft"
  (the first published run was invisible on the dashboard: `sim-20261214152520-5f553a`, harmless duplicate).
- season-sim, daily-routine, in-season-ops, league-loop skills; season_simulator.md; League page footnote.

## For the user (no action needed today)
- Muse's standings reads are sometimes invented (4+ bad ones since 10-26); the import rejects them.

## Tests
pytest, ruff, CI mypy green; web tests 163 pass; web build not run locally (`next` not installed), left to CI. Not run: code-review/simplify skills, vulture.
Task and run state: production Supabase.
