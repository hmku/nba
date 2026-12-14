# Weekly audit through 2026-12-13 (weeks 1–7, games 2026-10-20..2026-12-13)

- **Projections (preseason, per game):** PTS -1.15 ± 0.17 (t -6.7), MIN -1.41 ± 0.25 (t -5.6), FG% -1.55 ± 0.25 (t -6.2) pp; week-start in-season PTS -0.81 ± 0.10 (t -8.1). Rostered players PTS -0.16 ± 0.26 (t -0.6). Sample: games 2026-10-20..2026-12-13: 369 games, 8,129 player-games, 495 players.
- **Simulator:** matchup Brier 0.157 vs 0.211 if calibrated (n=42); category slope +1.27 ± 0.15 (t +1.8) vs 1; streaming games gap -0.1/team-week (z -0.10 ± 0.11 (t -0.9)).
- **Me:** 6-1-0 (40-23-0 cats); 6.0 wins vs 5.60 expected.
- **Candidate fixes (|t| ≥ 3 or clear bug):** 75.

## Candidate fixes (top per area; full list in findings.json)
- **coverage**: `coverage.unprojected_minutes_share` +0.0722. → population prior for unprojected players (in-season file should cover everyone with minutes)
- **projection_bias**: `bias.weekstart.fgm` -0.348 ± 0.038 (t -9.2), `bias.weekstart.min` -1.23 ± 0.14 (t -8.5), `bias.preseason.espn.fgm` -0.595 ± 0.071 (t -8.4), `bias.weekstart.pts` -0.812 ± 0.1 (t -8.1) (+44 more). → league-level offset in the in-season update (shrunk toward the normal early-season drift); compare with the ESPN early-season benchmark first
- **sim_totals**: `simz.nostream.games.mean` +0.744 ± 0.1 (t +7.2), `simz.nostream.tov.mean` +0.663 ± 0.11 (t +6.1), `simz.stream.ast.var` +0.538 ± 0.084 (t -5.5), `simz.nostream.ast.var` +0.548 ± 0.085 (t -5.3) (+13 more). → streaming volume (games per team-week)
- **heterogeneity**: `het.team_excess.r_min` -0.273 ± 0.069 (t -4.0), `het.moved.r_pts` -1.92 ± 0.55 (t -3.5), `het.team_excess.r_pts` -0.164 ± 0.047 (t -3.5). → team minute budget (scale projected team mpg toward 240)
- **calibration**: `calib.match.fav_gap` +0.195 ± 0.053 (t +3.7), `team.spread_mean_t2` +2.41 ± 0.41 (t +3.5), `calib.match.brier_gap` -0.0539 ± 0.017 (t -3.1). → favourites win more (+: underconfident) or less (−: overconfident) than predicted
- **regression_to_mean**: `rtm.slope.fg3m` +0.896 ± 0.03 (t -3.4), `rtm.slope.blk` +0.834 ± 0.052 (t -3.2), `rtm.slope.ast` +0.914 ± 0.027 (t -3.2). → projections too extreme (shrink toward the mean)

## Week over week
_No previous findings.json found._

