# Handoff 2026-11-30 - weekly context review (scheduled, unattended, repo only)

## Fixed
- `.claude/skills/daily-routine/SKILL.md` (lessons that were only in daily logs, plus stale text):
  - §1.1: the import normalises team codes (BKN/PHX/CHA → BRK/PHO/CHO), so a sha256 of text rebuilt from an imported
    capture needs them mapped back (log 11-25 late).
  - §1.2: dropped "runs so far used the top 50" (every run this week used 150); Yahoo can return a duplicate FA row —
    dedupe by Yahoo id (log 11-29 18:30).
  - §4: `advise post` headline ≤ 120 chars (`MAX_HEADLINE_CHARS`, `ops/advice.py`; log 11-26).
  - §6 table, late window: exit with one log line when none of my players is in a game tipping ≥ 21:00 (what the
    11-28 and 11-29 late runs did; nothing can change because earlier games are locked).
  - §6.8: removed the pre-autonomy "before asking"; "task filed" → T-021.
- `docs/STATUS.md`: latest sim → `sim-20261129122705-83bd32` (90.5 / 24.6 %, exp. rank 3.1); priority 2 roster state as
  of 11-29 (Wiggins claim won, Leonard override 18 games, week 5 5-4, week 6 6-2-1 into Sunday); weekly audit not running.
- `docs/USER_TODO.md`: new item "Weekly audit task is not actually running".

## Scheduled-task finding (not edited; needs the user)
- **`fantasy-weekly-audit` has not done any work since 11-09.** Runs 11-16 and 11-23 are listed "succeeded" but their
  transcripts end after 6-7 turns with "Request interrupted by user for tool use" at the first Bash/Read call, ~48 min
  after start. No `docs/research/weekly_audit_*.md`, no handoff, no commit either week. Probable cause (my reading, not
  confirmed): an unanswered permission prompt — `.claude/settings.json` allows only `fantasy:*` and `python -m pytest:*`.
  Today's 09:32 run will likely stop the same way. Consequences: the 11-22 stream-replication note, the rival-moves
  review and T-026 were never picked up; daily log 11-23 assumed the audit would take them.
- Crons match the context (07:00, 18:30, 20:45, Sat/Sun 14:30, Mon 05:30, Mon 09:30 ET); prompts name a skill/section only.

## Proposed (needs the user or the weekly audit)
1. **Stream execute bar** (open since 11-23): require 3 seeds × 8,000 before executing a stream `recommend`. The 11-27
   Wiggins claim already followed it voluntarily; making it a rule changes the autonomy execute rule → not applied.
2. **Capture scripts still run as inline copies** (11-25: copy failed to parse the week selector, week set by hand;
   11-23/25: a mistyped Yahoo id caught only by the sha256 check). Ship a short browser-sized variant in
   `scripts/yahoo/` or tell agents to stop improvising — decision needed.
3. **Daily log length**: every day this week 33-39 lines vs the skill's ≤ 25 (morning section alone ~20). Raise the
   limit or move tip-off checks to their own file.
4. **Weak `model_gap`** (Grayson Allen, +0.85 ± 0.34 pp P(playoffs), single seed, 11-29): no task filed; the audit's
   rival-moves review is the place for it — once it runs.
5. Still open from earlier reviews: `week-review-0.1.0` not bumped after 9ab8e19; decision-log `agrees_with_model`
   wrong before 11-23; 4 stale worktrees in `.claude/worktrees/` (was 6); USER_TODO "CI mypy scope".

## Checked and fine
- `tests/test_doc_commands.py` green (26); versions quoted in skills/STATUS match the code (season-sim-0.9.0,
  lineup-0.4.1, inseason-0.3.2, opportunity-0.1.1, minutes-0.2.0, advice-0.3.0, recommend-0.2.0, valuation-0.3.0).
  No code or model change this week (only daily/tip-off commits).
- This week's lessons that did reach the skill: `--current-slots` takes a path (11-24), `why_now.changed[].kind`
  values (11-25), add/claim page `scroll_to` + "Pending Transactions" verification + waiver players missing from the
  stream shortlist (11-27).
- CLAUDE.md, in-season-ops and the task prompts agree on autonomy (adds/drops/claims no approval; trades ask).
- USER_TODO: no item newly done.

## Tests
`pytest -q` pass, `ruff check src tests` clean, CI mypy clean.
