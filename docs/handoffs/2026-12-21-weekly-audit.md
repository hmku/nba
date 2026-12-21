# Handoff 2026-12-21 - weekly audit (scheduled, unattended, no Yahoo)

Note: `docs/research/weekly_audit_2026-12-21.md`.

## Done
- **season-sim-0.11.0** (T-033): in-season projection error shrinks with games played (per stat, fitted out of sample on 2024-26), mean-neutral factors in season.
  Quant-reviewed twice (approve with fixes; all fixes applied, plus the 0-games-mid-season rule from the second review).
- Odds, same inputs: 96.6 / 23.2 % -> **98.0 +- 0.1 / 24.8 +- 0.4 %** playoffs / title (simulated, `sim-20261221154532-0aee8d`, saved to prod; latest post-draft run).
  Week 9 vs Yeet 6.04 exp cats (season sim). Lineup plan not re-run: it uses only the schedule, not the sim engine.
- **T-025 league offset built, not adopted**: `fantasy data update-projections --league-offset`; default off and bit-identical to the committed file.
  Reviewer: rostered PTS worse in all 3 backtests (~2.7 SE pooled).
- Projections not rebuilt (default projection output unchanged).
- New tasks T-037 (P1), T-038 (P3), T-039 (P2). T-033 done.

## Next session
- Week 8 standings not banked: Muse's 12-21 snapshot named "Ed's Team" and was rejected. Run `fantasy league standings --write` once a clean snapshot exists; until then the sim re-plays week 8 (we lost 4-5; the sim gives 0.49), slightly optimistic.
- Verdict SEs on adds/drops are narrower under 0.11.0; more moves can clear 2 SE. Watch the daily runs for a jump in recommended moves.
- Dashboard not checked visually (run is the latest `season_sim` in Supabase with a "post-draft" label).

## Context updated (mistakes of this run)
- sim_calibration.md §9 (+ second-review caveats), season_simulator.md, inseason_updates.md §2c, in-season-ops / league-loop skill versions, ARCHITECTURE.md, STATUS.md.
- No process mistakes found this week; the review loop caught a mean-inflation artifact that would have favoured low-game pickups (documented in §9).

## Tests
pytest, ruff, CI mypy green. mypy on all of src/fantasy: 10 errors in 3 files (unchanged). vulture: clean. Web unchanged.
Not run: code-review/simplify skills (week's code read by hand: ~50 lines, no bugs).