## Projection bias
Preseason projection `d295766` (draft-time default; ours = base.csv; ESPN component); in-season = file at each week-start commit; as-of state `fb9bd81`. games 2026-10-20..2026-12-13: 369 games, 8,129 player-games, 495 players. SEs clustered by player.
### 1. Per game played (actual − projected), preseason
| stat | proj/g | bias ± SE | % | t | minutes part | rate part | ours t | espn t |
|---|---|---|---|---|---|---|---|---|
| PTS | 12.26 | -1.15 ± 0.17 | -9% | -6.7 | -0.59 ± 0.11 | -0.56 ± 0.11 | -3.9 | -7.4 |
| REB | 4.58 | -0.37 ± 0.06 | -8% | -6.0 | -0.26 ± 0.05 | -0.11 ± 0.04 | -4.0 | -5.9 |
| AST | 2.82 | -0.20 ± 0.05 | -7% | -4.0 | -0.14 ± 0.03 | -0.07 ± 0.04 | -2.1 | -4.5 |
| STL | 0.85 | -0.05 ± 0.02 | -6% | -3.3 | -0.04 ± 0.01 | -0.01 ± 0.01 | -1.7 | -3.4 |
| BLK | 0.53 | -0.05 ± 0.01 | -10% | -4.2 | -0.03 ± 0.01 | -0.02 ± 0.01 | -2.5 | n/a |
| FG3M | 1.37 | -0.06 ± 0.03 | -4% | -2.0 | -0.08 ± 0.01 | +0.02 ± 0.02 | -1.2 | n/a |
| TOV | 1.45 | -0.05 ± 0.03 | -3% | -1.8 | -0.08 ± 0.01 | +0.03 ± 0.02 | -0.0 | -2.3 |
| FGM | 4.48 | -0.51 ± 0.06 | -11% | -7.9 | -0.22 ± 0.04 | -0.29 ± 0.04 | -5.1 | -8.4 |
| FGA | 9.45 | -0.82 ± 0.13 | -9% | -6.2 | -0.48 ± 0.09 | -0.34 ± 0.08 | -3.7 | -6.7 |
| FTM | 1.93 | -0.08 ± 0.04 | -4% | -1.9 | -0.08 ± 0.02 | +0.00 ± 0.04 | +0.3 | -2.8 |
| FTA | 2.46 | -0.08 ± 0.05 | -3% | -1.7 | -0.10 ± 0.02 | +0.02 ± 0.04 | +0.5 | -2.5 |
| MIN | 24.85 | -1.41 ± 0.25 | -6% | -5.6 |  |  | -3.4 | -5.7 |
| FG% | 0.474 | -1.55 ± 0.25 pp |  | -6.2 |  |  | -5.4 | -6.2 |
| FT% | 0.786 | -0.67 ± 0.40 pp |  | -1.7 |  |  | -1.2 | -2.1 |
### 1b. Week-start projection (what the daily routine used that week), pooled; per-week bias (W1 `4bb561a` projections_2026_27.csv, W2 `f36d3ef` projections_2026_27.inseason.csv, W3 `8e1d8ae` projections_2026_27.inseason.csv, W4 `c42d75c` projections_2026_27.inseason.csv, W5 `9101ce4` projections_2026_27.inseason.csv, W6 `27f633b` projections_2026_27.inseason.csv, W7 `334566b` projections_2026_27.inseason.csv)
| stat | pooled bias ± SE | t | W1 | W2 | W3 | W4 | W5 | W6 | W7 |
|---|---|---|---|---|---|---|---|---|---|
| PTS | -0.81 ± 0.10 | -8.0 | -1.70 | -1.10 | -1.12 | -0.42 | -0.45 | -0.65 | -0.59 |
| REB | -0.29 ± 0.04 | -7.8 | -0.43 | -0.33 | -0.36 | -0.31 | -0.24 | -0.18 | -0.25 |
| AST | -0.14 ± 0.03 | -4.9 | -0.41 | -0.13 | -0.19 | -0.06 | -0.06 | -0.07 | -0.14 |
| STL | -0.05 ± 0.01 | -4.2 | +0.01 | -0.04 | -0.10 | -0.09 | -0.04 | -0.06 | -0.04 |
| BLK | -0.05 ± 0.01 | -5.2 | -0.05 | -0.07 | -0.05 | -0.01 | -0.07 | -0.06 | -0.03 |
| FG3M | -0.05 ± 0.02 | -2.8 | -0.19 | -0.05 | -0.09 | +0.04 | +0.01 | -0.09 | -0.03 |
| TOV | -0.05 ± 0.02 | -2.8 | +0.02 | -0.02 | -0.07 | -0.12 | -0.03 | -0.08 | -0.03 |
| FGM | -0.35 ± 0.04 | -9.2 | -0.73 | -0.48 | -0.50 | -0.25 | -0.15 | -0.22 | -0.25 |
| FGA | -0.55 ± 0.07 | -7.7 | -1.24 | -0.76 | -0.72 | -0.42 | -0.26 | -0.23 | -0.42 |
| FTM | -0.07 ± 0.03 | -2.6 | -0.05 | -0.10 | -0.03 | +0.03 | -0.15 | -0.12 | -0.05 |
| FTA | -0.07 ± 0.03 | -2.4 | -0.02 | -0.12 | -0.03 | -0.00 | -0.14 | -0.15 | -0.05 |
| MIN | -1.23 ± 0.14 | -8.5 | -2.27 | -1.54 | -1.52 | -1.05 | -0.82 | -0.93 | -0.90 |
| FG% | -1.19 ± 0.21 | -5.8 | -1.95 | -1.49 | -2.06 | -0.56 | -0.37 | -1.42 | -0.81 |
| FT% | -0.54 ± 0.32 | -1.7 | -1.86 | -0.50 | -0.51 | +1.35 | -1.85 | -0.12 | -0.48 |
### 2. Normal early-season miss (ESPN preseason projections, first 55 days of prior seasons)
| season | PTS | MIN | FG% pp |
|---|---|---|---|
| this season (ESPN component, 55 d) | -1.37 ± 0.19 | -1.51 ± 0.27 | -1.65 ± 0.27 |
| 2025-26 | -0.48 ± 0.19 | -1.57 ± 0.27 | -0.20 ± 0.26 |
| 2024-25 | -0.83 ± 0.18 | -1.07 ± 0.28 | -1.31 ± 0.26 |
League environment, first 55 days (season-end year):
| season | PTS/team-g | FG% | 3P% | TOV/team-g |
|---|---|---|---|---|
| 2027 | 112.7 | 0.460 | 0.354 | 14.3 |
| 2026 | 116.6 | 0.470 | 0.360 | 14.2 |
- **Rostered players** (175 on current rosters; selection leans positive): PTS -0.16 ± 0.26, MIN +0.45 ± 0.27, TOV +0.10 ± 0.04, FG% -1.16 ± 0.30
### 3. Heterogeneity (player-level WLS, weights = games, HC1; covariates tier, position, age, rookie, override, moved team, projected mpg, team projected-minute excess). ~20 tests shown: Bonferroni |t| > 3
| covariate | outcome | estimate | t |
|---|---|---|---|
| team_excess | MIN | -0.27 ± 0.07 | -4.0 |
| rookie | MIN | +3.89 ± 1.47 | +2.6 |
| override | MIN | -1.25 ± 0.55 | -2.3 |
| moved | MIN | -3.26 ± 1.15 | -2.8 |
| team_excess | PTS | -0.16 ± 0.05 | -3.5 |
| rookie | PTS | +3.57 ± 1.45 | +2.5 |
| override | PTS | -0.91 ± 0.36 | -2.5 |
| moved | PTS | -1.92 ± 0.55 | -3.5 |
| team_excess | value z | -0.08 ± 0.04 | -2.1 |
| rookie | value z | +1.68 ± 0.56 | +3.0 |
| override | value z | -0.79 ± 0.28 | -2.8 |
| rookie | FG% | -0.03 ± 0.01 | -2.5 |
| override | FG% | -0.01 ± 0.01 | -2.5 |
- Minutes residual by ADP tier: top50 -0.32 ± 0.27 (n=50); 51-150 +0.33 ± 0.35 (n=97); rest -2.52 ± 0.38 (n=241)
- Team projected minutes per game: SD 36, range 180–324 (should be ≈ 240)
### 4. Regression to the mean (slope of actual on projected; < 1 = too extreme)
value 0.97 ± 0.05, MIN 1.04 ± 0.04, PTS 1.00 ± 0.03, REB 0.92 ± 0.03, AST 0.91 ± 0.03, FG3M 0.90 ± 0.03, STL 0.95 ± 0.06, BLK 0.83 ± 0.05, TOV 0.98 ± 0.04
### 5. Availability (games played / team games − projected gp/82; healthy = no status, no injury window)
- preseason `d295766` all: -0.023 ± 0.015 (n=456); preseason `d295766` healthy: -0.004 ± 0.016 (n=383); current prior `fb9bd81` all: +0.010 ± 0.014 (n=450); current prior `fb9bd81` healthy: +0.030 ± 0.015 (n=377)
- Spread (healthy, p_cur): actual vs projected share by projected bucket: [0.00,0.55) 0.31 vs 0.47 (n=75); [0.55,0.70) 0.67 vs 0.62 (n=168); [0.70,0.80) 0.85 vs 0.74 (n=117); [0.80,1.01) 0.96 vs 0.83 (n=17). Age 33+: +0.053 ± 0.047 (n=41).
### 6. Minutes (≥ 4 games; preseason mpg → actual (in-season mpg))
- Gainers: Paul Reed DET 13.5→25.2 (22.0), Daniss Jenkins DET 20.2→31.2 (30.3), Darius Acuff Jr. SAC 26.8→37.0 (34.8), Sidy Cissoko POR 16.2→25.7 (25.6), Ja'Kobe Walter TOR 22.2→31.3 (30.2), Jamison Battle TOR 11.5→19.8 (20.6), Davion Mitchell MIA 27.3→35.4 (32.9), Moussa Diabaté CHO 23.0→30.8 (29.6), Landry Shamet NYK 20.4→28.2 (28.2), Yaxel Lendeborg GSW 24.3→32.0 (30.8)
- Losers: Cody Williams MIN 24.0→5.2 (12.6), Julian Reese NOP 22.1→5.2 (14.7), Drake Powell BRK 23.0→7.2 (16.2), Dorian Finney-Smith ATL 19.6→4.0 (13.5), Nick Richards MIA 18.0→2.8 (11.6), Nique Clifford OKC 26.4→11.3 (15.1), Bennedict Mathurin NOP 29.6→14.5 (18.8), Will Riley WAS 24.9→10.1 (17.5), Caleb Love PHI 19.7→5.4 (15.2), Nikola Vučević ORL 26.4→12.4 (17.0)
- Losers projected ≥ 25 mpg: Nique Clifford OKC 26.4→11.3 (15.1), Bennedict Mathurin NOP 29.6→14.5 (18.8), Nikola Vučević ORL 26.4→12.4 (17.0), Deandre Ayton WAS 26.2→12.3 (15.4), Bub Carrington WAS 28.0→15.4 (16.7), Tim Hardaway Jr. MIA 26.4→13.8 (17.2), Kevin Porter Jr. ORL 27.8→16.5 (23.1)
- Teams (TVD = share of minutes allocated differently from projection; mean 0.27): UTA 0.43 (7% unproj.), OKC 0.40 (20% unproj.), SAC 0.36 (10% unproj.), WAS 0.36 (0% unproj.), IND 0.35 (4% unproj.), BRK 0.34 (2% unproj.), MEM 0.34 (1% unproj.), CHI 0.33 (12% unproj.); most stable: SAS 0.13, HOU 0.12, BOS 0.11
### 7. Value over/under (9-cat z per game vs preseason, ≥ 5 g)
- Over: Stephen Curry +5.9, Cooper Flagg +4.8, Caleb Martin +4.7, Moussa Diabaté +4.5, Davion Mitchell +4.3, Zion Williamson +4.2 / Under: Nikola Vučević -7.7 (rostered), Rudy Gobert -7.4 (rostered), Kyle Filipowski -7.3, Deandre Ayton -7.1, Bennedict Mathurin -6.7, Tim Hardaway Jr. -6.7
### 8. Coverage + in-season model
- 107 players with minutes have no preseason row (7.2% of minutes); 0 still missing from the in-season file. Rostered without an in-season row: none. Top: terrence-shannon-jr 544m/22.0g, trey-lyles 538m/26.0g, bennett-stirtz 490m/25.0g, aday-mara 464m/20.0g, allen-graves 458m/24.0g, meleek-thomas 454m/20.0g
- In-season file (ros-proj-0.6.0+ros-avail-0.4+stat-shrink-0.1+minutes-0.2.0+pop-prior-0.1, as of 2026-12-14): median weight on observed per-minute rates: reb 0.53 vs M/(n0+M) 0.53; ast 0.62 vs M/(n0+M) 0.62; fga 0.70 vs M/(n0+M) 0.70; stl 0.25 vs M/(n0+M) 0.25. Minutes move 0.65 of the observed gap (≥ 4 g, |gap| > 3). 63 players at 0 GP after ≥ 3 team games; rostered among them: ['donte-divincenzo', 'jimmy-butler'].
## League + simulator calibration
**Data basis:** 7 of 42 matchups Yahoo-final, the rest reconstructed (`*`: box scores × captured active lineup). Validation on 14 Yahoo-final team-weeks: 9 within ±1 on every raw stat; 1 category flip(s) in 7 matchup(s) (reconstructed vs Yahoo).
### Standings
| # | team | W-L-T | cats | weeks | all-won / all-lost cats |
|---|---|---|---|---|---|
| 8 | Ed's Extraordinary Team | 7-0-0 | 46-16-1 | W1 W 6-3 v2*, W2 W 6-2 v10*, W3 W 7-2 v3*, W4 W 7-2 v9*, W5 W 8-1 v5*, W6 W 5-4 v4*, W7 W 7-2 v6* | pts ast / - |
| 1 | **Harrison's Best Team** | 6-1-0 | 40-23-0 | W1 W 6-3 v12, W2 L 3-6 v7, W3 W 6-3 v2, W4 W 6-3 v10, W5 W 5-4 v3, W6 W 7-2 v9, W7 W 7-2 v5 | blk / - |
| 11 | Pledge Allegiance to the FLAGG | 6-1-0 | 38-25-0 | W1 W 5-4 v10*, W2 L 2-7 v3*, W3 W 6-3 v9*, W4 W 6-3 v5*, W5 W 7-2 v4*, W6 W 5-4 v6*, W7 W 7-2 v7* | - / - |
| 4 | Haagen Daz Center | 4-3-0 | 36-27-0 | W1 W 8-1 v9*, W2 W 6-3 v5*, W3 W 6-3 v7*, W4 L 4-5 v6*, W5 L 2-7 v11*, W6 L 4-5 v8*, W7 W 6-3 v12* | - / ast |
| 3 | Waiver Warrior | 4-3-0 | 35-28-0 | W1 W 6-3 v6*, W2 W 7-2 v11*, W3 L 2-7 v8*, W4 W 5-4 v12*, W5 L 4-5 v1, W6 W 7-2 v2*, W7 L 4-5 v10* | - / - |
| 6 | Yeet | 4-3-0 | 33-30-0 | W1 L 3-6 v3*, W2 W 7-2 v9*, W3 W 6-3 v5*, W4 W 5-4 v4*, W5 W 6-3 v7*, W6 L 4-5 v11*, W7 L 2-7 v8* | - / - |
| 7 | Andrew's Awesome Team | 4-3-0 | 33-30-0 | W1 W 5-4 v5*, W2 W 6-3 v1, W3 L 3-6 v4*, W4 W 6-3 v2*, W5 L 3-6 v6*, W6 W 8-1 v10*, W7 L 2-7 v11* | - / - |
| 10 | Christian's Bad Team | 3-4-0 | 30-32-1 | W1 L 4-5 v11*, W2 L 2-6 v8*, W3 W 7-2 v12*, W4 L 3-6 v1, W5 W 8-1 v2*, W6 L 1-8 v7*, W7 W 5-4 v3* | - / - |
| 2 | Justin's Groovy Team | 2-5-0 | 24-39-0 | W1 L 3-6 v8*, W2 W 6-3 v12*, W3 L 3-6 v1, W4 L 3-6 v7*, W5 L 1-8 v10*, W6 L 2-7 v3*, W7 W 6-3 v9* | - / - |
| 12 | Joshua's Excellent Team | 1-6-0 | 25-38-0 | W1 L 3-6 v1, W2 L 3-6 v2*, W3 L 2-7 v10*, W4 L 4-5 v3*, W5 W 6-3 v9*, W6 L 4-5 v5*, W7 L 3-6 v4* | - / fg3m |
| 5 | Yes it’s a mess | 1-6-0 | 21-42-0 | W1 L 4-5 v7*, W2 L 3-6 v4*, W3 L 3-6 v6*, W4 L 3-6 v11*, W5 L 1-8 v8*, W6 W 5-4 v12*, W7 L 2-7 v1 | - / pts reb |
| 9 | Jeffrey's Great Team | 0-7-0 | 16-47-0 | W1 L 1-8 v4*, W2 L 2-7 v6*, W3 L 3-6 v11*, W4 L 2-7 v8*, W5 L 3-6 v12*, W6 L 2-7 v1, W7 L 3-6 v2* | - / pts reb stl |
- Week-review z variance (should be ≈ 1): fg_pct 0.86, ft_pct 1.30, fg3m 1.27, pts 1.43, reb 1.18, ast 1.07, stl 1.14, blk 1.02, tov 1.15
### Me: 6.0 wins vs 5.60 expected at week starts
| wk | opp | result | P(win) week-start / post-draft | exp cats → actual |
|---|---|---|---|---|
| 1 | Joshua's Excellent Team | 6-3 | 0.72 / 0.71 | 5.39 → 6.0 |
| 2 | Andrew's Awesome Team | 3-6 | 0.80 / 0.78 | 5.91 → 3.0 |
| 3 | Justin's Groovy Team | 6-3 | 0.65 / 0.69 | 5.17 → 6.0 |
| 4 | Christian's Bad Team | 6-3 | 0.83 / 0.81 | 5.97 → 6.0 |
| 5 | Waiver Warrior | 5-4 | 0.76 / 0.75 | 5.56 → 5.0 |
| 6 | Jeffrey's Great Team | 7-2 | 0.87 / 0.63 | 6.21 → 7.0 |
| 7 | Yes it’s a mess | 7-2 | 0.97 / 0.74 | 6.62 → 7.0 |
### Calibration (week-start sims W1 `4bb561a`, W2 `f36d3ef`, W3 `8e1d8ae`, W4 `c42d75c`, W5 `9101ce4`, W6 `27f633b`, W7 `334566b`; 10,000 sims)
- **Matchup P(win), n=42:** Brier 0.157 vs 0.211 if calibrated (coin flip 0.250); gap -0.054 ± 0.017. Favourites 66% predicted, 86% won (+20 ± 5 pp). Slope 2.68 (90% CI 1.47–5.00; > 1 underconfident).
- **Category P(win), n=378 in 42 clusters:** Brier 0.191 vs 0.206 (gap -0.015 ± 0.007); favourites 67.8% predicted vs 69.2% won (± 2.2 pp); slope 1.27 (90% CI 1.04–1.52, SE 0.15).
- Reliability (favourite prob → hit rate): 0.5-0.6 → 0.49 (n=114); 0.6-0.7 → 0.70 (n=110); 0.7-0.8 → 0.79 (n=98); 0.8-0.9 → 0.90 (n=40); 0.9-1.0 → 1.00 (n=16)
- Per category, favourites won vs predicted: fg_pct 69% vs 63%, ft_pct 60% vs 66%, fg3m 77% vs 67%, pts 69% vs 70%, reb 74% vs 74%, ast 83% vs 68%, stl 57% vs 68%, blk 76% vs 67%, tov 57% vs 68%
- Weekly totals vs sim (streaming on; 84 team-weeks; mean z ± SE [var z]): fg_pct -0.46 ± 0.10 [0.78], ft_pct +0.01 ± 0.11 [0.99], fg3m -0.12 ± 0.08 [0.56], pts -0.04 ± 0.09 [0.64], reb -0.06 ± 0.09 [0.69], ast +0.19 ± 0.08 [0.54], stl +0.11 ± 0.11 [1.01], blk -0.27 ± 0.09 [0.67], tov +0.38 ± 0.11 [0.99], games -0.10 ± 0.11 [0.98]. Games: -0.1/team-week
- Weekly totals vs sim (streaming off; 84 team-weeks; mean z ± SE [var z]): fg_pct -0.44 ± 0.09 [0.72], ft_pct -0.02 ± 0.10 [0.92], fg3m +0.14 ± 0.08 [0.56], pts +0.33 ± 0.09 [0.65], reb +0.35 ± 0.09 [0.70], ast +0.42 ± 0.08 [0.55], stl +0.41 ± 0.11 [1.06], blk -0.04 ± 0.09 [0.69], tov +0.66 ± 0.11 [0.99], games +0.74 ± 0.10 [0.89]. Games: +2.9/team-week
### Teams vs the post-draft sim (week-1 start `4bb561a`, streaming on; as-of sim `fb9bd81` banks the real category records)
| # | team | cats | post-draft exp | diff ± SE | P(po) post-draft → as-of |
|---|---|---|---|---|---|
| 8 | Ed's Extraordinary Team | 46.5 | 32.9 | +13.6 ± 4.7 | 56% → 99% |
| 11 | Pledge Allegiance to the FLAGG | 38.0 | 29.5 | +8.5 ± 4.6 | 34% → 83% |
| 7 | Andrew's Awesome Team | 33.0 | 28.4 | +4.6 ± 4.6 | 22% → 26% |
| 3 | Waiver Warrior | 35.0 | 31.3 | +3.7 ± 4.5 | 44% → 72% |
| 6 | Yeet | 33.0 | 31.7 | +1.3 ± 4.7 | 52% → 59% |
| 1 | Harrison's Best Team | 40.0 | 38.8 | +1.2 ± 4.3 | 91% → 96% |
| 10 | Christian's Bad Team | 30.5 | 29.8 | +0.7 ± 4.5 | 45% → 49% |
| 4 | Haagen Daz Center | 36.0 | 35.5 | +0.5 ± 4.7 | 74% → 92% |
| 12 | Joshua's Excellent Team | 25.0 | 30.1 | -5.1 ± 4.7 | 49% → 10% |
| 2 | Justin's Groovy Team | 24.0 | 30.5 | -6.5 ± 4.5 | 46% → 5% |
| 5 | Yes it’s a mess | 21.0 | 29.4 | -8.4 ± 4.5 | 51% → 8% |
| 9 | Jeffrey's Great Team | 16.0 | 30.1 | -14.1 ± 4.8 | 37% → 0% |
- Mean t² across teams 2.41 (1 if the sim's spread is right; ± 0.41).
- Validation details: W1 #1 max|err| 1 flips ['pts'], W1 #12 max|err| 24 flips ['pts'], W2 #1 max|err| 0, W2 #7 max|err| 1, W3 #1 max|err| 1, W3 #2 max|err| 1, W4 #1 max|err| 0, W4 #10 max|err| 2, W5 #1 max|err| 10, W5 #3 max|err| 0, W6 #1 max|err| 0, W6 #9 max|err| 8, W7 #1 max|err| 13, W7 #5 max|err| 1
## Rival moves
Outputs in `moves/` (moves.csv, summary.json, signals_pool.csv; 2026-11-30..2026-12-13); interpret per the weekly-audit skill §2.

## Provenance
Preseason `d295766` (2026-10-18 22:01:27 +0000); as-of `fb9bd81`; week starts W1 `4bb561a`, W2 `f36d3ef`, W3 `8e1d8ae`, W4 `c42d75c`, W5 `9101ce4`, W6 `27f633b`, W7 `334566b`; 10,000 sims; runtime 201 s. Estimates are **fitted** on this season's sample (SEs as stated); small samples early in the season. 
