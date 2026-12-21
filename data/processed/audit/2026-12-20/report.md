# Weekly audit through 2026-12-20 (weeks 1–8, games 2026-10-20..2026-12-20)

- **Projections (preseason, per game):** PTS -1.11 ± 0.17 (t -6.6), MIN -1.36 ± 0.25 (t -5.5), FG% -1.49 ± 0.24 (t -6.2) pp; week-start in-season PTS -0.75 ± 0.09 (t -8.0). Rostered players PTS -0.16 ± 0.25 (t -0.6). Sample: games 2026-10-20..2026-12-20: 424 games, 9,310 player-games, 500 players.
- **Simulator:** matchup Brier 0.179 vs 0.212 if calibrated (n=48); category slope +1.22 ± 0.13 (t +1.6) vs 1; streaming games gap -0.1/team-week (z -0.10 ± 0.10 (t -1.0)).
- **Me:** 6-2-0 (44-28-0 cats); 6.0 wins vs 6.28 expected.
- **Candidate fixes (|t| ≥ 3 or clear bug):** 75; new vs last week 6, persisting 69, resolved 6.

## Candidate fixes (top per area; full list in findings.json)
- **coverage**: `coverage.unprojected_minutes_share` +0.0731. → population prior for unprojected players (in-season file should cover everyone with minutes)
- **projection_bias**: `bias.weekstart.fgm` -0.326 ± 0.035 (t -9.4), `bias.weekstart.min` -1.16 ± 0.13 (t -8.7), `bias.weekstart.reb` -0.295 ± 0.035 (t -8.5), `bias.preseason.espn.fgm` -0.578 ± 0.068 (t -8.5) (+45 more). → league-level offset in the in-season update (shrunk toward the normal early-season drift); compare with the ESPN early-season benchmark first
- **sim_totals**: `simz.nostream.games.mean` +0.729 ± 0.094 (t +7.7), `simz.nostream.tov.mean` +0.642 ± 0.1 (t +6.4), `simz.nostream.fg3m.var` +0.524 ± 0.076 (t -6.2), `simz.stream.fg3m.var` +0.526 ± 0.076 (t -6.2) (+16 more). → streaming volume (games per team-week)
- **heterogeneity**: `het.team_excess.r_min` -0.28 ± 0.068 (t -4.1), `het.rookie.r_z` +1.74 ± 0.48 (t +3.6), `het.team_excess.r_pts` -0.169 ± 0.047 (t -3.6), `het.moved.r_pts` -1.61 ± 0.53 (t -3.1). → team minute budget (scale projected team mpg toward 240)
- **regression_to_mean**: `rtm.slope.ast` +0.915 ± 0.027 (t -3.1). → projections too extreme (shrink toward the mean)

## Week over week (vs data/processed/audit/2026-12-13/findings.json)
- New candidate fixes: `bias.preseason.ours.blk`, `bias.preseason.reb.rate`, `het.rookie.r_z`, `simz.nostream.fg_pct.var`, `simz.nostream.reb.var`, `simz.stream.reb.var`
- Persisting (69; top 10 by |t|): `bias.weekstart.fgm` t -9.2→-9.4, `bias.weekstart.min` t -8.5→-8.7, `bias.weekstart.reb` t -7.8→-8.5, `bias.preseason.espn.fgm` t -8.4→-8.5, `bias.weekstart.pts` t -8.1→-8.0, `bias.preseason.fgm` t -7.9→-7.9, `bias.weekstart.fga` t -7.7→-7.8, `simz.nostream.games.mean` t +7.2→+7.7, `bias.preseason.espn.pts` t -7.4→-7.3, `bias.preseason.fgm.rate` t -6.9→-7.1
- Resolved (now < 3 SE): `bias.preseason.fg%.excess_vs_early_season_norm`, `calib.match.brier_gap`, `calib.match.fav_gap`, `rtm.slope.blk`, `rtm.slope.fg3m`, `team.spread_mean_t2`

