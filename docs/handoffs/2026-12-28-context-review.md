# Handoff 2026-12-28 - weekly context review (scheduled, unattended, repo only)

Normal week: every daily and tip-off run fired. Changes: season-sim-0.11.0 and lineup-0.4.2 (both 12-21), two new checks before a
`week_only` move (12-22 pooled seeds, 12-27 market projections). Moves: −Queen, +Toppin −Grimes, Collins to IL.

## Fixed
- `docs/STATUS.md`: latest sim → `sim-20261227122502-9254c2` (98.5 ± 0.1 / 24.5 ± 0.4 %, simulated); priority 2 rewritten to the current
  roster, moves, results and standings gap (it was still headed 11-29); lineup-0.4.2; T-040.
- `lineup-0.4.1` → `0.4.2`: `in-season-ops`, `league-loop`, `docs/ARCHITECTURE.md`.
- `league-loop`: the private-intel migration was still "pending"; it was applied 2026-10-20.
- `season-sim`: odds from 0.10.0 and 0.11.0 are not comparable; rosters after moves come from `fantasy league sync --write`, not a PLANNED converter.
- `daily-routine`: read the `rejected` reasons for standings; look for Muse lineup swaps every run, not only after a gap; Inbox posts cite the
  `advice_id`, not the `adv-…` run id (12-24); the stream line points at the `week_only` confirmation; opportunity runtime.
- `docs/USER_TODO.md`: Muse's 12-27 lineup swap added to the open Muse item.

## Scheduled tasks (not edited)
Crons match the context (07:00, 18:30, 20:45, Sat/Sun 14:30, Mon 05:30, Mon 09:30 ET), all enabled; prompts name a skill/section only.

## Proposed (needs the user / another session)
1. **Standings: read them ourselves.** `fantasy league standings` accepts only Muse snapshots. The one covering week 8 (12-28 02:24Z) is garbled
   (Haagen Daz 24-48 after 36-27 a week earlier; 442 wins v 422 losses), so weeks 8 and 9 stay unbanked and the sim re-plays them. Fix: a browser
   capture of Yahoo's standings page through the same validation. No task exists yet.
2. **Weekday afternoon games have no tip-off check.** The 14:30 window runs Sat/Sun only; on Fri 12-25 (first tip 12:00 ET) only the 07:00 run came before it.
   MLK Day, Mon 2027-01-18, usually has afternoon tips (our schedule file has no times: check). Fix: a one-off 14:30 run that day (user: scheduled task).
3. **`week_only` conditions:** agents added two checks on top of the user's 12-20 rule (pooled seeds; not < −2 SE on market projections). Both only make
   us act less often; CLAUDE.md and `policy.py` don't mention them. Also CLAUDE.md says "week gain" while the tool tests ΔP(win): that is T-040 (USER_TODO).
4. **Traded-player team bug** (12-17): still no task in `fantasy task list`, though daily-routine calls the fix "queued".
5. **Capture scripts:** the runs logged a condensed copy of the scripts on 12-22..12-25; check that variant into `scripts/yahoo/`.
6. Still open: untracked `data/raw/espn/news/*.provenance.json` (`.gitignore` says committed; the daily run's path list omits them); stream execute
   bar as a rule; daily-log length (4-6 KB v ≤ 25 lines); 3 worktrees in `.claude/worktrees/`; USER_TODO "CI mypy scope"; Muse lineup fallback.

## Checked and fine
- `tests/test_doc_commands.py` green; other version strings match the constants or are historical "since" notes. Paths in the context exist
  (`dashboard.md` and the PWA manifest path are relative to `web/`).
- `week_only` autonomy wording agrees across CLAUDE.md, policy.py, daily-routine, in-season-ops and league-loop (except item 3).

## Tests
`python -m pytest -q` pass, `ruff check src tests` clean, CI mypy clean (48 files).
