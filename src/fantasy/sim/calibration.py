"""Fitted simulator constants (docs/research/sim_calibration.md, 2026-10-18).

Data: NocturneBear/NBA-Data-2010-2024 regular-season box scores (2010-11..2023-24, incl. DNP rows) and the
sumitrodatta Basketball-Reference mirror (player totals 2011-2026). Values are for "rostered" players
(>= 24 projected or realised minutes per game), the population a 12-team league rosters. SEs are cluster
bootstraps (by player or by season, see the note).

These are simulator-only. The per-game noise variance is NOT here: it lives in fantasy.model.noise and is shared
with the draft valuation and optimizer.
"""

from __future__ import annotations

# Season-level projection error of the baseline projection method, out of sample (targets 2014-2024,
# rostered n = 1828 player-seasons; player-cluster bootstrap SE). Log scale for the factors; FG%/FT% in
# percentage points / 100. Sampling noise of a season mean is removed.
VOL_SD = 0.21  # common volume factor, fitted 0.207 (0.006) pooled over rostered players
STAT_SD = {  # stat-specific factor on top of the volume factor (equal-loading one-factor model)
    "fga": 0.15,  # 0.153 (0.006)
    "fta": 0.28,  # 0.284 (0.008)
    "fg3m": 0.37,  # 0.366 (0.019)
    "reb": 0.05,  # 0.053 (0.019)
    "ast": 0.24,  # 0.236 (0.007)
    "stl": 0.06,  # 0.061 (0.024)
    "blk": 0.18,  # 0.181 (0.013)
    "tov": 0.16,  # 0.163 (0.008)
}
FG_PCT_SD = 0.025  # 0.025 (0.001)
FT_PCT_SD = 0.039  # 0.039 (0.002)
# The error shrinks with projected minutes (n = 918 / 910 / 1319 player-seasons; SE in brackets):
# (min projected mpg, vol_sd, fg_pct_sd, ft_pct_sd), first match wins. Used when the projections carry `mpg`.
ERROR_BY_MPG = [
    (30.0, 0.153, 0.022, 0.038),  # vol 0.153 (0.008), FG 0.022 (0.001), FT 0.038 (0.003)
    (24.0, 0.247, 0.027, 0.041),  # vol 0.247 (0.008), FG 0.027 (0.001), FT 0.041 (0.002)
    (0.0, 0.330, 0.033, 0.049),  # 15-24 mpg: vol 0.330 (0.009), FG 0.033 (0.002), FT 0.049 (0.003)
]

# In-season shrink of the season-level error above (season-sim-0.11.0, T-033). With g games played this season, the
# in-season projection's error VARIANCE is the preseason one x k(g) = min(1, c * (floor + (1 - floor) * n0 / (n0 + g)))
# per component (c, n0 games, floor): "vol" = the common volume factor; each factor stat = its TOTAL variance
# (vol^2 + stat sd^2; the engine gives the stat-specific factor whatever the volume factor leaves); FG%, FT%.
# FITTED out of sample on 2024-25 + 2025-26 (ESPN box scores; production updater `inseason.update_projections`,
# ros-proj-0.5.0 with population prior and league offset off, run weekly on a project_core + ESPN 50/50 prior; target =
# rest of season; posterior >= 15 mpg; 765 player-seasons): volume-weighted ratio of the excess squared error (over game
# noise) to the sim's own preseason variance, by games played, then WLS of the curve; player-season cluster bootstrap
# (200). scripts/sim_calibration/inseason_error_weighted.py -> report_inseason_error.json; sim_calibration.md section 9.
# Per-stat k is NOT flat (3PM 0.22 vs STL 0.74 at >= 5 games), hence one curve per stat. n0 and floor are poorly
# identified one by one ("n.i." = not identified); the sd ratio is not. FT%: n0 not identified, i.e. in practice a
# constant sd x0.79-0.81 after the first game. Next-week check (--horizon 7, report_inseason_error_h7.json) agrees
# except STL (k 1.07 (0.15): no shrink). It never shrinks to zero (roles, injuries and trades keep coming). Applies only
# to in-season files (`inseason_version`); population-prior rows and unknown ids keep k = 1.
INSEASON_ERROR_SHRINK: dict[str, tuple[float, float, float]] = {  # component: (c, n0 games, floor)
    "vol": (0.754, 3.42, 0.367),  # c 0.75 (0.06), n0 3.4 (1.2), floor 0.37 (0.06); sd x0.59 (0.03) at 20 g; k(>=5 g) 0.36 (0.03)
    "fga": (0.665, 2.92, 0.372),  # c 0.67 (0.05), n0 2.9 (1.2), floor 0.37 (0.05); sd x0.55 (0.02) at 20 g; k(>=5 g) 0.32 (0.02)
    "fta": (0.665, 2.96, 0.539),  # c 0.67 (0.08), n0 3.0 (1.8), floor 0.54 (0.10); sd x0.63 (0.03) at 20 g; k(>=5 g) 0.41 (0.04)
    "fg3m": (0.354, 9.63, 0.421),  # c 0.35 (0.03), n0 9.6 (8.5), floor 0.42 (0.13); sd x0.47 (0.02) at 20 g; k(>=5 g) 0.23 (0.02)
    "reb": (0.586, 3.04, 0.548),  # c 0.59 (0.05), n0 3.0 (2.1), floor 0.55 (0.09); sd x0.60 (0.02) at 20 g; k(>=5 g) 0.36 (0.03)
    "ast": (0.611, 7.79, 0.320),  # c 0.61 (0.06), n0 7.8 (3.5), floor 0.32 (0.10); sd x0.56 (0.02) at 20 g; k(>=5 g) 0.33 (0.03)
    "stl": (1.023, 18.36, 0.405),  # c 1.02 (0.13), n0 18.4 (48.8), floor 0.40 (0.28); sd x0.84 (0.04) at 20 g; k(>=5 g) 0.74 (0.07)
    "blk": (0.545, 28.05, 0.404),  # c 0.54 (0.06), n0 28.1 (59.5), floor 0.40 (0.32); sd x0.64 (0.03) at 20 g; k(>=5 g) 0.42 (0.04)
    "tov": (0.825, 6.32, 0.437),  # c 0.83 (0.07), n0 6.3 (6.4), floor 0.44 (0.12); sd x0.69 (0.03) at 20 g; k(>=5 g) 0.50 (0.05)
    "fg_pct": (0.900, 53.66, 0.083),  # c 0.90 (0.10), n0 53.7 (55.9), floor 0.08 (0.26); sd x0.82 (0.05) at 20 g; k(>=5 g) 0.72 (0.09)
    "ft_pct": (0.732, 2.49, 0.837),  # c 0.73 (0.09), n0 2.5 (n.i.), floor 0.84 (0.28); sd x0.79 (0.05) at 20 g; k(>=5 g) 0.62 (0.08)
}