## Projection bias
Preseason projection `d295766` (draft-time default; ours = base.csv; ESPN component); in-season = file at each week-start commit; as-of state `bb6675b`. games 2026-10-20..2026-12-20: 424 games, 9,310 player-games, 500 players. SEs clustered by player.
### 1. Per game played (actual − projected), preseason
| stat | proj/g | bias ± SE | % | t | minutes part | rate part | ours t | espn t |
|---|---|---|---|---|---|---|---|---|
| PTS | 12.26 | -1.11 ± 0.17 | -9% | -6.6 | -0.57 ± 0.11 | -0.54 ± 0.11 | -3.7 | -7.3 |
| REB | 4.58 | -0.38 ± 0.06 | -8% | -6.3 | -0.25 ± 0.05 | -0.13 ± 0.04 | -4.2 | -6.1 |
| AST | 2.82 | -0.19 ± 0.05 | -7% | -3.8 | -0.13 ± 0.03 | -0.06 ± 0.04 | -2.0 | -4.3 |
| STL | 0.85 | -0.05 ± 0.02 | -6% | -3.3 | -0.04 ± 0.01 | -0.01 ± 0.01 | -1.7 | -3.5 |
| BLK | 0.53 | -0.05 ± 0.01 | -10% | -4.7 | -0.03 ± 0.01 | -0.03 ± 0.01 | -3.0 | n/a |
| FG3M | 1.37 | -0.05 ± 0.03 | -4% | -1.8 | -0.07 ± 0.01 | +0.02 ± 0.02 | -0.9 | n/a |
| TOV | 1.45 | -0.05 ± 0.03 | -3% | -1.8 | -0.07 ± 0.01 | +0.03 ± 0.02 | -0.0 | -2.4 |
| FGM | 4.48 | -0.50 ± 0.06 | -11% | -7.9 | -0.21 ± 0.04 | -0.28 ± 0.04 | -5.0 | -8.5 |
| FGA | 9.45 | -0.80 ± 0.13 | -9% | -6.3 | -0.46 ± 0.09 | -0.34 ± 0.08 | -3.7 | -6.7 |
| FTM | 1.93 | -0.06 ± 0.04 | -3% | -1.7 | -0.07 ± 0.02 | +0.01 ± 0.03 | +0.5 | -2.6 |
| FTA | 2.46 | -0.07 ± 0.05 | -3% | -1.6 | -0.10 ± 0.02 | +0.02 ± 0.04 | +0.7 | -2.4 |
| MIN | 24.86 | -1.36 ± 0.25 | -5% | -5.5 |  |  | -3.2 | -5.6 |
| FG% | 0.474 | -1.49 ± 0.24 pp |  | -6.2 |  |  | -5.3 | -6.1 |
| FT% | 0.786 | -0.47 ± 0.39 pp |  | -1.2 |  |  | -0.8 | -1.7 |
### 1b. Week-start projection (what the daily routine used that week), pooled; per-week bias (W1 `4bb561a` projections_2026_27.csv, W2 `f36d3ef` projections_2026_27.inseason.csv, W3 `8e1d8ae` projections_2026_27.inseason.csv, W4 `c42d75c` projections_2026_27.inseason.csv, W5 `9101ce4` projections_2026_27.inseason.csv, W6 `27f633b` projections_2026_27.inseason.csv, W7 `334566b` projections_2026_27.inseason.csv, W8 `fb9bd81` projections_2026_27.inseason.csv)
| stat | pooled bias ± SE | t | W1 | W2 | W3 | W4 | W5 | W6 | W7 | W8 |
|---|---|---|---|---|---|---|---|---|---|---|
| PTS | -0.75 ± 0.09 | -8.0 | -1.70 | -1.10 | -1.12 | -0.42 | -0.45 | -0.65 | -0.59 | -0.35 |
| REB | -0.29 ± 0.03 | -8.5 | -0.43 | -0.33 | -0.36 | -0.31 | -0.24 | -0.18 | -0.25 | -0.29 |
| AST | -0.13 ± 0.03 | -4.7 | -0.41 | -0.13 | -0.19 | -0.06 | -0.06 | -0.07 | -0.14 | -0.06 |
| STL | -0.05 ± 0.01 | -4.4 | +0.01 | -0.04 | -0.10 | -0.09 | -0.04 | -0.06 | -0.04 | -0.03 |
| BLK | -0.05 ± 0.01 | -5.7 | -0.05 | -0.07 | -0.05 | -0.01 | -0.07 | -0.06 | -0.03 | -0.05 |
| FG3M | -0.04 ± 0.02 | -2.6 | -0.19 | -0.05 | -0.09 | +0.04 | +0.01 | -0.09 | -0.03 | +0.00 |
| TOV | -0.05 ± 0.02 | -2.9 | +0.02 | -0.02 | -0.07 | -0.12 | -0.03 | -0.08 | -0.03 | -0.04 |
| FGM | -0.33 ± 0.03 | -9.5 | -0.73 | -0.48 | -0.50 | -0.25 | -0.15 | -0.22 | -0.25 | -0.18 |
| FGA | -0.52 ± 0.07 | -7.8 | -1.24 | -0.76 | -0.72 | -0.42 | -0.26 | -0.23 | -0.42 | -0.30 |
| FTM | -0.06 ± 0.02 | -2.3 | -0.05 | -0.10 | -0.03 | +0.03 | -0.15 | -0.12 | -0.05 | +0.01 |
| FTA | -0.07 ± 0.03 | -2.3 | -0.02 | -0.12 | -0.03 | -0.00 | -0.14 | -0.15 | -0.05 | -0.02 |
| MIN | -1.16 ± 0.13 | -8.7 | -2.27 | -1.54 | -1.52 | -1.05 | -0.82 | -0.93 | -0.90 | -0.72 |
| FG% | -1.12 ± 0.19 | -5.9 | -1.95 | -1.49 | -2.06 | -0.56 | -0.37 | -1.42 | -0.81 | -0.62 |
| FT% | -0.35 ± 0.30 | -1.2 | -1.86 | -0.50 | -0.51 | +1.35 | -1.85 | -0.12 | -0.48 | +0.85 |
### 2. Normal early-season miss (ESPN preseason projections, first 62 days of prior seasons)
| season | PTS | MIN | FG% pp |
|---|---|---|---|
| this season (ESPN component, 62 d) | -1.32 ± 0.18 | -1.46 ± 0.26 | -1.57 ± 0.26 |
| 2025-26 | -0.48 ± 0.19 | -1.50 ± 0.27 | -0.28 ± 0.26 |
| 2024-25 | -0.81 ± 0.18 | -1.07 ± 0.27 | -1.29 ± 0.25 |
League environment, first 62 days (season-end year):
| season | PTS/team-g | FG% | 3P% | TOV/team-g |
|---|---|---|---|---|
| 2027 | 112.7 | 0.461 | 0.356 | 14.3 |
| 2026 | 116.6 | 0.469 | 0.359 | 14.2 |
- **Rostered players** (179 on current rosters; selection leans positive): PTS -0.16 ± 0.25, MIN +0.51 ± 0.27, TOV +0.10 ± 0.04, FG% -1.19 ± 0.29
### 3. Heterogeneity (player-level WLS, weights = games, HC1; covariates tier, position, age, rookie, override, moved team, projected mpg, team projected-minute excess). ~20 tests shown: Bonferroni |t| > 3
| covariate | outcome | estimate | t |
|---|---|---|---|
| team_excess | MIN | -0.28 ± 0.07 | -4.1 |
| rookie | MIN | +4.15 ± 1.39 | +3.0 |
| override | MIN | -1.32 ± 0.54 | -2.4 |
| moved | MIN | -2.99 ± 1.00 | -3.0 |
| team_excess | PTS | -0.17 ± 0.05 | -3.6 |
| rookie | PTS | +3.65 ± 1.33 | +2.8 |
| override | PTS | -0.95 ± 0.35 | -2.7 |
| moved | PTS | -1.61 ± 0.53 | -3.1 |
| team_excess | value z | -0.08 ± 0.04 | -2.3 |
| rookie | value z | +1.74 ± 0.48 | +3.6 |
| override | value z | -0.80 ± 0.28 | -2.9 |
| rookie | FG% | -0.03 ± 0.01 | -2.4 |
| override | FG% | -0.01 ± 0.01 | -2.2 |
- Minutes residual by ADP tier: top50 -0.33 ± 0.28 (n=50); 51-150 +0.34 ± 0.35 (n=97); rest -2.43 ± 0.37 (n=243)
- Team projected minutes per game: SD 36, range 180–324 (should be ≈ 240)
### 4. Regression to the mean (slope of actual on projected; < 1 = too extreme)
value 0.96 ± 0.05, MIN 1.03 ± 0.04, PTS 1.00 ± 0.03, REB 0.92 ± 0.03, AST 0.91 ± 0.03, FG3M 0.91 ± 0.03, STL 0.95 ± 0.06, BLK 0.85 ± 0.05, TOV 0.98 ± 0.04
### 5. Availability (games played / team games − projected gp/82; healthy = no status, no injury window)
- preseason `d295766` all: -0.026 ± 0.015 (n=456); preseason `d295766` healthy: -0.008 ± 0.016 (n=383); current prior `bb6675b` all: +0.008 ± 0.014 (n=450); current prior `bb6675b` healthy: +0.026 ± 0.015 (n=377)
- Spread (healthy, p_cur): actual vs projected share by projected bucket: [0.00,0.55) 0.31 vs 0.47 (n=75); [0.55,0.70) 0.67 vs 0.62 (n=168); [0.70,0.80) 0.84 vs 0.74 (n=117); [0.80,1.01) 0.96 vs 0.83 (n=17). Age 33+: +0.044 ± 0.047 (n=41).
### 6. Minutes (≥ 4 games; preseason mpg → actual (in-season mpg))
- Gainers: Paul Reed DET 13.5→24.9 (21.7), Daniss Jenkins DET 20.2→31.5 (30.8), Darius Acuff Jr. SAC 26.8→36.7 (34.0), Ja'Kobe Walter TOR 22.2→31.4 (30.4), Sidy Cissoko POR 16.2→25.2 (23.8), Jamison Battle TOR 11.5→20.3 (21.7), Landry Shamet NYK 20.4→28.4 (28.6), Davion Mitchell MIA 27.3→35.3 (33.0), Yaxel Lendeborg GSW 24.3→31.9 (30.6), Tristan Da Silva ORL 22.6→30.0 (29.6)
- Losers: Cody Williams MIN 24.0→5.2 (12.6), Julian Reese NOP 22.1→5.2 (14.7), Drake Powell BRK 23.0→7.2 (16.2), Dorian Finney-Smith ATL 19.6→4.0 (12.6), Nick Richards MIA 18.0→2.6 (10.9), Bennedict Mathurin NOP 29.6→14.5 (18.8), Nique Clifford OKC 26.4→12.2 (17.6), Caleb Love PHI 19.7→6.0 (15.1), Deandre Ayton WAS 26.2→12.7 (16.6), Terance Mann NOP 23.6→10.2 (14.6)
- Losers projected ≥ 25 mpg: Bennedict Mathurin NOP 29.6→14.5 (18.8), Nique Clifford OKC 26.4→12.2 (17.6), Deandre Ayton WAS 26.2→12.7 (16.6), Bub Carrington WAS 28.0→15.0 (16.8), Nikola Vučević ORL 26.4→14.1 (21.1), Max Christie DAL 28.2→16.1 (17.1), Tim Hardaway Jr. MIA 26.4→14.3 (18.5)
- Teams (TVD = share of minutes allocated differently from projection; mean 0.27): UTA 0.41 (6% unproj.), OKC 0.40 (21% unproj.), SAC 0.37 (10% unproj.), WAS 0.36 (0% unproj.), BRK 0.35 (3% unproj.), IND 0.35 (4% unproj.), MEM 0.34 (1% unproj.), DAL 0.32 (9% unproj.); most stable: SAS 0.16, HOU 0.12, BOS 0.11
### 7. Value over/under (9-cat z per game vs preseason, ≥ 5 g)
- Over: Cooper Flagg +6.2, Stephen Curry +5.9, Caleb Martin +4.3, Cam Spencer +4.1, Daniss Jenkins +4.1, Davion Mitchell +4.0 / Under: Kyle Filipowski -7.6, Nikola Vučević -7.2 (rostered), Rudy Gobert -7.2 (rostered), Deandre Ayton -6.7, Bennedict Mathurin -6.7, Kevin Porter Jr. -6.6 (rostered)
### 8. Coverage + in-season model
- 110 players with minutes have no preseason row (7.3% of minutes); 0 still missing from the in-season file. Rostered without an in-season row: none. Top: trey-lyles 599m/29.0g, bennett-stirtz 569m/28.0g, allen-graves 562m/28.0g, aday-mara 546m/23.0g, terrence-shannon-jr 544m/22.0g, meleek-thomas 532m/24.0g
- In-season file (ros-proj-0.6.0+ros-avail-0.4+stat-shrink-0.1+minutes-0.2.0+pop-prior-0.1, as of 2026-12-21): median weight on observed per-minute rates: reb 0.56 vs M/(n0+M) 0.56; ast 0.65 vs M/(n0+M) 0.65; fga 0.72 vs M/(n0+M) 0.72; stl 0.28 vs M/(n0+M) 0.28. Minutes move 0.66 of the observed gap (≥ 4 g, |gap| > 3). 61 players at 0 GP after ≥ 3 team games; rostered among them: ['jimmy-butler'].
## League + simulator calibration
**Data basis:** 8 of 48 matchups Yahoo-final, the rest reconstructed (`*`: box scores × captured active lineup). Validation on 16 Yahoo-final team-weeks: 11 within ±1 on every raw stat; 1 category flip(s) in 8 matchup(s) (reconstructed vs Yahoo).
### Standings
| # | team | W-L-T | cats | weeks | all-won / all-lost cats |
|---|---|---|---|---|---|
| 8 | Ed's Extraordinary Team | 7-1-0 | 50-21-1 | W1 W 6-3 v2*, W2 W 6-2 v10*, W3 W 7-2 v3*, W4 W 7-2 v9*, W5 W 8-1 v5*, W6 W 5-4 v4*, W7 W 7-2 v6*, W8 L 4-5 v11* | - / - |
| 11 | Pledge Allegiance to the FLAGG | 7-1-0 | 43-29-0 | W1 W 5-4 v10*, W2 L 2-7 v3*, W3 W 6-3 v9*, W4 W 6-3 v5*, W5 W 7-2 v4*, W6 W 5-4 v6*, W7 W 7-2 v7*, W8 W 5-4 v8* | - / - |
| 1 | **Harrison's Best Team** | 6-2-0 | 44-28-0 | W1 W 6-3 v12, W2 L 3-6 v7, W3 W 6-3 v2, W4 W 6-3 v10, W5 W 5-4 v3, W6 W 7-2 v9, W7 W 7-2 v5, W8 L 4-5 v4 | - / - |
| 3 | Waiver Warrior | 5-3-0 | 41-30-1 | W1 W 6-3 v6*, W2 W 7-2 v11*, W3 L 2-7 v8*, W4 W 5-4 v12*, W5 L 4-5 v1, W6 W 7-2 v2*, W7 L 4-5 v10*, W8 W 6-2 v7* | - / - |
| 4 | Haagen Daz Center | 5-3-0 | 41-31-0 | W1 W 8-1 v9*, W2 W 6-3 v5*, W3 W 6-3 v7*, W4 L 4-5 v6*, W5 L 2-7 v11*, W6 L 4-5 v8*, W7 W 6-3 v12*, W8 W 5-4 v1 | - / ast |
| 7 | Andrew's Awesome Team | 4-4-0 | 35-36-1 | W1 W 5-4 v5*, W2 W 6-3 v1, W3 L 3-6 v4*, W4 W 6-3 v2*, W5 L 3-6 v6*, W6 W 8-1 v10*, W7 L 2-7 v11*, W8 L 2-6 v3* | - / - |
| 6 | Yeet | 4-4-0 | 35-37-0 | W1 L 3-6 v3*, W2 W 7-2 v9*, W3 W 6-3 v5*, W4 W 5-4 v4*, W5 W 6-3 v7*, W6 L 4-5 v11*, W7 L 2-7 v8*, W8 L 2-7 v12* | - / - |
| 10 | Christian's Bad Team | 3-5-0 | 33-38-1 | W1 L 4-5 v11*, W2 L 2-6 v8*, W3 W 7-2 v12*, W4 L 3-6 v1, W5 W 8-1 v2*, W6 L 1-8 v7*, W7 W 5-4 v3*, W8 L 3-6 v9* | - / - |
| 12 | Joshua's Excellent Team | 2-6-0 | 32-40-0 | W1 L 3-6 v1, W2 L 3-6 v2*, W3 L 2-7 v10*, W4 L 4-5 v3*, W5 W 6-3 v9*, W6 L 4-5 v5*, W7 L 3-6 v4*, W8 W 7-2 v6* | - / fg3m |
| 2 | Justin's Groovy Team | 2-6-0 | 27-45-0 | W1 L 3-6 v8*, W2 W 6-3 v12*, W3 L 3-6 v1, W4 L 3-6 v7*, W5 L 1-8 v10*, W6 L 2-7 v3*, W7 W 6-3 v9*, W8 L 3-6 v5* | - / - |
| 5 | Yes it’s a mess | 2-6-0 | 27-45-0 | W1 L 4-5 v7*, W2 L 3-6 v4*, W3 L 3-6 v6*, W4 L 3-6 v11*, W5 L 1-8 v8*, W6 W 5-4 v12*, W7 L 2-7 v1, W8 W 6-3 v2* | - / - |
| 9 | Jeffrey's Great Team | 1-7-0 | 22-50-0 | W1 L 1-8 v4*, W2 L 2-7 v6*, W3 L 3-6 v11*, W4 L 2-7 v8*, W5 L 3-6 v12*, W6 L 2-7 v1, W7 L 3-6 v2*, W8 W 6-3 v10* | - / pts reb |
- Week-review z variance (should be ≈ 1): fg_pct 0.84, ft_pct 1.23, fg3m 1.25, pts 1.35, reb 1.12, ast 1.27, stl 1.17, blk 1.08, tov 1.12
### Me: 6.0 wins vs 6.28 expected at week starts
| wk | opp | result | P(win) week-start / post-draft | exp cats → actual |
|---|---|---|---|---|
| 1 | Joshua's Excellent Team | 6-3 | 0.72 / 0.71 | 5.39 → 6.0 |
| 2 | Andrew's Awesome Team | 3-6 | 0.80 / 0.78 | 5.91 → 3.0 |
| 3 | Justin's Groovy Team | 6-3 | 0.65 / 0.69 | 5.17 → 6.0 |
| 4 | Christian's Bad Team | 6-3 | 0.83 / 0.81 | 5.97 → 6.0 |
| 5 | Waiver Warrior | 5-4 | 0.76 / 0.75 | 5.56 → 5.0 |
| 6 | Jeffrey's Great Team | 7-2 | 0.87 / 0.63 | 6.21 → 7.0 |
| 7 | Yes it’s a mess | 7-2 | 0.97 / 0.74 | 6.62 → 7.0 |
| 8 | Haagen Daz Center | 4-5 | 0.68 / 0.69 | 5.15 → 4.0 |
### Calibration (week-start sims W1 `4bb561a`, W2 `f36d3ef`, W3 `8e1d8ae`, W4 `c42d75c`, W5 `9101ce4`, W6 `27f633b`, W7 `334566b`, W8 `fb9bd81`; 10,000 sims)
- **Matchup P(win), n=48:** Brier 0.179 vs 0.212 if calibrated (coin flip 0.250); gap -0.033 ± 0.021. Favourites 66% predicted, 81% won (+15 ± 6 pp). Slope 1.71 (90% CI 0.87–3.78; > 1 underconfident).
- **Category P(win), n=432 in 48 clusters:** Brier 0.193 vs 0.205 (gap -0.012 ± 0.007); favourites 67.8% predicted vs 68.3% won (± 2.1 pp); slope 1.22 (90% CI 1.02–1.46, SE 0.13).
- Reliability (favourite prob → hit rate): 0.5-0.6 → 0.48 (n=132); 0.6-0.7 → 0.69 (n=123); 0.7-0.8 → 0.76 (n=111); 0.8-0.9 → 0.92 (n=49); 0.9-1.0 → 1.00 (n=17)
- Per category, favourites won vs predicted: fg_pct 71% vs 64%, ft_pct 56% vs 66%, fg3m 74% vs 67%, pts 71% vs 69%, reb 73% vs 73%, ast 81% vs 69%, stl 56% vs 67%, blk 72% vs 67%, tov 60% vs 68%
- Weekly totals vs sim (streaming on; 96 team-weeks; mean z ± SE [var z]): fg_pct -0.43 ± 0.09 [0.73], ft_pct +0.03 ± 0.10 [0.93], fg3m -0.09 ± 0.07 [0.53], pts -0.02 ± 0.08 [0.60], reb -0.07 ± 0.08 [0.66], ast +0.19 ± 0.08 [0.61], stl +0.07 ± 0.10 [1.05], blk -0.31 ± 0.08 [0.68], tov +0.36 ± 0.10 [0.95], games -0.10 ± 0.10 [0.95]. Games: -0.1/team-week
- Weekly totals vs sim (streaming off; 96 team-weeks; mean z ± SE [var z]): fg_pct -0.41 ± 0.08 [0.68], ft_pct -0.01 ± 0.09 [0.86], fg3m +0.16 ± 0.07 [0.52], pts +0.34 ± 0.08 [0.61], reb +0.33 ± 0.08 [0.67], ast +0.42 ± 0.08 [0.62], stl +0.38 ± 0.11 [1.09], blk -0.07 ± 0.09 [0.70], tov +0.64 ± 0.10 [0.96], games +0.73 ± 0.09 [0.86]. Games: +2.9/team-week
### Teams vs the post-draft sim (week-1 start `4bb561a`, streaming on; as-of sim `bb6675b` banks the real category records)
| # | team | cats | post-draft exp | diff ± SE | P(po) post-draft → as-of |
|---|---|---|---|---|---|
| 8 | Ed's Extraordinary Team | 50.5 | 37.4 | +13.1 ± 5.1 | 56% → 99% |
| 11 | Pledge Allegiance to the FLAGG | 43.0 | 34.0 | +9.0 ± 5.0 | 34% → 80% |
| 3 | Waiver Warrior | 41.5 | 36.3 | +5.2 ± 4.8 | 44% → 81% |
| 7 | Andrew's Awesome Team | 35.5 | 32.4 | +3.1 ± 4.9 | 22% → 34% |
| 4 | Haagen Daz Center | 41.0 | 39.3 | +1.7 ± 5.0 | 74% → 95% |
| 1 | Harrison's Best Team | 44.0 | 44.1 | -0.1 ± 4.6 | 91% → 96% |
| 10 | Christian's Bad Team | 33.5 | 34.6 | -1.1 ± 4.8 | 45% → 32% |
| 6 | Yeet | 35.0 | 36.6 | -1.6 ± 5.0 | 52% → 48% |
| 12 | Joshua's Excellent Team | 32.0 | 34.2 | -2.2 ± 5.0 | 49% → 22% |
| 5 | Yes it’s a mess | 27.0 | 33.7 | -6.7 ± 4.8 | 51% → 8% |
| 2 | Justin's Groovy Team | 27.0 | 35.2 | -8.2 ± 4.8 | 46% → 4% |
| 9 | Jeffrey's Great Team | 22.0 | 34.3 | -12.3 ± 5.0 | 37% → 1% |
- Mean t² across teams 1.90 (1 if the sim's spread is right; ± 0.41).
- Validation details: W1 #1 max|err| 1 flips ['pts'], W1 #12 max|err| 24 flips ['pts'], W2 #1 max|err| 0, W2 #7 max|err| 1, W3 #1 max|err| 1, W3 #2 max|err| 1, W4 #1 max|err| 0, W4 #10 max|err| 2, W5 #1 max|err| 10, W5 #3 max|err| 0, W6 #1 max|err| 0, W6 #9 max|err| 8, W7 #1 max|err| 13, W7 #5 max|err| 1, W8 #1 max|err| 1, W8 #4 max|err| 0
## Rival moves
Outputs in `moves/` (moves.csv, summary.json, signals_pool.csv; 2026-12-14..2026-12-20); interpret per the weekly-audit skill §2.

## Provenance
Preseason `d295766` (2026-10-18 22:01:27 +0000); as-of `bb6675b`; week starts W1 `4bb561a`, W2 `f36d3ef`, W3 `8e1d8ae`, W4 `c42d75c`, W5 `9101ce4`, W6 `27f633b`, W7 `334566b`, W8 `fb9bd81`; 10,000 sims; runtime 242 s. Estimates are **fitted** on this season's sample (SEs as stated); small samples early in the season. 
