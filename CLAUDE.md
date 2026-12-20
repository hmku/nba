# Fantasy Basketball Agent — project instructions

Autonomous management of the user's Yahoo fantasy basketball team (league 44495, "Thomas's Tip-Top
League", 2026-27, 12-team H2H 9-cat, user drafts #1 with third-round reversal). The user is a
quant (strong Python/ML) who knows little basketball: explain basketball context briefly; be
rigorous about statistics.

**Division of labour:** deterministic Python (`fantasy` CLI) does all quantitative work; agents
orchestrate, investigate, decide within policy, drive Yahoo in the browser, verify, and record.
Never re-derive valuations in your head — run the tools and interpret their JSON.

## Start of every session (mandatory)
The SessionStart hook prints `fantasy status` and the newest handoffs. Use the `handoff` skill at the
start/end of each session and the `agent-run` skill for any run/lock/txn work.
1. Read `docs/STATUS.md` (current state + next priorities), `docs/USER_TODO.md` (actions only the user can do — add to it, don't ask in chat only) and the newest notes in `docs/handoffs/`.
2. `pip install -e ".[dev]"` if `fantasy` is not on PATH; then `fantasy status` (runs, locks, approvals,
   transactions needing reconciliation, data freshness, active draft).
3. `fantasy task list` → claim what you work on: `fantasy task claim T-00N --owner <you>`.
4. For agent *operations* (anything touching Yahoo), start a run: `export FANTASY_RUN_ID=$(fantasy run start --agent <name> --task "..." --mode dry_run|live)`.

## End of every session (mandatory)
- Tests green = what CI runs (`.github/workflows/ci.yml`): `pytest`, `ruff check src tests` and `mypy src/fantasy/ops src/fantasy/db src/fantasy/data src/fantasy/league src/fantasy/cli.py src/fantasy/cli_common.py` (and `cd web && npm run build` if web changed). CI on main was red 2026-10-21..25 on a mypy error nobody ran locally; check `gh run list --limit 3` after pushing.
- Write a handoff: `docs/handoffs/YYYY-MM-DD-<topic>.md` (template in `.claude/skills/handoff/SKILL.md`).
- Update `docs/STATUS.md` if priorities/state changed; `fantasy task done|update`.
- **Always commit and push** (user requirement): commit only your paths, `git pull --rebase --autostash origin main && git push origin main`.

## Layout
See `docs/ARCHITECTURE.md`. Python package `src/fantasy/` (league, data, model, draft, valuesearch, sim, ops, db);
dashboard `web/` (Next.js → Vercel); DB schema `src/fantasy/db/schema.py` → `supabase/migrations/`.
Research notes: `docs/research/`. Runbooks: `docs/runbooks/`.
Skills (`.claude/skills/`): draft-prep, live-draft, yahoo-browser, projections-update, model-eval, season-sim,
agent-run, handoff, in-season-ops (capability map + approval policy),
context-review (weekly consistency sweep of this agentic context vs code; scheduled task `fantasy-context-review`),
weekly-audit (Mondays: model bias/calibration audit, rival-moves review, evidence-backed model fixes, code cleanup; scheduled task `fantasy-weekly-audit`),
league-loop (in-season Muse READ -> Claude THINK -> user APPROVE -> EXECUTE -> VERIFY loop; design in `docs/research/league_loop.md`). Subagents (`.claude/agents/`): quant-reviewer,
data-auditor, draft-shadow (all read-only).

## Key commands (all accept `--json`; prefer JSON when acting on output)
| Purpose | Command |
|---|---|
| Overview | `fantasy status` |
| League settings / verify | `fantasy settings show`, `fantasy settings verify <fields> --source browser` |
| Projections | `fantasy data build-projections`, `fantasy data top` |
| Valuation | `fantasy values build [--punt ft_pct]` |
| Draft | `fantasy draft init|board|pick|undo|recommend|watch|simulate|order|set-order|queue|prepare-pick|confirm-pick` (`recommend` default = value search + sim/mixed availability, recommend-0.2.0) |
| Season sim | `fantasy sim season|matchup|compare|draft-check|preseason|schedule` |
| Week retrospective | `fantasy review week [--week N] [--save]`, `fantasy review backlog` (every run, daily-routine 1.7) |
| Muse intel (read-only) | `fantasy intel latest|list|show [--rest]` |
| Ops ledger | `fantasy run ...`, `fantasy lock ...`, `fantasy approval ...`, `fantasy txn ...`, `fantasy task ...` (add `--rest` in cloud sessions) |

## Environments & data
- `FANTASY_DB_URL` unset → local SQLite `var/fantasy.db` (dev/tests). Production = Supabase Postgres
  (project `fantasy-nba`, ref `bdzpkdkhlzjzddkptjex`); set `FANTASY_DB_URL` to its pooler URL (secret, from the user).
  Dashboard reads Supabase; if you worked on SQLite, `fantasy publish` copies rows up.
- Cloud sessions: the environment allowlist covers basketball-reference, nba.com (stats.nba.com times out),
  Yahoo public pages/API, ESPN, CBS, Rotowire, FantasyPros, GitHub and package registries. Postgres is NOT
  reachable from cloud (HTTPS proxy only): publish with `fantasy publish --rest` (Supabase auth injected by a
  network secret); ledger commands take `--rest`. Yahoo *account* operations (league pages, draft room) require a
  **local** session with browser tools — whichever are available (the Claude desktop app's built-in browser, or
  Claude in Chrome via `claude --chrome`).
- Local Bash shells do NOT inherit `FANTASY_DB_URL`: run `set -a; source .env; set +a` first, or `fantasy` silently reads
  the empty local SQLite (2026-11-15: `review week` found 0 lineup plans and `review backlog` said every week needed review).
- Research agents: don't leave main red — run `python -m pytest -q` and `ruff check src tests` before pushing.

## Safety rules (non-negotiable)
- Mode `dry_run` is the default. Never touch Yahoo roster state outside a `live` run.
- Before any Yahoo write (draft pick, add/drop, lineup, trade): hold the right lock
  (`yahoo:roster` / `yahoo:browser` / `draft:<id>`), plan it in the txn ledger (idempotent), then verify the result
  independently on Yahoo and `fantasy txn mark <id> verified`.
- **Autonomy (user decision 2026-10-31):** adds, drops, add/drops and waiver claims need NO approval — don't ask or
  wait. **Trades still need the user's approval** (their chat "yes" or dashboard Approve click). Execute only what our tools recommend (a `helps` verdict / beats 2 SE, or since 2026-12-20 a `week_only` move: week gain > 2 SE, season ΔP(playoffs)/ΔP(title) both > −2 SE; never other ideas or speculative), in a
  `live` run, then tell the user in the dashboard **Inbox**: post the advice card as `done` (`requires_user_yes: false`,
  with `rationale`, `why_now`, numbers ± SE, verification) and a `fantasy intel post`. Still never: league chat/messages,
  Yahoo settings, money. Switch adds/drops back to approval-gated with `AUTONOMY_ON = False` in `src/fantasy/ops/policy.py`.
- A txn stuck in `submitted` is never retried blindly: re-read Yahoo state, then mark verified/failed.
- Never substitute a different player than the one decided on, and never take unrelated actions. If
  information changes (injury news), re-run the optimizer and record the new decision + rationale.
- Record observations, commands, model outputs, decisions (with `agrees_with_model`), browser actions and
  verifications with `fantasy run event|decision`. No secrets/cookies/tokens in logs, events or commits.
- League settings: defaults in `src/fantasy/league/settings.py` are the user's recollection; `fantasy settings verify`
  creates `data/manual/league_settings.json` once fields are confirmed on Yahoo.
- Rehearsals always use `fantasy draft init --draft-id mock-N --mock` and `export FANTASY_DRAFT_ID=mock-N`.
- Never run `fantasy approval decide` or `fantasy lock release --force` yourself — those are human actions.

## Evidence standard (user requirement)
- Every quantitative claim to the user must say where it comes from: **fitted** (data, method, sample, SE —
  link the research note), **literature/source** (cite it), or **prior/guess** (say so explicitly).
- Never present a prior as fact. New model parameters start as documented priors and get calibrated
  (`docs/research/`), with out-of-sample checks where possible.
- **Week outlook = expected categories won** (of 9, ± SE), not P(win the week), in chat, dashboard cards, intel posts and
  logs (user decision 2026-11-15). P(win)/P(playoffs)/P(title) for the season are unchanged.
- **Be concise and readable** (user requirement): anything the user reads (chat, dashboard cards, posts, logs) leads
  with the answer in one line, then at most a few short bullets; details go behind a link/"Details", not up front. No
  repeated text, no walls of prose, no boilerplate. On the dashboard: title ≤ 70 chars, verdict ≤ 2 short sentences,
  ≤ 3 key numbers (advice limits enforced by `fantasy advise post`).
- **Every recommended change** (add/drop, waiver claim, stream, trade, IL move, model/default change) carries a
  plain-language **justification** and a **"why now, not before"**: what we believed or decided earlier (e.g. at the
  draft) and why, and what changed since (new information, a model change with versions, more precise evidence,
  other teams' moves, schedule). If nothing changed, say so and explain why the earlier decision was a near-tie or
  wrong. Include costs the model doesn't capture (e.g. losing waiver priority). On the Inbox tab these are the advice
  fields `rationale` and `why_now`.

## Learn from mistakes (user requirement)
- When you find a bug, a wrong assumption or a process mistake (in code, data, a model, a dashboard view or how an agent
  worked), fix it AND update the agentic context that would have prevented it: the relevant skill
  (`.claude/skills/*/SKILL.md`), runbook, research note, docstring, test, or this file. Say in the handoff/daily log
  which context you updated, so the same mistake isn't repeated by the next session.

## Engineering conventions
- Python ≥3.11, typed, small modules; ingestion (`data/`) separate from modeling (`model/`).
- Percent categories are always computed from makes/attempts.
- Every model output is versioned (`model_runs`: model_version, git sha, params, input hashes).
- **After any model change is merged** (user requirement): rebuild projections, re-simulate the rest of the season and
  the rest of this week, and make sure the dashboard shows the new runs; report old → new odds (steps in the
  model-eval skill, §5).
- Tests use synthetic data (`tests/synthetic.py`) and temp SQLite; never hit the network in tests.
- Don't build infrastructure ahead of need; prefer native Claude Code features (skills, subagents, hooks).
