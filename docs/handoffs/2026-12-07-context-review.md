# Handoff 2026-12-07 - weekly context review (scheduled, unattended, repo only)

Quiet week: 30 commits, all daily/tip-off runs plus last week's review; no code, model or skill-version change.

## Fixed
- `docs/STATUS.md`: latest sim → `sim-20261206122703-4e8831` (89.9 ± 0.3 % / 24.6 ± 0.4 %, exp. rank 3.15);
  priority 2: week 7 up 8-1 with 7.60 ± 0.004 exp. cats (12-06), schedule refetch 12-03 (T-032 root cause 1), Leonard
  cleared for contact, ratio-bench suggestion pending the user's OK; weekly audit now 3 failed runs.
- `docs/USER_TODO.md`: weekly-audit item now lists the 11-30 run too.

## Scheduled-task finding (not edited; needs the user)
- **`fantasy-weekly-audit` failed a third time (11-30)**: status `stopped`, last activity ~49 min after start (same
  pattern as 11-16/11-23), no audit note, handoff or commit. Last real audit 11-09. T-026 (re-audit ~week 8) is due
  and nobody runs it. Today's 09:30 run will likely stop the same way unless the permission prompt is answered.
- Crons match the context (07:00, 18:30, 20:45, Sat/Sun 14:30, Mon 05:30, Mon 09:30 ET); prompts name a skill/section only.

## Proposed (needs the user)
1. Still open from 11-30: stream execute bar (3 seeds × 8,000) as a rule; capture-script variant in `scripts/yahoo/`;
   daily-log length (this week 27-39 lines vs ≤ 25 — 12-05/06 at 38-39 because each tip-off check appends ~7 lines);
   weak `model_gap` (Grayson Allen) for the rival-moves review.
2. Older: `week-review-0.1.0` not bumped after 9ab8e19; 3 stale worktrees in `.claude/worktrees/` (was 4); USER_TODO
   "CI mypy scope".

## Checked and fine
- `tests/test_doc_commands.py` green (26); versions quoted as current match code (season-sim-0.9.0, lineup-0.4.1,
  inseason-0.3.2, opportunity-0.1.1, minutes-0.2.0, advice-0.3.0, recommend-0.2.0, valuation-0.3.0); older version
  strings in the context are historical mentions.
- All file paths in CLAUDE.md / skills / agents / runbooks / STATUS / USER_TODO exist.
- This week's lesson reached the skill: schedule check vs ESPN every run (daily-routine §2, learned 12-03).
- Ratio bench handled as the skill says (suggestion only, not applied; user told via Inbox card).
- Autonomy wording consistent across CLAUDE.md, in-season-ops, daily-routine and task prompts. No USER_TODO newly done.

## Tests
`pytest -q` pass, `ruff check src tests` clean, CI mypy clean (46 files).
