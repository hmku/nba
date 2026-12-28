# Weekly audit through 2026-12-27 (weeks 1–9, games 2026-10-20..2026-12-27)

- **Projections (preseason, per game):** PTS -1.08 ± 0.17 (t -6.5), MIN -1.35 ± 0.24 (t -5.5), FG% -1.50 ± 0.23 (t -6.5) pp; week-start in-season PTS -0.71 ± 0.09 (t -8.2). Rostered players PTS -0.10 ± 0.24 (t -0.4). Sample: games 2026-10-20..2026-12-27: 477 games, 10,480 player-games, 506 players.
- **Simulator:** matchup Brier 0.169 vs 0.205 if calibrated (n=54); category slope +1.24 ± 0.14 (t +1.8) vs 1; streaming games gap -0.1/team-week (z -0.13 ± 0.10 (t -1.2)).
- **Me:** 7-2-0 (50-31-0 cats); 7.0 wins vs 7.22 expected.
- **Candidate fixes (|t| ≥ 3 or clear bug):** 74; new vs last week 9, persisting 65, resolved 10.

## Candidate fixes (top per area; full list in findings.json)
- **coverage**: `coverage.unprojected_minutes_share` +0.0766. → population prior for unprojected players (in-season file should cover everyone with minutes)
- **projection_bias**: `bias.weekstart.fgm` -0.313 ± 0.032 (t -9.8), `bias.weekstart.min` -1.14 ± 0.13 (t -9.0), `bias.weekstart.reb` -0.281 ± 0.032 (t -8.8), `bias.preseason.espn.fgm` -0.575 ± 0.068 (t -8.5) (+48 more). → league-level offset in the in-season update (shrunk toward the normal early-season drift); compare with the ESPN early-season benchmark first
- **sim_totals**: `simz.nostream.tov.mean` +0.809 ± 0.099 (t +8.2), `simz.nostream.ast.mean` +0.698 ± 0.086 (t +8.1), `simz.nostream.games.mean` +0.697 ± 0.094 (t +7.4), `simz.nostream.pts.mean` +0.614 ± 0.083 (t +7.4) (+8 more). → level shift in projections (see projection bias)
- **heterogeneity**: `het.team_excess.r_min` -0.28 ± 0.067 (t -4.2), `het.team_excess.r_pts` -0.17 ± 0.046 (t -3.7), `het.moved.r_pts` -1.74 ± 0.48 (t -3.6), `het.moved.r_min` -3.14 ± 0.92 (t -3.4) (+2 more). → team minute budget (scale projected team mpg toward 240)
- **regression_to_mean**: `rtm.slope.blk` +0.854 ± 0.045 (t -3.2), `rtm.slope.fg3m` +0.907 ± 0.03 (t -3.1), `rtm.slope.ast` +0.914 ± 0.028 (t -3.1). → projections too extreme (shrink toward the mean)

## Week over week (vs data/processed/audit/2026-12-20/findings.json)
- New candidate fixes: `bias.preseason.fg%.excess_vs_early_season_norm`, `bias.rostered.tov`, `bias.weekstart.tov`, `het.moved.r_min`, `het.rookie.r_min`, `rtm.slope.blk`, `rtm.slope.fg3m`, `simz.nostream.fg3m.mean`, `simz.stream.ast.mean`
- Persisting (65; top 10 by |t|): `bias.weekstart.fgm` t -9.4→-9.8, `bias.weekstart.min` t -8.7→-9.0, `bias.weekstart.reb` t -8.5→-8.8, `bias.preseason.espn.fgm` t -8.5→-8.5, `bias.weekstart.pts` t -8.0→-8.2, `simz.nostream.tov.mean` t +6.4→+8.2, `simz.nostream.ast.mean` t +5.2→+8.1, `bias.preseason.fgm` t -7.9→-8.0, `bias.weekstart.fga` t -7.8→-7.8, `simz.nostream.games.mean` t +7.7→+7.4
- Resolved (now < 3 SE): `simz.nostream.ast.var`, `simz.nostream.fg3m.var`, `simz.nostream.pts.var`, `simz.nostream.reb.var`, `simz.stream.ast.var`, `simz.stream.blk.mean`, `simz.stream.blk.var`, `simz.stream.fg3m.var`, `simz.stream.pts.var`, `simz.stream.reb.var`

