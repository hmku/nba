# Weekly audit 2026-12-14 (weeks 1-7, games 10-20..12-13)

**Season sim fixed: it now starts from the real standings, and P(playoffs) is 96.4 ± 0.2 % (was 89.1 %), P(title) 23.1 ± 0.4 % (was 21.8 %; a second seed gives 22.6 %, so a small change at most)** (simulated;
run `sim-20261214152833-ee474e`, 12,000 sims). Same inputs, new model; market projections give 96.5 / 23.0.
Projections are fine for rostered players; the sim is too cautious about favourites. We are on expectation: 6-1, 40-23 in categories.
Rivals' pickups beat the free-agent pool by 0.7 ± 0.4 z per game: not significant.

First audit since [11-09](bias_audit_2026-11-09.md) (four runs failed). Full output: `data/processed/audit/2026-12-13/report.md`.

## Standings after week 7 (Yahoo, via Muse; every matchup balances)
| # | Team | Cats W-L-T | P(playoffs) | P(title) |
|---|---|---|---|---|
| 1 | Ed's Extraordinary Team | 46-16-1 | 99 % | 23 % |
| 2 | **Harrison's Best Team** | 40-23-0 | 96 % | 23 % |
| 3 | Pledge Allegiance to the FLAGG | 37-26-0 | 83 % | 9 % |
| 4 | Haagen Daz Center | 36-27-0 | 92 % | 11 % |
| 5 | Waiver Warrior | 35-28-0 | 72 % | 13 % |
| 6 | Yeet | 33-29-1 | 59 % | 10 % |
| 7 | Andrew's Awesome Team | 33-30-0 | 27 % | 3 % |
| 8 | Christian's Bad Team | 30-32-1 | 49 % | 5 % |
| 9 | Joshua's Excellent Team | 24-37-2 | 10 % | 0 % |
| 10 | Justin's Groovy Team | 22-41-0 | 4 % | 0 % |
| 11 | Yes it’s a mess | 20-41-2 | 8 % | 1 % |
| 12 | Jeffrey's Great Team | 18-44-1 | 0 % | 0 % |

P columns: simulated, season-sim-0.10.0, 12,000 sims, SE ≤ 0.5 pp. Our box-score reconstruction agrees within 2 category wins for every team.

## Findings (fitted on this season)
| Finding | Number | Action |
|---|---|---|
| Preseason projections run high per game | PTS −1.15 ± 0.17, MIN −1.41 ± 0.25, FG% −1.6 ± 0.3 pp | none: on rostered players PTS is −0.16 ± 0.26. Only FG% is off there (−1.2 ± 0.3 pp), and it is common to all teams |
| Sim ignored real results and credited moves for past weeks | T-018 | **fixed** |
| Sim played too many games per team-week | −3.4 ± 0.4 (0.9.0) → −0.1 ± 0.4 | **fixed** (T-024) |
| Sim too cautious | favourites won 86 % vs 66 % predicted (± 5 pp, n = 42); category slope 1.27 ± 0.15; weekly variance of 3PM, AST, PTS, REB, BLK about 0.55-0.7 of the sim's | new task T-033 (P1). Likely cause (not tested): season-long projection error is still at its preseason size after 7 weeks |
| Healthy players miss too many games near term | not listed out: played 91 % vs 76 % simulated | new task T-034 |
| Minutes react slowly | extra share of a last-5 minutes gap that persists: 0.39 (weeks 1-3) → 0.11 ± 0.06 → 0.23 ± 0.09 (last two weeks) | T-027 lowered to P2: mostly absorbed |
| Unprojected players | 7.2 % of minutes; none missing from the in-season file | fixed on 11-09, holds |

Biggest minutes gains since preseason: Reed (DET) 13.5 → 25.2, Jenkins (DET) 20.2 → 31.2, Acuff (SAC) 26.8 → 37.0. Losses: Mathurin (NOP) 29.6 → 14.5,
Clifford (OKC) 26.4 → 11.3, Vučević (ORL) 26.4 → 12.4.

## Model changes: season-sim-0.9.0 → 0.10.0
1. Real category records banked, only the remaining weeks simulated. 2. Players listed out return by fitted hazards (how many games they have missed).
3. Net extra games fitted. Evidence, backtest and caveats: [season_simulator.md](season_simulator.md) "Banked results".
- Backtest, weeks 2-7: category Brier −0.0039 ± 0.0019, matchup Brier −0.0058 ± 0.0039 (better, not conclusive). Hazards and usage are in-sample.
- Review: the first version was **rejected** by the quant reviewer (one night of rest became weeks out); the second was approved after one more fix (mid-week availability).
  Still short: players who missed ≤ 2 games play 29 % of the next week in the sim vs 42 % actual (± 5 pp).
- Decisions: an add/drop now counts only for the weeks left, so effects on P(playoffs) shrink. Example, R. Williams for Queen: −1.9 ± 0.3 pp before,
  −0.4 ± 0.1 pp now; P(title) −2.9 ± 0.2 pp, unchanged (3 × 8,000 paired sims). Still a "no".

## Rival moves (132 rival pickups and swaps since 10-21; 18 in week 7)
| | weeks 1-3 | season | read |
|---|---|---|---|
| Their adds − free-agent pool, z per game | +1.35 ± 0.60 | +0.68 ± 0.38 | fading |
| Their pick − our top-3 free agents, total value | −6.2 ± 1.8 | −2.5 ± 2.2 | no difference |
| Their pick − our stream tool's top 3 | +6.1 ± 2.4 | **+6.1 ± 2.4** | held: our stream list is a poor pickup list (T-028) |
| Moves vs category margin (12 teams, rank correlation) | −0.52 | +0.02 | activity doesn't pay |

- Windows overlap, so these SEs are too small. No signal (hot streak, teammate out, games that week, category fit) predicts a good add; |ρ| ≤ 0.11.
- Week 7 pickups that worked: Beringer (Christian), Hyland (Jeffrey), P.J. Washington (Yeet), Henderson (FLAGG), 2-5 games each. No single move is evidence.
- Waiver Warrior made 38 moves and Haagen Daz none; they are 35-28 and 36-27.

## Code review (week's changes: untagged-IL rule, `still_out` overlay)
Read by hand (about 40 lines; the code-review and simplify skills were not run). No bugs. ruff clean, CI mypy clean, mypy on all of `src/fantasy` 10 errors in 3 files. vulture is not
installed. Audit scripts: week-start sims now bank earlier weeks; `sim_moves.py` scores only the weeks left.

## Open
- Leonard: the model gives him 23 % of the remaining games; reports say 2-3 weeks from 12-09. A news return date should feed availability (new task T-035).
- Playoff rounds are not banked; the sim warns from Mar 8 (new task T-036).

Next audit: [2026-12-21](weekly_audit_2026-12-21.md).
