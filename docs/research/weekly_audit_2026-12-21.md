# Weekly audit 2026-12-21 (weeks 1-8, games 10-20..12-20)

**The sim was too cautious; fixed in season-sim-0.11.0. With the same inputs P(playoffs) goes 96.6 → 98.0 ± 0.1 % and P(title) 23.2 → 24.8 ± 0.4 %**
(simulated, 12,000 sims; published run `sim-20261221154532-0aee8d`).
Projections still run high league-wide (FG% −1.1 ± 0.2 pp at week start), but rostered players are close (PTS −0.16 ± 0.25). A league-offset fix was built and **not adopted**.
We are on expectation: 6-2, 44-28 in categories, 6.0 matchup wins vs 6.28 expected. Rivals' pickups: no edge beyond noise.

Previous: [2026-12-14](weekly_audit_2026-12-14.md). Next: [2026-12-28](weekly_audit_2026-12-28.md). Full output: `data/processed/audit/2026-12-20/report.md`.

## Standings after week 8
Reconstructed from box scores × captured lineups. 8 of 48 matchups are Yahoo-final. Yahoo's week-8 standings did not import because Muse's snapshot named a team "Ed's Team".

| # | Team | W-L | Cats | P(playoffs) | P(title) |
|---|---|---|---|---|---|
| 1 | Ed's Extraordinary Team | 7-1 | 50-21-1 | 99 % | 22 % |
| 2 | **Harrison's Best Team** | 6-2 | 44-28-0 | 98 % | 25 % |
| 3 | Pledge Allegiance to the FLAGG | 7-1 | 43-29-0 | 82 % | 9 % |
| 4 | Haagen Daz Center | 5-3 | 41-31-0 | 97 % | 13 % |
| 5 | Waiver Warrior | 5-3 | 41-30-1 | 84 % | 16 % |
| 6 | Andrew's Awesome Team | 4-4 | 35-36-1 | 31 % | 1 % |
| 7 | Yeet | 4-4 | 35-37-0 | 50 % | 9 % |
| 8 | Christian's Bad Team | 3-5 | 33-38-1 | 29 % | 2 % |
| 9 | Joshua's Excellent Team | 2-6 | 32-40-0 | 21 % | 1 % |
| 10 | Justin's Groovy Team | 2-6 | 27-45-0 | 3 % | 0 % |
| 11 | Yes it's a mess | 2-6 | 27-45-0 | 6 % | 1 % |
| 12 | Jeffrey's Great Team | 1-7 | 22-50-0 | 0 % | 0 % |

The P columns come from season-sim-0.11.0. Caveat: the standings file ends at week 7, so the sim **re-plays week 8**. That gives us P(win) 0.49 for a week we lost 4-5, which slightly overstates our odds. The next `fantasy league standings --write` after Muse posts a clean snapshot fixes it.

## Findings (fitted on this season)
| Finding | Number | Action |
|---|---|---|
| Sim too cautious | favourites won 81 % vs 66 % predicted (± 6 pp, n = 48); category slope 1.22 ± 0.13; weekly var(z) 3PM 0.53, AST 0.61, PTS 0.60 | **fixed (T-033)**: 0.11.0, below |
| Week-start projections high league-wide | PTS −0.75 ± 0.09, MIN −1.16 ± 0.13, FG% −1.12 ± 0.19 pp per game; week 8 alone PTS −0.35, FG% −0.62 pp | league offset built, **not adopted (T-025)**, below |
| Rostered players | PTS −0.16 ± 0.25, MIN +0.51 ± 0.27, FG% −1.19 ± 0.29 pp | FG% is the only real miss; it is common to all teams |
| Weekly team FG% vs sim | mean z −0.43 ± 0.09 | same FG% miss; it largely cancels within a matchup |
| Under-projection exposed | with mean-neutral sim factors: mean z AST +0.46, TOV +0.54, 3PM +0.28 (± 0.08) | new task T-039 (likely minutes of ≥ 24 mpg players) |
| Healthy-player availability | current prior, healthy: +0.026 ± 0.015 | T-034 stays open |
| Minutes react slowly | FAs: 0.20 ± 0.05 of a last-5 minutes gap persists into the next 7 days (season pool) | T-027 stays P2 |

Minutes gainers: Reed (DET) 13.5 → 24.9, Jenkins (DET) 20.2 → 31.5, Walter (TOR) 22.2 → 31.4. Losers: C. Williams (MIN) 24.0 → 5.2, Mathurin (NOP) 29.6 → 14.5.