## Projection bias
Preseason projection `d295766` (draft-time default; ours = base.csv; ESPN component); in-season = file at each week-start commit; as-of state `b4bb467`. games 2026-10-20..2026-12-27: 477 games, 10,480 player-games, 506 players. SEs clustered by player.
### 1. Per game played (actual − projected), preseason
| stat | proj/g | bias ± SE | % | t | minutes part | rate part | ours t | espn t |
|---|---|---|---|---|---|---|---|---|
| PTS | 12.23 | -1.08 ± 0.17 | -9% | -6.5 | -0.57 ± 0.11 | -0.51 ± 0.11 | -3.7 | -7.2 |
| REB | 4.57 | -0.38 ± 0.06 | -8% | -6.5 | -0.24 ± 0.05 | -0.13 ± 0.04 | -4.2 | -6.2 |
| AST | 2.81 | -0.19 ± 0.05 | -7% | -3.8 | -0.13 ± 0.03 | -0.06 ± 0.04 | -2.0 | -4.3 |
| STL | 0.85 | -0.05 ± 0.01 | -6% | -3.2 | -0.04 ± 0.01 | -0.01 ± 0.01 | -1.6 | -3.5 |
| BLK | 0.52 | -0.06 ± 0.01 | -11% | -4.9 | -0.03 ± 0.01 | -0.03 ± 0.01 | -3.1 | n/a |
| FG3M | 1.37 | -0.05 ± 0.03 | -3% | -1.6 | -0.07 ± 0.01 | +0.03 ± 0.02 | -0.8 | n/a |
| TOV | 1.45 | -0.05 ± 0.02 | -3% | -1.9 | -0.07 ± 0.01 | +0.02 ± 0.02 | -0.1 | -2.5 |
| FGM | 4.46 | -0.49 ± 0.06 | -11% | -7.9 | -0.21 ± 0.04 | -0.28 ± 0.04 | -5.1 | -8.5 |
| FGA | 9.42 | -0.79 ± 0.13 | -8% | -6.2 | -0.46 ± 0.09 | -0.32 ± 0.08 | -3.6 | -6.6 |
| FTM | 1.93 | -0.06 ± 0.04 | -3% | -1.4 | -0.08 ± 0.02 | +0.02 ± 0.04 | +0.7 | -2.3 |
| FTA | 2.45 | -0.06 ± 0.05 | -3% | -1.3 | -0.10 ± 0.02 | +0.04 ± 0.04 | +0.9 | -2.1 |
| MIN | 24.83 | -1.35 ± 0.24 | -5% | -5.5 |  |  | -3.2 | -5.6 |
| FG% | 0.474 | -1.51 ± 0.23 pp |  | -6.5 |  |  | -5.7 | -6.6 |
| FT% | 0.786 | -0.50 ± 0.37 pp |  | -1.3 |  |  | -0.8 | -1.7 |
### 1b. Week-start projection (what the daily routine used that week), pooled; per-week bias (W1 `4bb561a` projections_2026_27.csv, W2 `f36d3ef` projections_2026_27.inseason.csv, W3 `8e1d8ae` projections_2026_27.inseason.csv, W4 `c42d75c` projections_2026_27.inseason.csv, W5 `9101ce4` projections_2026_27.inseason.csv, W6 `27f633b` projections_2026_27.inseason.csv, W7 `334566b` projections_2026_27.inseason.csv, W8 `fb9bd81` projections_2026_27.inseason.csv, W9 `bb6675b` projections_2026_27.inseason.csv)
| stat | pooled bias ± SE | t | W1 | W2 | W3 | W4 | W5 | W6 | W7 | W8 | W9 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| PTS | -0.71 ± 0.09 | -8.2 | -1.70 | -1.10 | -1.12 | -0.42 | -0.45 | -0.65 | -0.59 | -0.35 | -0.44 |
| REB | -0.28 ± 0.03 | -8.8 | -0.43 | -0.33 | -0.36 | -0.31 | -0.24 | -0.18 | -0.25 | -0.29 | -0.18 |
| AST | -0.12 ± 0.03 | -4.6 | -0.41 | -0.13 | -0.19 | -0.06 | -0.06 | -0.07 | -0.14 | -0.06 | -0.07 |
| STL | -0.05 ± 0.01 | -4.5 | +0.01 | -0.04 | -0.10 | -0.09 | -0.04 | -0.06 | -0.04 | -0.03 | -0.04 |
| BLK | -0.05 ± 0.01 | -6.1 | -0.05 | -0.07 | -0.05 | -0.01 | -0.07 | -0.06 | -0.03 | -0.05 | -0.04 |
| FG3M | -0.04 ± 0.02 | -2.7 | -0.19 | -0.05 | -0.09 | +0.04 | +0.01 | -0.09 | -0.03 | +0.00 | -0.03 |
| TOV | -0.05 ± 0.02 | -3.2 | +0.02 | -0.02 | -0.07 | -0.12 | -0.03 | -0.08 | -0.03 | -0.04 | -0.06 |
| FGM | -0.31 ± 0.03 | -9.8 | -0.73 | -0.48 | -0.50 | -0.25 | -0.15 | -0.22 | -0.25 | -0.18 | -0.21 |
| FGA | -0.49 ± 0.06 | -7.8 | -1.24 | -0.76 | -0.72 | -0.42 | -0.26 | -0.23 | -0.42 | -0.30 | -0.28 |
| FTM | -0.05 ± 0.02 | -2.0 | -0.05 | -0.10 | -0.03 | +0.03 | -0.15 | -0.12 | -0.05 | +0.01 | +0.02 |
| FTA | -0.05 ± 0.03 | -1.9 | -0.02 | -0.12 | -0.03 | -0.00 | -0.14 | -0.15 | -0.05 | -0.02 | +0.04 |
| MIN | -1.14 ± 0.13 | -9.0 | -2.27 | -1.54 | -1.52 | -1.05 | -0.82 | -0.93 | -0.90 | -0.72 | -0.92 |
| FG% | -1.11 ± 0.18 | -6.2 | -1.95 | -1.49 | -2.06 | -0.56 | -0.37 | -1.42 | -0.81 | -0.62 | -1.09 |
| FT% | -0.40 ± 0.28 | -1.4 | -1.86 | -0.50 | -0.51 | +1.35 | -1.85 | -0.12 | -0.48 | +0.85 | -0.77 |
### 2. Normal early-season miss (ESPN preseason projections, first 69 days of prior seasons)
| season | PTS | MIN | FG% pp |
|---|---|---|---|
| this season (ESPN component, 69 d) | -1.30 ± 0.18 | -1.44 ± 0.26 | -1.63 ± 0.25 |
| 2025-26 | -0.49 ± 0.19 | -1.54 ± 0.27 | -0.16 ± 0.25 |
| 2024-25 | -0.79 ± 0.18 | -1.04 ± 0.27 | -1.29 ± 0.24 |
League environment, first 69 days (season-end year):
| season | PTS/team-g | FG% | 3P% | TOV/team-g |
|---|---|---|---|---|
| 2027 | 112.5 | 0.460 | 0.356 | 14.2 |
| 2026 | 116.7 | 0.470 | 0.359 | 14.2 |
- **Rostered players** (181 on current rosters; selection leans positive): PTS -0.10 ± 0.24, MIN +0.67 ± 0.27, TOV +0.11 ± 0.04, FG% -1.30 ± 0.28
### 3. Heterogeneity (player-level WLS, weights = games, HC1; covariates tier, position, age, rookie, override, moved team, projected mpg, team projected-minute excess). ~20 tests shown: Bonferroni |t| > 3
| covariate | outcome | estimate | t |
|---|---|---|---|
| team_excess | MIN | -0.28 ± 0.07 | -4.2 |
| rookie | MIN | +4.12 ± 1.37 | +3.0 |
| override | MIN | -1.38 ± 0.53 | -2.6 |
| moved | MIN | -3.14 ± 0.92 | -3.4 |
| team_excess | PTS | -0.17 ± 0.05 | -3.7 |
| rookie | PTS | +3.56 ± 1.31 | +2.7 |
| override | PTS | -0.94 ± 0.35 | -2.7 |
| moved | PTS | -1.74 ± 0.48 | -3.6 |
| team_excess | value z | -0.07 ± 0.03 | -2.1 |
| rookie | value z | +1.52 ± 0.48 | +3.1 |
| override | value z | -0.76 ± 0.27 | -2.8 |
| rookie | FG% | -0.03 ± 0.01 | -2.7 |
| age_c | FG% | -0.00 ± 0.00 | -2.3 |
- Minutes residual by ADP tier: top50 -0.33 ± 0.28 (n=50); 51-150 +0.31 ± 0.35 (n=97); rest -2.38 ± 0.36 (n=246)
- Team projected minutes per game: SD 36, range 180–324 (should be ≈ 240)
### 4. Regression to the mean (slope of actual on projected; < 1 = too extreme)
value 0.96 ± 0.04, MIN 1.03 ± 0.03, PTS 0.99 ± 0.03, REB 0.92 ± 0.03, AST 0.91 ± 0.03, FG3M 0.91 ± 0.03, STL 0.95 ± 0.06, BLK 0.85 ± 0.05, TOV 0.98 ± 0.04
### 5. Availability (games played / team games − projected gp/82; healthy = no status, no injury window)
- preseason `d295766` all: -0.028 ± 0.014 (n=456); preseason `d295766` healthy: -0.013 ± 0.016 (n=383); current prior `b4bb467` all: +0.006 ± 0.013 (n=450); current prior `b4bb467` healthy: +0.021 ± 0.015 (n=377)
- Spread (healthy, p_cur): actual vs projected share by projected bucket: [0.00,0.55) 0.31 vs 0.47 (n=75); [0.55,0.70) 0.66 vs 0.62 (n=168); [0.70,0.80) 0.84 vs 0.74 (n=117); [0.80,1.01) 0.96 vs 0.83 (n=17). Age 33+: +0.039 ± 0.047 (n=41).
### 6. Minutes (≥ 4 games; preseason mpg → actual (in-season mpg))
- Gainers: Daniss Jenkins DET 20.2→31.4 (30.2), Paul Reed DET 13.5→24.3 (22.2), Darius Acuff Jr. SAC 26.8→36.6 (34.3), Ja'Kobe Walter TOR 22.2→31.3 (30.0), Jamison Battle TOR 11.5→20.4 (21.9), Sidy Cissoko POR 16.2→24.8 (23.0), Kenrich Williams OKC 15.5→23.4 (25.3), Tristan Da Silva ORL 22.6→30.5 (30.1), Yaxel Lendeborg GSW 24.3→32.2 (31.6), Landry Shamet NYK 20.4→28.2 (27.6)
- Losers: Cody Williams MIN 24.0→5.9 (13.8), Julian Reese NOP 22.1→5.2 (14.7), Drake Powell BRK 23.0→7.2 (16.2), Bennedict Mathurin NOP 29.6→14.5 (18.8), Nick Richards MIA 18.0→3.1 (10.9), Dorian Finney-Smith ATL 19.6→4.9 (13.0), Caleb Love PHI 19.7→6.0 (15.1), Nique Clifford OKC 26.4→12.8 (17.8), Terance Mann NOP 23.6→10.2 (14.6), Vít Krejčí POR 23.5→10.1 (17.8)
- Losers projected ≥ 25 mpg: Bennedict Mathurin NOP 29.6→14.5 (18.8), Nique Clifford OKC 26.4→12.8 (17.8), Deandre Ayton WAS 26.2→12.9 (16.9), Bub Carrington WAS 28.0→15.0 (18.3), Tim Hardaway Jr. MIA 26.4→13.8 (17.3), Max Christie DAL 28.2→17.1 (20.5), Maxime Raynaud SAC 27.2→16.6 (21.3)
- Teams (TVD = share of minutes allocated differently from projection; mean 0.27): OKC 0.41 (22% unproj.), UTA 0.40 (5% unproj.), SAC 0.37 (9% unproj.), BRK 0.36 (5% unproj.), IND 0.35 (3% unproj.), WAS 0.35 (1% unproj.), MEM 0.34 (1% unproj.), DAL 0.32 (9% unproj.); most stable: SAS 0.17, HOU 0.12, BOS 0.11
### 7. Value over/under (9-cat z per game vs preseason, ≥ 5 g)
- Over: Cooper Flagg +6.5, Stephen Curry +5.8, Caleb Martin +5.1, Cam Spencer +4.7, Quenton Jackson +4.0, Jamison Battle +3.9 / Under: Kyle Filipowski -7.6, Rudy Gobert -7.4 (rostered), Bennedict Mathurin -6.7, Deandre Ayton -6.6, Jaren Jackson Jr. -6.4 (rostered), Vít Krejčí -6.1
### 8. Coverage + in-season model
- 113 players with minutes have no preseason row (7.7% of minutes); 0 still missing from the in-season file. Rostered without an in-season row: none. Top: trey-lyles 691m/33.0g, bennett-stirtz 672m/32.0g, aday-mara 661m/27.0g, allen-graves 644m/31.0g, ryan-conwell 597m/30.0g, meleek-thomas 587m/27.0g
- In-season file (ros-proj-0.6.0+ros-avail-0.4+stat-shrink-0.1+minutes-0.2.0+pop-prior-0.1, as of 2026-12-28): median weight on observed per-minute rates: reb 0.57 vs M/(n0+M) 0.57; ast 0.67 vs M/(n0+M) 0.67; fga 0.73 vs M/(n0+M) 0.73; stl 0.29 vs M/(n0+M) 0.29. Minutes move 0.67 of the observed gap (≥ 4 g, |gap| > 3). 58 players at 0 GP after ≥ 3 team games; rostered among them: ['jimmy-butler'].
## League + simulator calibration
**Data basis:** 9 of 54 matchups Yahoo-final, the rest reconstructed (`*`: box scores × captured active lineup). Validation on 18 Yahoo-final team-weeks: 12 within ±1 on every raw stat; 1 category flip(s) in 9 matchup(s) (reconstructed vs Yahoo).
### Standings
| # | team | W-L-T | cats | weeks | all-won / all-lost cats |
|---|---|---|---|---|---|
| 8 | Ed's Extraordinary Team | 8-1-0 | 55-25-1 | W1 W 6-3 v2*, W2 W 6-2 v10*, W3 W 7-2 v3*, W4 W 7-2 v9*, W5 W 8-1 v5*, W6 W 5-4 v4*, W7 W 7-2 v6*, W8 L 4-5 v11*, W9 W 5-4 v7* | - / - |
| 11 | Pledge Allegiance to the FLAGG | 8-1-0 | 48-33-0 | W1 W 5-4 v10*, W2 L 2-7 v3*, W3 W 6-3 v9*, W4 W 6-3 v5*, W5 W 7-2 v4*, W6 W 5-4 v6*, W7 W 7-2 v7*, W8 W 5-4 v8*, W9 W 5-4 v12* | - / - |
| 1 | **Harrison's Best Team** | 7-2-0 | 50-31-0 | W1 W 6-3 v12, W2 L 3-6 v7, W3 W 6-3 v2, W4 W 6-3 v10, W5 W 5-4 v3, W6 W 7-2 v9, W7 W 7-2 v5, W8 L 4-5 v4, W9 W 6-3 v6 | - / - |
| 4 | Haagen Daz Center | 6-3-0 | 49-32-0 | W1 W 8-1 v9*, W2 W 6-3 v5*, W3 W 6-3 v7*, W4 L 4-5 v6*, W5 L 2-7 v11*, W6 L 4-5 v8*, W7 W 6-3 v12*, W8 W 5-4 v1, W9 W 8-1 v2* | - / ast |
| 3 | Waiver Warrior | 6-3-0 | 47-33-1 | W1 W 6-3 v6*, W2 W 7-2 v11*, W3 L 2-7 v8*, W4 W 5-4 v12*, W5 L 4-5 v1, W6 W 7-2 v2*, W7 L 4-5 v10*, W8 W 6-2 v7*, W9 W 6-3 v9* | - / - |
| 7 | Andrew's Awesome Team | 4-5-0 | 39-41-1 | W1 W 5-4 v5*, W2 W 6-3 v1, W3 L 3-6 v4*, W4 W 6-3 v2*, W5 L 3-6 v6*, W6 W 8-1 v10*, W7 L 2-7 v11*, W8 L 2-6 v3*, W9 L 4-5 v8* | - / - |
| 6 | Yeet | 4-5-0 | 38-43-0 | W1 L 3-6 v3*, W2 W 7-2 v9*, W3 W 6-3 v5*, W4 W 5-4 v4*, W5 W 6-3 v7*, W6 L 4-5 v11*, W7 L 2-7 v8*, W8 L 2-7 v12*, W9 L 3-6 v1 | - / - |
| 10 | Christian's Bad Team | 3-6-0 | 35-45-1 | W1 L 4-5 v11*, W2 L 2-6 v8*, W3 W 7-2 v12*, W4 L 3-6 v1, W5 W 8-1 v2*, W6 L 1-8 v7*, W7 W 5-4 v3*, W8 L 3-6 v9*, W9 L 2-7 v5* | - / - |
| 5 | Yes it’s a mess | 3-6-0 | 34-47-0 | W1 L 4-5 v7*, W2 L 3-6 v4*, W3 L 3-6 v6*, W4 L 3-6 v11*, W5 L 1-8 v8*, W6 W 5-4 v12*, W7 L 2-7 v1, W8 W 6-3 v2*, W9 W 7-2 v10* | - / - |
| 12 | Joshua's Excellent Team | 2-7-0 | 36-45-0 | W1 L 3-6 v1, W2 L 3-6 v2*, W3 L 2-7 v10*, W4 L 4-5 v3*, W5 W 6-3 v9*, W6 L 4-5 v5*, W7 L 3-6 v4*, W8 W 7-2 v6*, W9 L 4-5 v11* | - / fg3m |
| 2 | Justin's Groovy Team | 2-7-0 | 28-53-0 | W1 L 3-6 v8*, W2 W 6-3 v12*, W3 L 3-6 v1, W4 L 3-6 v7*, W5 L 1-8 v10*, W6 L 2-7 v3*, W7 W 6-3 v9*, W8 L 3-6 v5*, W9 L 1-8 v4* | - / - |
| 9 | Jeffrey's Great Team | 1-8-0 | 25-56-0 | W1 L 1-8 v4*, W2 L 2-7 v6*, W3 L 3-6 v11*, W4 L 2-7 v8*, W5 L 3-6 v12*, W6 L 2-7 v1, W7 L 3-6 v2*, W8 W 6-3 v10*, W9 L 3-6 v3* | - / pts |
- Week-review z variance (should be ≈ 1): fg_pct 0.87, ft_pct 1.19, fg3m 1.16, pts 1.23, reb 1.18, ast 1.21, stl 1.25, blk 1.06, tov 1.15
### Me: 7.0 wins vs 7.22 expected at week starts
| wk | opp | result | P(win) week-start / post-draft | exp cats → actual |
|---|---|---|---|---|
| 1 | Joshua's Excellent Team | 6-3 | 0.72 / 0.71 | 5.39 → 6.0 |
| 2 | Andrew's Awesome Team | 3-6 | 0.82 / 0.78 | 5.99 → 3.0 |
| 3 | Justin's Groovy Team | 6-3 | 0.64 / 0.69 | 5.13 → 6.0 |
| 4 | Christian's Bad Team | 6-3 | 0.85 / 0.81 | 6.06 → 6.0 |
| 5 | Waiver Warrior | 5-4 | 0.78 / 0.75 | 5.63 → 5.0 |
| 6 | Jeffrey's Great Team | 7-2 | 0.89 / 0.63 | 6.32 → 7.0 |
| 7 | Yes it’s a mess | 7-2 | 0.97 / 0.74 | 6.68 → 7.0 |
| 8 | Haagen Daz Center | 4-5 | 0.68 / 0.69 | 5.17 → 4.0 |
| 9 | Yeet | 6-3 | 0.87 / 0.72 | 6.05 → 6.0 |
### Calibration (week-start sims W1 `4bb561a`, W2 `f36d3ef`, W3 `8e1d8ae`, W4 `c42d75c`, W5 `9101ce4`, W6 `27f633b`, W7 `334566b`, W8 `fb9bd81`, W9 `bb6675b`; 10,000 sims)
- **Matchup P(win), n=54:** Brier 0.169 vs 0.205 if calibrated (coin flip 0.250); gap -0.035 ± 0.020. Favourites 68% predicted, 81% won (+14 ± 5 pp). Slope 1.67 (90% CI 0.92–3.30; > 1 underconfident).
- **Category P(win), n=486 in 54 clusters:** Brier 0.187 vs 0.201 (gap -0.014 ± 0.007); favourites 68.7% predicted vs 69.8% won (± 2.0 pp); slope 1.24 (90% CI 1.03–1.49, SE 0.14).
- Reliability (favourite prob → hit rate): 0.5-0.6 → 0.51 (n=144); 0.6-0.7 → 0.69 (n=137); 0.7-0.8 → 0.77 (n=110); 0.8-0.9 → 0.88 (n=64); 0.9-1.0 → 1.00 (n=31)
- Per category, favourites won vs predicted: fg_pct 74% vs 64%, ft_pct 57% vs 67%, fg3m 73% vs 69%, pts 72% vs 71%, reb 74% vs 74%, ast 83% vs 71%, stl 59% vs 66%, blk 71% vs 68%, tov 63% vs 69%
- Weekly totals vs sim (streaming on; 108 team-weeks; mean z ± SE [var z]): fg_pct -0.47 ± 0.08 [0.75], ft_pct +0.03 ± 0.09 [0.95], fg3m +0.26 ± 0.09 [0.83], pts +0.22 ± 0.08 [0.73], reb +0.03 ± 0.08 [0.73], ast +0.43 ± 0.09 [0.79], stl +0.16 ± 0.11 [1.20], blk -0.22 ± 0.08 [0.78], tov +0.51 ± 0.10 [1.04], games -0.13 ± 0.10 [1.08]. Games: -0.1/team-week
- Weekly totals vs sim (streaming off; 108 team-weeks; mean z ± SE [var z]): fg_pct -0.45 ± 0.08 [0.69], ft_pct -0.01 ± 0.09 [0.88], fg3m +0.56 ± 0.09 [0.85], pts +0.61 ± 0.08 [0.75], reb +0.48 ± 0.08 [0.74], ast +0.70 ± 0.09 [0.81], stl +0.47 ± 0.11 [1.25], blk +0.05 ± 0.09 [0.81], tov +0.81 ± 0.10 [1.06], games +0.70 ± 0.09 [0.95]. Games: +2.8/team-week
### Teams vs the post-draft sim (week-1 start `4bb561a`, streaming on; as-of sim `b4bb467` banks the real category records)
| # | team | cats | post-draft exp | diff ± SE | P(po) post-draft → as-of |
|---|---|---|---|---|---|
| 8 | Ed's Extraordinary Team | 55.5 | 42.8 | +12.7 ± 5.3 | 56% → 99% |
| 11 | Pledge Allegiance to the FLAGG | 48.0 | 37.8 | +10.2 ± 5.3 | 34% → 93% |
| 3 | Waiver Warrior | 47.5 | 40.8 | +6.7 ± 5.2 | 44% → 92% |
| 4 | Haagen Daz Center | 49.0 | 44.1 | +4.9 ± 5.2 | 74% → 99% |
| 7 | Andrew's Awesome Team | 39.5 | 35.9 | +3.6 ± 5.2 | 22% → 25% |
| 1 | Harrison's Best Team | 50.0 | 49.6 | +0.4 ± 4.9 | 91% → 98% |
| 6 | Yeet | 38.0 | 40.1 | -2.1 ± 5.2 | 52% → 52% |
| 10 | Christian's Bad Team | 35.5 | 38.7 | -3.2 ± 5.1 | 45% → 7% |
| 12 | Joshua's Excellent Team | 36.0 | 39.5 | -3.5 ± 5.3 | 49% → 25% |
| 5 | Yes it’s a mess | 34.0 | 38.6 | -4.6 ± 5.1 | 51% → 8% |
| 2 | Justin's Groovy Team | 28.0 | 39.3 | -11.3 ± 5.1 | 46% → 0% |
| 9 | Jeffrey's Great Team | 25.0 | 38.8 | -13.8 ± 5.3 | 37% → 1% |
- Mean t² across teams 2.15 (1 if the sim's spread is right; ± 0.41).
- Validation details: W1 #1 max|err| 1 flips ['pts'], W1 #12 max|err| 24 flips ['pts'], W2 #1 max|err| 0, W2 #7 max|err| 1, W3 #1 max|err| 1, W3 #2 max|err| 1, W4 #1 max|err| 0, W4 #10 max|err| 2, W5 #1 max|err| 10, W5 #3 max|err| 0, W6 #1 max|err| 0, W6 #9 max|err| 8, W7 #1 max|err| 13, W7 #5 max|err| 1, W8 #1 max|err| 1, W8 #4 max|err| 0, W9 #1 max|err| 1, W9 #6 max|err| 11
## Rival moves
Outputs in `moves/` (moves.csv, summary.json, signals_pool.csv; 2026-12-21..2026-12-27); interpret per the weekly-audit skill §2.

## Provenance
Preseason `d295766` (2026-10-18 22:01:27 +0000); as-of `b4bb467`; week starts W1 `4bb561a`, W2 `f36d3ef`, W3 `8e1d8ae`, W4 `c42d75c`, W5 `9101ce4`, W6 `27f633b`, W7 `334566b`, W8 `fb9bd81`, W9 `bb6675b`; 10,000 sims; runtime 235 s. Estimates are **fitted** on this season's sample (SEs as stated); small samples early in the season. 
