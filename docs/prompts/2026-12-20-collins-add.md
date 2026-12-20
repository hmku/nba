Add John Collins (DET, PF/C) to my Yahoo team in league 44495 before tonight's 20:00 ET tip (DET @ BOS), no drop, and start him at F tonight.

Context: Dashboard card `2026-12-20-collins-open-spot` is approved (I said yes; Muse relayed it 11:05 ET). Model: week 8 +0.45 ± 0.01 exp. cats (simulated), season odds within noise → `week_only`. Since 2026-12-20, week-only moves are auto-executed (CLAUDE.md, `policy.WEEK_ONLY_AUTONOMOUS`); `git pull` first.

Steps (agent-run + yahoo-browser + daily-routine §4 skills):
1. `git pull`; `set -a; source .env; set +a`; `fantasy status`.
2. Start a live run: `export FANTASY_RUN_ID=$(fantasy run start --agent local-collins --task "add John Collins to open F spot" --mode live)`; take the `yahoo:roster` and `yahoo:browser` locks.
3. Re-read Yahoo first: Collins is still a free agent (not on waivers), our open roster spot still exists (no new IL return), and the DET game hasn't started. If any of these fails, stop: card -> `expired` with the reason, and tell me.
4. Plan the txn (`fantasy txn plan add ...`, Yahoo id from today's capture or his Yahoo href, never from memory), add him on Yahoo, move him into the empty F slot for today (Sun 12-20). Don't touch any other player.
5. Verify with an independent re-read (roster page + transactions log): Collins on the roster and in F today. Then `fantasy txn mark <id> verified`.
6. Report: `fantasy advise status 2026-12-20-collins-open-spot done --note "<verification>"`, a `fantasy intel post` with `--details '{"advice_id":"2026-12-20-collins-open-spot"}'`, a line in `docs/daily/2026-12-20.md`; end the run, release the locks, commit and push.
7. Monday 12-21 lineup was set before Collins: re-run `fantasy lineup plan` for 12-21 and set it if it changed.
