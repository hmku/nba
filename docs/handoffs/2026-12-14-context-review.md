# Handoff 2026-12-14 - weekly context review (scheduled, unattended, repo only)

Week with a gap: no daily run on the mornings of 12-08, 12-09, 12-10 (12-09 recorded as `sign_in_required`); runs normal
since 12-11. No code, model or version change; the daily runs updated two skills (daily-routine, projections-update).

## Fixed
- `docs/STATUS.md`: latest sim → `sim-20261213122220-487178` (88.7 ± 0.3 % / 24.4 ± 0.4 %, exp. rank 3.27); priority 2:
  week 7 → week 8, Leonard timeline, missed runs, second schedule refetch, expired ratio bench; audit now 4 failed runs.
- `docs/USER_TODO.md`: two open items (Muse fallback, missed runs) sat under "Done" → moved to the top, the duplicate
  missed-run items merged; weekly-audit item lists the 12-07 run.
- `.claude/skills/daily-routine/SKILL.md`: matchup capture filenames mixed the ET date with UTC time (same bug §6 fixed for
  rosters on 12-13; `matchup_2026-12-10T0308Z.json` was really 12-11 UTC) → UTC date + time; the Muse note now cites the
  rule it breaks (`docs/integrations/muse.md`). `docs/runbooks/roster_sync.md`: same filename rule.
- `.claude/skills/yahoo-browser/SKILL.md`: players / my team / transactions / matchup pages are used daily, no longer "unverified".

## Scheduled tasks (not edited; needs the user)
- **`fantasy-weekly-audit` failed a fourth time (12-07)**: transcript = Skill, task list, first Bash call, then "interrupted
  for tool use" ~48 min after start. Probably an unanswered permission prompt (inferred, not confirmed). Today's 09:30
  run will likely stop the same way. Last real audit 11-09; T-026 (re-audit ~week 8) is due now.
- Crons match the context (07:00, 18:30, 20:45, Sat/Sun 14:30, Mon 05:30, Mon 09:30 ET); prompts name a skill/section only.

## Proposed (needs the user)
1. **Muse lineup fallback**: Muse reported two lineup swaps on Yahoo (12-08, overnight 12-09); `muse.md` forbids it.
   Document it as allowed, or tell Muse to stop (USER_TODO).
2. Untracked `data/raw/espn/news/*.provenance.json` pile up daily (45+; only 10-24 is tracked) although
   `.gitignore` says "Provenance is committed".
   Either commit them in daily-routine §5 or drop the un-ignore line.
3. Still open: stream execute bar (3 seeds × 8,000) as a rule; capture-script variant in `scripts/yahoo/`; daily-log length
   (28-40 lines vs ≤ 25; 12-12/13 at 39-40); `week-review-0.1.0` not bumped after 9ab8e19; 3 stale worktrees in
   `.claude/worktrees/`; USER_TODO "CI mypy scope".

## Checked and fine
- `tests/test_doc_commands.py` green; version constants in `src/fantasy` unchanged this week.
- File paths in CLAUDE.md / skills / agents / runbooks / integrations / STATUS / USER_TODO exist (`src/...` web paths are relative to `web/`).
- Lessons of the week are in the skills: set tomorrow in advance, later days get overwritten, Cup-week schedule refetch,
  JSON path of the week outlook, traded player's team.
- Autonomy wording consistent across CLAUDE.md, in-season-ops, daily-routine and the task prompts.

## Tests
`pytest -q` pass, `ruff check src tests` clean, CI mypy clean (46 files).
