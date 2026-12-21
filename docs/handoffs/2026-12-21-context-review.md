# Handoff 2026-12-21 - weekly context review (scheduled, unattended, repo only)

Normal week: daily + tip-off runs every day. Changes: season-sim-0.10.0 (weekly audit 12-14), inseason-0.3.3 (12-20),
`week_only` autonomy (user decision 2026-12-20), adds Collins + Grimes, Brunson to IL.

## Fixed
- `docs/STATUS.md`: latest sim → `sim-20261220234456-057fa8` (96.2 ± 0.2 % / 22.3 ± 0.4 %); priority 0 names the
  `week_only` autonomy (`policy.WEEK_ONLY_AUTONOMOUS`); priority 2: week 8 4-5 after day 6 (4.31 exp. cats), week 9 vs Yeet
  (5.67), the 12-20 adds, Brunson IL and his return needing an active drop, A. Wiggins in IL.
- `.claude/skills/league-loop/SKILL.md` §7: approval gates only named `helps`; now also `week_only` (pointer to CLAUDE.md / policy.py).

## Scheduled tasks (not edited)
- Crons match the context (07:00, 18:30, 20:45, Sat/Sun 14:30, Mon 05:30, Mon 09:30 ET); prompts name a skill/section only.
- `fantasy-weekly-audit` completed on 12-14 (USER_TODO already ticked); next run today 09:30.

## Proposed (needs the user / another session)
1. **Traded-player team bug** (12-17 log: in-season file keeps a traded player's old team until he plays for the new
   one; "task queued") has no task in `fantasy task list`. File it (this run makes no ledger writes).
2. For today's audit (from the 12-20 log): no-drop adds raise season exp. cat wins but lower P(title) on 2 of 3 seeds —
   possible artefact of the chain FA holding the spot; and whether Grimes-for-Wiggins `helps` comes from IL-return handling.
3. 12-20 matchup capture used a shortened copy of the capture script with `week` set by hand: again argues for a
   checked-in capture-script variant in `scripts/yahoo/` (open since earlier reviews).
4. Still open from 12-14: untracked `data/raw/espn/news/*.provenance.json` (now 53) vs `.gitignore` "Provenance is
   committed"; stream execute bar as a rule; daily-log length; `week-review-0.1.0` bump; 3 stale worktrees in
   `.claude/worktrees/`; USER_TODO "CI mypy scope"; Muse lineup fallback.

## Checked and fine
- `tests/test_doc_commands.py` green; version strings in skills/STATUS/ARCHITECTURE match the constants (older ones are
  historical "since" notes).
- `week_only` rule consistent across CLAUDE.md, policy.py, daily-routine, in-season-ops (league-loop fixed above).
- Week's lessons are in daily-routine: add overwrites future lineups (12-20), #845 blocks adds, stream drops must free a spot.

## Tests
`pytest -q` pass, `ruff check src tests` clean, CI mypy clean (48 files).