## Model change: season-sim-0.10.0 → 0.11.0 (T-033)
- **What:** in season, each player's season-level projection error shrinks with his games played, fitted per stat. Examples of the sd ratio at 20 games: 3PM 0.47, AST 0.56, STL 0.84, FG% 0.82. Season factors are now mean-neutral. Players with 0 games once the season is under way, population-prior rows and unknown ids keep the full error.
- **Evidence:** fitted **out of sample** on 2024-25 + 2025-26 (765 player-seasons, cluster bootstrap). Details: [sim_calibration.md §9](sim_calibration.md).
- **Backtest, weeks 1-8 (outcomes in sample):**
  - Matchup Brier 0.1786 → 0.1766 (−0.0020 ± 0.0015); category Brier 0.1930 → 0.1922 (−0.0008 ± 0.0006).
  - Slope 1.22 → 1.16; var(z) 3PM 0.53 → 0.87.
  - It does not make the sim worse and points the right way, but it is not significant.
- **Still under-confident:** even with zero projection error, var(z) is 0.79-0.84 for PTS, REB, BLK and FG%. The rest sits at team level (game noise, availability, lineup), new task T-037.
- **Review:** quant-reviewed twice. First verdict "approve with fixes": the lognormal mean inflation depended on games played and so favoured low-game pickups; one pooled k was dominated by FGA. Both were fixed. The second review found one more issue (0-game players mid-season), which is also fixed.
- **Odds, same inputs, seed 0:**

  | | 0.10.0 | 0.11.0 |
  |---|---|---|
  | P(playoffs) | 96.6 ± 0.2 % | **98.0 ± 0.1 %** |
  | P(title) | 23.2 % | **24.8 ± 0.4 %** |

  Week 9 vs Yeet: 6.04 expected categories won (from the season sim). The lineup plan doesn't use this engine, so it is unchanged.
- **Decisions:** verdicts on adds/drops get narrower SEs, so more moves can clear 2 SE. Effects on low-game pickups shrink.

## Built, not adopted: league-level stat offsets (T-025)
- **What:** `fantasy data update-projections --league-offset` (league-offset-0.1). It rescales the prior for FG%, FGA, REB and BLK by league-wide shrunk ratios (FG% 0.975, FGA 0.979, REB 0.984, BLK 0.947).
- **Where it helps:** this season's full population (PTS RMSE −0.056 ± 0.026; FG% bias −1.2 → −0.25 pp).
- **Why not adopted:** for ≥ 24 mpg players PTS gets worse in all three backtests (pooled ≈ +0.009 ± 0.003 RMSE, about 2.7 SE). It is worse even at actual minutes in 2025-26. The stat selection and τ are also in-sample.
- **Default:** off. The default build reproduces the committed file exactly.
- **What adoption would need:** see [inseason_updates.md §2c](inseason_updates.md).

## Rival moves (148 since 10-21; 16 in week 8)
| | weeks 1-3 | through wk 7 | through wk 8 | read |
|---|---|---|---|---|
| Their adds − free-agent pool, z per game | +1.35 ± 0.60 | +0.68 ± 0.38 | +0.45 ± 0.35 | gone |
| Their pick − our top-3 free agents, value | −6.2 ± 1.8 | −2.5 ± 2.2 | −1.7 ± 2.0 | no difference |
| Their pick − our stream tool's top 3 | +6.1 ± 2.4 | +6.1 ± 2.4 | **+7.2 ± 2.3** | holds: our stream list is a poor pickup list (T-028) |
| Moves vs category margin (rank correlation) | −0.52 | +0.02 | −0.02 | activity doesn't pay |

- Windows overlap, so these SEs are too small.
- No signal among their adds predicts success (hot streak, teammate out, games that week, category fit); |ρ| ≤ 0.11.
- Week 8: 7 bad, 3 good, 3 lucky. Ed (8 adds) streamed Wiggins, Merrill and Watson; none beat what he dropped.

## Code review (this week: stream-scan drop legality, inseason-0.3.3; `WEEK_ONLY_AUTONOMOUS` flag)
- Read by hand: `frees_spot` is correct, including more IL-eligible players than IL slots. No bugs.
- ruff clean; CI mypy clean. mypy on all of `src/fantasy`: 10 errors in 3 files, unchanged. vulture (now installed, min-confidence 80): nothing.
- The code-review and simplify skills were not run.

## Tasks
- Done: T-033.
- Updated: T-025 (built, not adopted).
- New:
  - T-037 (P1): team-level under-confidence.
  - T-038 (P3): preseason sim error about 20 % too wide.
  - T-039 (P2): AST/TOV/3PM under-projection.