# Game-to-game variance: fantasy.model.noise (one model shared by the draft and the simulator, noise-var-1.0).
# The constant-CV alternatives (GAME_CV_POOLED here, GAME_CV_PRIOR/GAME_CV_FITTED in model.lines) were deleted;
# git history keeps them.

# Correlation of team weekly noise given games, in the simulator's noise order (simulator-only: the draft
# objective, expected category wins, is a sum of per-category marginals, which correlation does not change). "fgm"/"ftm" stand for makes
# given attempts (fgm - p * fga). Covariance-pooled within-player game-level correlation (150,100 player-games;
# season-cluster bootstrap SE <= 0.01).
NOISE_ORDER = ["fga", "fgm", "fta", "ftm", "fg3m", "reb", "ast", "stl", "blk", "tov"]
NOISE_CORR = [
    [1.000, 0.081, 0.192, 0.011, 0.364, 0.317, 0.142, 0.138, 0.082, 0.064],
    [0.081, 1.000, 0.051, -0.003, 0.392, 0.007, 0.030, 0.035, 0.015, 0.041],
    [0.192, 0.051, 1.000, 0.034, 0.041, 0.173, 0.067, 0.076, 0.049, 0.061],
    [0.011, -0.003, 0.034, 1.000, 0.004, 0.000, 0.013, 0.004, 0.001, 0.006],
    [0.364, 0.392, 0.041, 0.004, 1.000, 0.074, 0.062, 0.048, 0.028, 0.044],
    [0.317, 0.007, 0.173, 0.000, 0.074, 1.000, 0.157, 0.063, 0.116, 0.118],
    [0.142, 0.030, 0.067, 0.013, 0.062, 0.157, 1.000, 0.100, 0.041, 0.072],
    [0.138, 0.035, 0.076, 0.004, 0.048, 0.063, 0.100, 1.000, 0.030, 0.065],
    [0.082, 0.015, 0.049, 0.001, 0.028, 0.116, 0.041, 0.030, 1.000, 0.034],
    [0.064, 0.041, 0.061, 0.006, 0.044, 0.118, 0.072, 0.065, 0.034, 1.000],
]

IL_REP_AVAILABILITY = 0.84  # fitted, docs/research/il_replacement.md "Fit of il_rep_availability"

# Net extra games per team-week beyond the roster itself (season-sim-0.10.0, T-024), as a share of adds_per_week x
# games_per_add per 7 days. FITTED on 84 team-weeks of league 44495, weeks 1-7 of 2026-27: the value that closes the gap between
# simulated and counted games: 0.22 (0.19 on weeks 1-3, 0.24 on weeks 4-7; SE ~0.06 by week). Not a pure streaming rate:
# it absorbs missed lineup days and availability errors, so refit it when either changes (the 0.5 prior was 3.8 +- 0.4
# games too high). scripts/sim_calibration/banked_backtest.py; docs/research/season_simulator.md "Banked results".
STREAM_USAGE = 0.22

# Return of a player who is listed out (season-sim-0.10.0, engine `_current_absence_days`): P(back at his team's k-th game from
# today | not back before), rows = team games missed in a row so far (RETURN_STREAKS, lower bounds), columns = k
# (RETURN_GAMES, lower bounds). FITTED on 1,917 player-mornings (183 players, 2026-10-24..12-13; SE 0.02-0.03), scripts/sim_calibration/listed_out_return.py.
RETURN_STREAKS = (0, 2, 3, 8)
RETURN_GAMES = (1, 2, 3, 6, 11)
RETURN_HAZARD: tuple[tuple[float, ...], ...] = (
    (0.230, 0.229, 0.108, 0.090, 0.048),
    (0.116, 0.090, 0.089, 0.109, 0.031),
    (0.115, 0.105, 0.114, 0.077, 0.035),
    (0.061, 0.055, 0.047, 0.035, 0.019),
)
