# Weekly audit 2026-12-28 (weeks 1-9, games 10-20..12-27)

**No model default changed, so our odds stand: 98.1 ± 0.1 % playoffs, 21.5 ± 0.4 % title** (simulated, `sim-20261228123520-6df991`).
Projections still run high league-wide (PTS −0.71 ± 0.09 per game at week start) but not for rostered players (−0.10 ± 0.24).
We are on expectation: 7-2, 7.0 matchup wins vs 7.22 expected. Rivals' pickups show no edge over our own free-agent ranking; our stream list is still a poor pickup list.

Previous: [2026-12-21](weekly_audit_2026-12-21.md). Full output: `data/processed/audit/2026-12-27/report.md`.

## Standings after week 9
Category records are Yahoo's (our browser read). Matchup W-L is reconstructed: 9 of 54 matchups are Yahoo-final. P columns: season-sim-0.11.0, 10,000 sims, audit seed.

| # | Team | W-L | Cats | P(playoffs) | P(title) |
|---|---|---|---|---|---|
| 1 | Ed's Extraordinary Team | 8-1 | 54-25-2 | 99 % | 21 % |
| 2 | **Harrison's Best Team** | 7-2 | 50-31-0 | 98 % | 22 % |
| 3 | Haagen Daz Center | 6-3 | 49-32-0 | 99 % | 16 % |
| 4 | Pledge Allegiance to the FLAGG | 8-1 | 47-33-1 | 93 % | 9 % |
| 5 | Waiver Warrior | 6-3 | 47-34-0 | 92 % | 21 % |
| 6 | Yeet | 4-5 | 38-41-2 | 52 % | 7 % |
| 7 | Andrew's Awesome Team | 4-5 | 39-42-0 | 25 % | 1 % |
| 8 | Joshua's Excellent Team | 2-7 | 34-44-3 | 25 % | 1 % |
| 9 | Christian's Bad Team | 3-6 | 34-46-1 | 7 % | 1 % |
| 10 | Yes it's a mess | 3-6 | 33-46-2 | 8 % | 1 % |
| 11 | Jeffrey's Great Team | 1-8 | 29-51-1 | 1 % | 0 % |
| 12 | Justin's Groovy Team | 2-7 | 26-55-0 | 0 % | 0 % |

## Findings (fitted on this season)
| Finding | Number | Action |
|---|---|---|
| Healthy players miss too many near-term games in the sim | play their team's next game 92.8 % actual (SE < 2 pp) vs 73 % simulated (≥ 15 mpg) | fix built, **not adopted** (T-034), below |
| Sim under-confident | category slope 1.24 ± 0.14; favourites won 81 % vs 68 % predicted (± 5 pp, n = 54) | T-037; T-034 explains most of it |
| Weekly team totals above the sim | mean z AST +0.43 ± 0.09, TOV +0.51 ± 0.10, 3PM +0.26 ± 0.09 | T-039; a quarter to a half goes away with T-034's fix |
| Week-start projections high league-wide | PTS −0.71 ± 0.09, MIN −1.14 ± 0.13, FG% −1.11 ± 0.18 pp | T-025 stays built, not adopted |
| Rostered players | PTS −0.10 ± 0.24, MIN +0.67 ± 0.27, FG% −1.30 ± 0.28 pp | FG% is the only clear miss, common to all teams |
| Minutes react slowly | FAs: 0.18 ± 0.05 of a last-5 minutes gap persists into the next 7 days (season pool) | T-027 stays P2 |

The script lists 74 candidates ≥ 3 SE; most are the same league-wide projection level counted once per stat.

## Built, not adopted: healthy players start healthy (T-034)
- **Problem:** the sim spreads a player's missed games evenly over the season, so a healthy player is out tomorrow about 25 % of the time.
- **Evidence:** 2024-26 history (9,574 player-dates, SE clustered by player): 91 % play the next game, 78 % the 11th-15th, 71 % the 41st-60th. The sim says about 74-75 % throughout. 2026-27 agrees.
- **Fix:** `SimParams.healthy_start`: absences start after today; the season total is unchanged.
- **Backtest, weeks 1-9 (54 matchups, paired; negative = better).** `STREAM_USAGE` had to be refit from 0.22 to about 0.06, in sample:

  | | old | new | Δ ± SE |
  |---|---|---|---|
  | matchup Brier | 0.1694 | 0.1696 | +0.0002 ± 0.0067 |
  | category Brier | 0.1866 | 0.1882 | +0.0016 ± 0.0028 |
  | category slope | 1.24 | 1.05 | closer to 1 |
  | var(z) PTS / REB / AST | 0.73 / 0.73 / 0.79 | 1.03 / 1.00 / 0.99 | closer to 1 |
  | var(z) games per team-week | 1.08 | **2.04** | worse |

- **Why not adopted:** the rule set beforehand was "adopt only if the outcome scores don't worsen", and they are slightly worse (each under 1 SE: not shown to help, not shown to hurt). Weekly totals do improve (2-3 SE), but that check was added after seeing the Brier scores.
- **Decision impact is small:** our odds are the same either way (98.1 / 22.1 %); the largest title change for any team is −1.5 pp.
- **Next:** model the missing games variance (missed lineups, manager activity: a guess, untested; T-041), then re-test. Details: [sim_calibration.md §10](sim_calibration.md).

## Tool fix: moves after games have started (T-021, inseason-0.3.4)
- `fantasy inseason stream|opportunity --started UTA,POR`: a pair with either player on a started team is evaluated from tomorrow, because Yahoo refuses it today (error #174). Before, an evening scan credited the add with a finished game (10-31: Collier, +14 pp).
- The review also found that a pickup with no day left this week could be returned as `helps` on another player's simulation. It now gets `no_stint` and is never recommended.
- Unverified: whether Yahoo refuses the move when only one of the two games has started (our one logged refusal had both in progress).

## Rival moves (162 since 10-21; 14 in week 9)
| | weeks 1-3 | through wk 8 | through wk 9 | read |
|---|---|---|---|---|
| Their adds − free-agent pool, z per game | +1.35 ± 0.60 | +0.45 ± 0.35 | +0.55 ± 0.33 | not significant |
| Their pick − our top-3 free agents, value | −6.2 ± 1.8 | −1.7 ± 2.0 | −1.2 ± 2.0 | no difference |
| Their pick − our stream tool's top 3 | +6.1 ± 2.4 | +7.2 ± 2.3 | **+7.8 ± 2.4** | holds: T-028 |
| Moves vs category margin (rank correlation) | −0.52 | −0.02 | +0.02 | activity doesn't pay |

- Windows overlap, so these SEs are too small. The stream-tool gap is mostly weeks 2-7; weeks 8-9 alone are small (−1.7, +3.5).
- No signal among their adds predicts success (all |ρ| ≤ 0.10, n ≈ 140).
- Week 9 results: 4 good, 4 bad, 4 unlucky, 2 lucky. Best: Ed's +Reed for Mitchell and Waiver Warrior +Lopez for Harris. Lopez was in our top 3 by projection that day, not in the stream tool's: T-028 again.

## Code review
- Read by hand: lineup-0.4.2 (Out player only when no other legal lineup) and the browser standings capture. No bugs found.
- `weekly_audit.py` runs its sims in 5 processes: 235 s → 110 s with another job running; saved predictions identical.
- mypy on all of `src/fantasy`: 10 → 7 errors. ruff and vulture clean. The code-review and simplify skills were not run.

## Tasks
- Done: T-021.
- Updated: T-028, T-034, T-037, T-039.
- New: T-041 (weekly games variance), T-042 (traded player keeps his old team until his first game; 0 of 332 players affected today).
