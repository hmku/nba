"""In-season (rest-of-season) projection update. See docs/research/inseason_updates.md.

The preseason projections (data/processed/projections_2026_27.csv: per-game line + gp/gp_sd) are the prior; ESPN box
scores to date (`fantasy data fetch-boxscores`, data/raw/espn_boxscores/) are the evidence. Two fitted updates:

1. Availability (ros-avail-*): the share of his team's REMAINING games UP TO THE FANTASY-SEASON END (Mar 21, 2027 =
   the NBA's last day - 21 days; the NBA's last 3 weeks are outside the fantasy season) a player plays, from the prior
   share p0 = gp/82, the observed share o = played/k after k team games, the current run of missed games (injuries
   come in spells, so an ongoing absence predicts more absence; an iid Beta-binomial update ignores that and
   over-reacts to a hot start) and the share of games he was listed in the box score but did not play (`dnp`: mostly
   coach's decisions, ~20% injury/illness/suspension reasons). Per checkpoint k a weighted OLS on 2011-2026 player
   timelines (scripts/inseason_model/fit_availability.py); between checkpoints mean and variance are interpolated
   linearly in k. For k < EARLY_K the update (mean and variance) is damped toward the prior by k / EARLY_K (a PRIOR:
   history's early absences include undeclared preseason injuries, which production handles with injury windows).
2. Per-game stats (stat-shrink-*): observed rates shrunk toward the prior with stat-specific stabilisation constants
   (counting stats per minute in minutes; FG%/FT% in attempts), fitted on 2012-2022
   (scripts/inseason_model/fit_stats.py).
3. Minutes per game (minutes-*, fantasy.model.minutes, default since ros-proj-0.5.0): regressions on EWMAs of minutes
   in games played (initialised at the prior) and the prior, fitted on 2010-11..2024-25 and tested on 2025-26
   (docs/research/minutes_model.md). `mpg` = the rest-of-season model (B); `mpg_next5` = the next-5-games model (A,
   for lineup / streaming consumers: scale the per-game counting stats by mpg_next5 / mpg; per-minute rates and
   percentages are the same). `minutes_model="shrink"` restores the old equal-weight shrink (n0 = STAT_N0['mpg']
   games) and the ros-proj-0.4.0 version string; there mpg_next5 = mpg.

4. Players who play without a prior row (pop-prior-*, default since ros-proj-0.6.0): a population per-minute prior
   shrunk toward their games with STAT_N0 x POP_N0_MULT, flagged `prior_source = population` (low confidence).
5. League-level offsets (league-offset-*, ros-proj-0.7.0, T-025; BUILT, NOT ADOPTED: off by default, opt in with
   league_offset=True / `--league-offset`): before step 2 the prior of every
   projection row is rescaled per stat by the league ratio actual / prior over all games played so far (FGA, REB, BLK
   per minute; FG% from makes / attempts; shrunk toward 1 by its sampling noise vs the fitted cross-season spread tau).
   Other stats are estimated and reported in the meta but not applied. Not adopted because rostered-quality PTS error
   worsens in past seasons and the selection / tau are in-sample (docs section 2c).

Output keeps the projections schema so every consumer works unchanged; `gp` becomes a RATE, not a count: 82 x the
expected share of remaining (fantasy-season) team games played, i.e. consumers use gp / 82 as the per-game
probability of playing; `gp_sd` is its sd on the same scale. Counts are separate columns: `ros_team_games` /
`ros_games` (remaining team games / expected games through the fantasy-season end), `fantasy_gp_exp` (played +
ros_games) and `season_gp_exp` (the 82-game season total: played + share x all remaining NBA team games). `status`
is refreshed (ESPN injury feed; a silent feed keeps a preseason injury while its games_missed window lasts; without
a feed it is cleared once a preseason-injured player is back); `playoff_mult` is renormalised to the remaining
calendar. Season-to-date columns are added (gp_preseason, games_played, team_games, missed_streak, ...).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from fantasy.model.minutes import MINUTES_MODEL_VERSION, default_params, model_meta, project_mpg
from fantasy.model.team_minutes import TEAM_MINUTES_VERSION, TeamMinutesParams
from fantasy.model.team_minutes import constrain as constrain_team_minutes

ROS_AVAIL_VERSION = "ros-avail-0.4"
STAT_SHRINK_VERSION = "stat-shrink-0.1"
LEAGUE_OFFSET_VERSION = "league-offset-0.1"
# rest-of-season projection model (distinct from fantasy.inseason.INSEASON_VERSION, the in-season analysis tools)
MINUTES_MODELS = ("ewma", "shrink")


def inseason_model_version(minutes_model: str = "ewma", population_prior: bool = True,
                           team_minutes: bool = False, league_offset: bool = False) -> str:
    """Version of the rest-of-season projections. 0.5.0: mpg from the recency-weighted minutes models (minutes-*) +
    the mpg_next5 column; "shrink" reproduces 0.4.0 (equal-weight mpg shrink). 0.6.0: rows for every player who
    played without a projection row (pop-prior-*, T-023); `+team-min-*` when the team minute budget (T-022) is on.
    0.7.0: league-level stat offsets applied to the prior before the per-player shrink (league-offset-*, T-025).
    population_prior=False (ewma, no offsets) reproduces the 0.5.0 string; league_offset=False the 0.6.0 one."""
    if minutes_model == "shrink":
        v = f"ros-proj-0.4.0+{ROS_AVAIL_VERSION}+{STAT_SHRINK_VERSION}"
    elif minutes_model == "ewma":
        head = "ros-proj-0.7.0" if league_offset else "ros-proj-0.6.0" if population_prior else "ros-proj-0.5.0"
        v = f"{head}+{ROS_AVAIL_VERSION}+{STAT_SHRINK_VERSION}+{MINUTES_MODEL_VERSION}"
    else:
        raise ValueError(f"unknown minutes_model {minutes_model!r}; choose from {MINUTES_MODELS}")
    if population_prior:
        v += f"+{POP_PRIOR_VERSION}"
    if league_offset:
        v += f"+{LEAGUE_OFFSET_VERSION}"
    if team_minutes:
        v += f"+{TEAM_MINUTES_VERSION}"
    return v


SEASON_GAMES = 82
FANTASY_END_DAYS = 21  # the fantasy season (playoffs end Mar 21, 2027) ends 21 days before the NBA's last day (Apr 11)
FANTASY_TEAM_GAMES = 70  # team games through the fantasy end when no schedule is given (2026-27: 68-71 per team)
# PRIOR (not fitted): for k < EARLY_K team games the fitted update is damped toward the prior by k / EARLY_K. The fit
# population's early absences include undeclared preseason injuries (no injury info in history), so the fitted first-game
# moves (p0 0.72: play game 1 -> 62.4, miss -> 35.7 on the 82 scale) are too large for players known to be healthy.
# OOS on 2025-26 (scripts/inseason_model/report_avail.json, "update_damped"): costs 0.64 +- 0.27 games RMSE at k = 1,
# 0.17 +- 0.21 at k = 2, gains 0.16 +- 0.15 at k = 3 -- on a population that still contains those undeclared injuries.
EARLY_K = 5
GTD_EXPECTED_MISSED = 1.0  # PRIOR: games a preseason day-to-day (gtd) player is expected to miss at the start
RETURN_SD_PER_GAME = 0.15  # projections.py: gp_sd += 0.15 x games_missed (return-timing uncertainty), kept in-season
PLAYOFF_CALENDAR_SHARE = 3 / 20  # = lines.PLAYOFF_CALENDAR_SHARE: how consumers decode playoff_mult
GP_SD_FLOOR = 0.5  # gp_sd 0 would make consumers substitute their default sd (sim engine: 12)
INJURY_FEED_MAX_AGE_DAYS = 3
INJURY_FEED_MIN_AGE_DAYS = -1  # feed fetched (ET date) the morning after as_of = yesterday's games: allowed
# early moves either way are flagged low-confidence in the meta (a review threshold, not a fitted quantity)
LOW_CONF_MAX_K, LOW_CONF_DGP = EARLY_K, 4.0
ENTRY_GRACE = 5  # listed within his first team's first 5 games -> on the roster since opening night
FEATURES = ["const", "p0", "o", "log_streak", "all_missed", "dnp"]

# --- availability, FITTED (scripts/inseason_model/report_avail.json, production_model): per checkpoint k >= 1
# Rhat = const + p0*p0 + o*o + log_streak*log1p(streak) + all_missed*[x=0] + dnp*(dnp/k) - level(p0), where
# level(p0) = const_0 + (p0_0 - 1) p0 is the k = 0 fit (the prior's level vs the timeline share, no out-of-sample
# support, so removed: k = 0 deploys the prior itself and the change after games is information only);
# k = 1: o, streak, all_missed are collinear with x (min-norm fit, predictions exact);
# var(R - Rhat) = a * Rhat (1 - Rhat) + c / remaining + d * log1p(streak) (NNLS); k = 0 uses the prior's sd.
ROS_AVAIL_COEF: dict[int, dict[str, float]] = {
    0: {'const': 0.0365, 'p0': 1.0165, 'o': 0.0, 'log_streak': 0.0, 'all_missed': 0.0, 'dnp': 0.0},
    1: {'const': 0.1069, 'p0': 0.6991, 'o': 0.2013, 'log_streak': -0.0654, 'all_missed': -0.0944, 'dnp': 0.1714},
    2: {'const': -0.0681, 'p0': 0.6532, 'o': 0.4152, 'log_streak': 0.0353, 'all_missed': 0.0086, 'dnp': 0.1537},
    3: {'const': -0.0426, 'p0': 0.6331, 'o': 0.4069, 'log_streak': 0.0234, 'all_missed': -0.0123, 'dnp': 0.143},
    5: {'const': 0.0303, 'p0': 0.6112, 'o': 0.3539, 'log_streak': -0.0321, 'all_missed': -0.004, 'dnp': 0.1171},
    10: {'const': 0.1439, 'p0': 0.5316, 'o': 0.3099, 'log_streak': -0.066, 'all_missed': -0.0193, 'dnp': 0.0239},
    15: {'const': 0.2141, 'p0': 0.4761, 'o': 0.2877, 'log_streak': -0.0746, 'all_missed': -0.047, 'dnp': -0.0571},
    20: {'const': 0.2422, 'p0': 0.4306, 'o': 0.3002, 'log_streak': -0.08, 'all_missed': -0.0464, 'dnp': -0.0885},
    30: {'const': 0.2915, 'p0': 0.3649, 'o': 0.3112, 'log_streak': -0.093, 'all_missed': -0.0558, 'dnp': -0.1344},
    40: {'const': 0.3616, 'p0': 0.2945, 'o': 0.305, 'log_streak': -0.1161, 'all_missed': -0.0149, 'dnp': -0.1844},
    50: {'const': 0.3895, 'p0': 0.2362, 'o': 0.3256, 'log_streak': -0.1307, 'all_missed': 0.0703, 'dnp': -0.1287},
    60: {'const': 0.6047, 'p0': 0.1232, 'o': 0.1994, 'log_streak': -0.1927, 'all_missed': 0.1643, 'dnp': -0.2499},
}  # fmt: skip
ROS_AVAIL_VAR: dict[int, dict[str, float]] = {
    0: {'a': 0.2993, 'c': 0.0, 'd': 0.0},
    1: {'a': 0.2312, 'c': 0.0, 'd': 0.0266},
    2: {'a': 0.2281, 'c': 0.0, 'd': 0.0208},
    3: {'a': 0.2291, 'c': 0.0, 'd': 0.0177},
    5: {'a': 0.2274, 'c': 0.0, 'd': 0.0157},
    10: {'a': 0.2182, 'c': 0.0, 'd': 0.0152},
    15: {'a': 0.2198, 'c': 0.0, 'd': 0.0146},
    20: {'a': 0.2279, 'c': 0.0, 'd': 0.0122},
    30: {'a': 0.2518, 'c': 0.0, 'd': 0.0094},
    40: {'a': 0.263, 'c': 0.0, 'd': 0.0098},
    50: {'a': 0.2926, 'c': 0.0, 'd': 0.0102},
    60: {'a': 0.3393, 'c': 0.0, 'd': 0.01},
}  # fmt: skip
ROS_AVAIL_FIT: dict[str, str] = {
    "target": "share of remaining team games played through the fantasy-season end (NBA last day - 21 days)",
    "data": "player timelines 2011-2026 excl. 2020-21 (NocturneBear box scores to 2024, ESPN 2025-26); opening-night "
            "rosters not injured coming in; n=59386 checkpoints",
    "oos": "fit 2011-2024, test 2025-26: RMSE remaining (fantasy-season) games update/damped/static/iid-beta-binomial "
           "k=1 15.22/15.86/16.44/15.37, k=3 15.11/14.95/16.15/16.27, "
           "k=10 13.34/13.34/14.9/15.38, k=30 9.28/9.28/11.07/10.46",
    "report": "scripts/inseason_model/report_avail.json",
}

# --- per-game stats: stabilisation constants n0 (FITTED, scripts/inseason_model/report_stats.json)
STAT_N0: dict[str, float] = {'mpg': 5.2, 'reb': 433.2, 'ast': 288.8, 'stl': 1398.6, 'blk': 635.7, 'tov': 687.5, 'fg3m': 379.6, 'fga': 205.8, 'fta': 493.9, 'fg_pct': 398.0, 'ft_pct': 115.9}  # fmt: skip
STAT_N0_SE: dict[str, float] = {'mpg': 0.4, 'reb': 29.9, 'ast': 18.3, 'stl': 124.7, 'blk': 68.4, 'tov': 42.1, 'fg3m': 26.0, 'fga': 10.2, 'fta': 28.3, 'fg_pct': 30.1, 'ft_pct': 10.9}  # fmt: skip
STAT_N0_UNITS = {"mpg": "games", "fg_pct": "fga", "ft_pct": "fta"}  # every other stat: minutes
RATE_STATS = ["fga", "fta", "fg3m", "reb", "ast", "stl", "blk", "tov"]
COUNT_COLS = ["min", "pts", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "reb", "ast", "stl", "blk", "tov"]
STATS = ["fgm", "fga", "ftm", "fta", "fg3m", "pts", "reb", "ast", "stl", "blk", "tov"]

# --- population prior (pop-prior-*) for players who play without a projection row (call-ups, signings, fringe
# players outside the 450-row preseason file). FITTED on ESPN 2024-25 + 2025-26 box scores: players who played and
# were neither in the production-like prior (project_core + ESPN blend, 450 rows) nor in ESPN's preseason projections
# (2024-25: 137 players, 7.3% of minutes; 2025-26: 152, 9.9%). Pooled per-minute rates and percentages, mpg in games
# played and the sd across players of the share of games played after the first appearance. Rolling-origin backtest
# (inseason_updates.md "Players without a projection row", leave-one-season-out priors, 926 player-checkpoints):
# POP_N0_MULT = 0.25 (observed stats shrunk toward this prior with STAT_N0 x 0.25: the prior is a population mean,
# not a player projection) is best in both seasons (9-cat z RMS 1.72 vs 1.83 at x1, -0.11 +- 0.01; x0.1 1.73,
# x0.05 1.79, observed only 2.18). "share" = 0.50 is CALIBRATED in-sample on both seasons (mean residual of
# remaining games +0.04 +- 0.6; the raw share after the first appearance, 0.36 / 0.43, under-predicted by 2.1 games).
POP_PRIOR_VERSION = "pop-prior-0.1"
POP_PRIOR: dict[str, float] = {
    "mpg": 14.9, "fga": 0.3047, "fta": 0.0640, "fg3m": 0.0453, "reb": 0.1732, "ast": 0.0918, "stl": 0.0340,
    "blk": 0.0212, "tov": 0.0496, "fg_pct": 0.447, "ft_pct": 0.746, "share": 0.50, "share_sd": 0.28,
}  # fmt: skip
POP_N0_MULT = 0.25
POP_SOURCE = "inseason_population_prior"
INSEASON_MODEL_VERSION = inseason_model_version("ewma")  # the default (league offsets off) (no team budget: see DEFAULT_TEAM_MINUTES)
POP_N0: dict[str, float] = {k: v * POP_N0_MULT if k != "mpg" else v for k, v in STAT_N0.items()}


_SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def _name_key(name: str) -> tuple[str, str]:
    """(normalised full name without suffixes, last name) for id-mismatch checks."""
    from fantasy.data.ids import slugify

    parts = [w for w in slugify(str(name)).split("-") if w and w not in _SUFFIX]
    return "-".join(parts), (parts[-1] if parts else "")


def possible_id_mismatches(pop: pd.DataFrame, unlisted: pd.DataFrame) -> list[str]:
    """Warnings for population rows that may be a projected-but-never-listed player under another id: same
    normalised name (suffixes dropped), or same last name and team. Such a pair means the box-score id and the
    projection id disagree (fix with an alias in fantasy.data.ids.ALIASES)."""
    if pop.empty or unlisted.empty:
        return []
    keys = {r.player_id: (_name_key(r.name), str(r.team)) for r in unlisted.itertuples()}
    out = []
    for r in pop.itertuples():
        (full, last), team = _name_key(r.name), str(r.team)
        for pid, ((f2, l2), t2) in keys.items():
            if full == f2 or (last and last == l2 and team == t2):
                out.append(f"possible id mismatch: population row {r.player_id} ({r.name}, {team}) vs unlisted "
                           f"projected {pid} ({t2}); add an alias in fantasy.data.ids.ALIASES if same player")
    return out


def population_rows(pg: pd.DataFrame, known: set[str], positions: dict[str, str] | None = None) -> pd.DataFrame:
    """Prior rows (projections schema) for players who played in `pg` (cleaned box-score rows, `played` set) but are
    not in `known`: POP_PRIOR per-game line (rates x mpg), team / name from his latest box-score row."""
    played = pg[pg["played"] & ~pg["player_id"].astype(str).isin(known)]
    if played.empty:
        return pd.DataFrame()
    last = played.sort_values(["game_date", "game_id"]).groupby("player_id").tail(1).set_index("player_id")
    m = POP_PRIOR["mpg"]
    line = {s: POP_PRIOR[s] * m for s in RATE_STATS}
    line["fgm"] = POP_PRIOR["fg_pct"] * line["fga"]
    line["ftm"] = POP_PRIOR["ft_pct"] * line["fta"]
    line["pts"] = 2 * line["fgm"] + line["fg3m"] + line["ftm"]
    name = last["player_name"] if "player_name" in last else pd.Series(last.index, index=last.index)
    rows = pd.DataFrame({
        "player_id": last.index.astype(str), "name": name.astype(str).to_numpy(),
        "team": last["team"].astype(str).to_numpy(),
        "positions": [(positions or {}).get(p, "") for p in last.index],
        "gp": round(POP_PRIOR["share"] * SEASON_GAMES, 1), "gp_sd": round(POP_PRIOR["share_sd"] * SEASON_GAMES, 1),
        "mpg": m, **{s: round(v, 3) for s, v in line.items()},
        "status": "healthy", "source": POP_SOURCE, "playoff_mult": 1.0, "prior_source": "population",
    })
    return rows.sort_values("player_id").reset_index(drop=True)


# ----------------------------------------------------------------------------------------------- availability
def _level(p0: np.ndarray) -> np.ndarray:
    c = ROS_AVAIL_COEF[0]
    return c["const"] + (c["p0"] - 1.0) * p0


def _knot(k: int, p0, sd0, o, streak, x, dnp_share, rem) -> tuple[np.ndarray, np.ndarray]:
    """Deployed mean and variance of the remaining share at fitted checkpoint k (k = 0: the prior)."""
    if k == 0:
        return p0, sd0**2
    c = ROS_AVAIL_COEF[k]
    raw = (c["const"] + c["p0"] * p0 + c["o"] * o + c["log_streak"] * np.log1p(streak)
           + c["all_missed"] * (x == 0) + c["dnp"] * dnp_share)
    mu = np.clip(raw - _level(p0), 0.0, 1.0)
    v = ROS_AVAIL_VAR[k]
    var = v["a"] * mu * (1 - mu) + v["c"] / np.maximum(rem, 1) + v["d"] * np.log1p(streak)
    return mu, np.maximum(var, 1e-6)


def ros_availability(p0, sd0, k, x, streak, dnp, rem) -> tuple[np.ndarray, np.ndarray]:
    """Expected share of remaining team games played and its sd (arrays, one entry per player).

    p0, sd0: prior share (gp / 82) and its sd; k: team games on the player's timeline so far; x: games played;
    streak: games missed in a row up to now; dnp: missed games he was dressed for; rem: remaining team games.
    k = 0 returns (p0, sd0); between the fitted checkpoints mean and variance are interpolated linearly in k (the
    player's own observed shares o = x/k and dnp/k are used at both neighbouring checkpoints); beyond the last
    checkpoint the last is used. For k < EARLY_K both are then damped toward (p0, sd0^2) by k / EARLY_K.
    dnp: listed in the box score without minutes -- mostly coach's decisions, but ~20% of such rows carry an
    injury/illness/suspension reason; the historical fit has no reason field, so production does not split it.
    """
    p0, sd0, k, x, streak, dnp, rem = (np.atleast_1d(np.asarray(v, float))
                                       for v in (p0, sd0, k, x, streak, dnp, rem))
    grid = sorted(ROS_AVAIL_COEF)
    kk = np.minimum(k, grid[-1])
    hi = np.searchsorted(grid, kk, side="left")
    lo = np.maximum(hi - 1, 0)
    o = np.where(k > 0, x / np.maximum(k, 1), p0)
    dnp_share = np.where(k > 0, dnp / np.maximum(k, 1), 0.0)
    mu, var = np.empty_like(p0), np.empty_like(p0)
    for i in range(len(p0)):
        g_lo, g_hi = grid[lo[i]], grid[hi[i]]
        args = tuple(a[i:i + 1] for a in (p0, sd0, o, streak, x, dnp_share, rem))
        m_lo, v_lo = _knot(g_lo, *args)
        m_hi, v_hi = _knot(g_hi, *args)
        w = 0.0 if g_hi == g_lo else (kk[i] - g_lo) / (g_hi - g_lo)
        mu[i] = (1 - w) * m_lo[0] + w * m_hi[0]
        var[i] = (1 - w) * v_lo[0] + w * v_hi[0]
    # early damping (EARLY_K, a prior): mean and variance move from the prior's by k / EARLY_K, so one game neither
    # swings the mean by ~13 games (82 scale) nor collapses the sd from the preseason value
    e = np.minimum(k / EARLY_K, 1.0)
    mu = p0 + e * (mu - p0)
    var = sd0**2 + e * (var - sd0**2)
    return np.clip(mu, 0.0, 1.0), np.sqrt(np.maximum(var, 1e-6))


def player_timeline(listings: pd.DataFrame, schedules: dict[str, pd.DataFrame], start_team: str | None) -> pd.DataFrame:
    """The team games a player was on the roster for, in order, with `played`.

    listings: his box-score rows (game_id, game_date, team, played), any order (`listed` in the output: he is in that
    game's box score; a missed game that is listed is mostly a coach's decision, but ~20% carry an injury, illness or
    suspension reason in ESPN 2025-26); schedules: team -> that team's
    completed games (game_id, game_date) in date order; start_team: the team he was on before the first game
    (preseason projection team in production, the previous season's team in the historical fit). Rules (also used to
    build the history): a stint on his first team starts at its game 1 if it is `start_team` or he is listed within
    its first ENTRY_GRACE games, else at his first listing; a later team's stint starts at his first listing for it
    and ends the previous stint; the last stint runs to the newest completed game. No listings: every game of
    `start_team` is missed.
    """
    cols = ["game_id", "game_date", "team", "played", "listed"]
    if listings is None or listings.empty:
        s = schedules.get(str(start_team))
        if s is None:
            return pd.DataFrame(columns=cols)
        return s[["game_id", "game_date"]].assign(team=start_team, played=False, listed=False).reset_index(drop=True)
    li = listings.sort_values(["game_date", "game_id"])
    stint_id = (li["team"] != li["team"].shift()).cumsum()
    segs: list[pd.DataFrame] = []
    for j, (_, st) in enumerate(li.groupby(stint_id, sort=True)):
        team = st["team"].iloc[0]
        s = schedules.get(team)
        if s is None or s.empty:
            continue
        s = s.reset_index(drop=True)
        first_date = st["game_date"].iloc[0]
        first_pos = int(np.searchsorted(s["game_date"].to_numpy(), first_date, side="left"))
        if j == 0 and (team == start_team or first_pos < ENTRY_GRACE):
            first_pos = 0
        if segs:
            segs[-1] = segs[-1][segs[-1]["game_date"] < first_date]
        segs.append(s.iloc[first_pos:][["game_id", "game_date"]].assign(team=team))
    if not segs:
        return pd.DataFrame(columns=cols)
    tl = pd.concat(segs, ignore_index=True)
    played = set(li.loc[li["played"].astype(bool), "game_id"].astype(str))
    tl["played"] = tl["game_id"].astype(str).isin(played)
    tl["listed"] = tl["game_id"].astype(str).isin(set(li["game_id"].astype(str)))  # in the box score, any minutes
    return tl[cols]


def timeline_features(tl: pd.DataFrame) -> tuple[int, int, int, int]:
    """(k team games, x played, current streak of missed games, dnp = missed games he was listed in the box for)."""
    p = tl["played"].to_numpy(bool)
    k = len(p)
    hits = np.flatnonzero(p)
    streak = k if len(hits) == 0 else k - 1 - int(hits[-1])
    listed = tl["listed"].to_numpy(bool) if "listed" in tl else np.zeros(k, bool)
    return k, int(p.sum()), streak, int((listed & ~p).sum())


# ----------------------------------------------------------------------------------------------------- stats
def shrink_line(prior: pd.Series, tot: pd.Series, g: float, mpg: float | None = None,
                n0: dict[str, float] | None = None) -> dict[str, float]:
    """Posterior per-game line from the prior per-game line (`prior`: mpg + STATS) and season-to-date totals
    (`tot`: COUNT_COLS) over `g` games played. Makes come from shrunk percentages x shrunk attempts; PTS is the
    prior's points-per-scoring identity applied to the shrunk makes (2 FGM + 3PM + FTM, rescaled like the sim).
    mpg: projected minutes per game (the minutes model); None = the equal-weight shrink with n0 = STAT_N0['mpg'].
    Per-minute rates are shrunk the same way either way. n0: stabilisation constants (default STAT_N0)."""
    n0 = n0 or STAT_N0
    mpg_p = float(prior.get("mpg", 0.0) or 0.0)
    M = float(tot.get("min", 0.0))
    if mpg is None:
        mpg_o = M / g if g > 0 else mpg_p
        mpg = (n0["mpg"] * mpg_p + g * mpg_o) / (n0["mpg"] + g)
    out: dict[str, float] = {"mpg": mpg}
    for s in RATE_STATS:
        r_p = float(prior[s]) / mpg_p if mpg_p > 0 else 0.0
        r_o = float(tot.get(s, 0.0)) / M if M > 0 else r_p
        out[s] = (n0[s] * r_p + M * r_o) / (n0[s] + M) * mpg
    for pct, make, att in (("fg_pct", "fgm", "fga"), ("ft_pct", "ftm", "fta")):
        p_p = float(prior[make]) / float(prior[att]) if float(prior[att]) > 0 else 0.0
        a_o = float(tot.get(att, 0.0))
        p_o = float(tot.get(make, 0.0)) / a_o if a_o > 0 else p_p
        p = (n0[pct] * p_p + a_o * p_o) / (n0[pct] + a_o) if n0[pct] + a_o > 0 else p_p
        out[make] = p * out[att]
    raw_prior = 2 * float(prior["fgm"]) + float(prior["fg3m"]) + float(prior["ftm"])
    ratio = float(prior["pts"]) / raw_prior if raw_prior > 0 else 1.0
    out["pts"] = (2 * out["fgm"] + out["fg3m"] + out["ftm"]) * ratio
    return out


# ------------------------------------------------------------------------------------------ league offsets
# league-offset-*, T-025: the preseason prior can miss the whole league's level (2026-27: FG% -1.1 pp, scoring down;
# docs/research/inseason_updates.md section 2c). The per-player shrink pulls every player toward his own prior, so a
# league-wide miss persists in the posterior with the prior's weight n0 / (n0 + M). Before that shrink the prior is
# rescaled per stat by a league ratio = sum(actual) / sum(prior rate x actual minutes) over every game played by a
# projected player (FG% / FT%: makes / (prior % x actual attempts), i.e. percentages from makes and attempts), itself
# shrunk toward 1 with weight tau^2 / (tau^2 + se^2) (se clustered by player).
OFFSET_STATS = [*RATE_STATS, "fg_pct", "ft_pct"]
OFFSET_PCT = {"fg_pct": ("fgm", "fga"), "ft_pct": ("ftm", "fta")}
# tau = sd of the league-level ratio around 1 across seasons, FITTED (method of moments, sampling variance removed) on
# ESPN preseason projections vs bbref season totals 2021-22..2025-26, 5 seasons (fit_league_offset.py,
# report_league_offset.json); a different prior (ESPN, not ours) than production's: a proxy for the spread.
LEAGUE_OFFSET_TAU: dict[str, float] = {'fga': 0.0104, 'fta': 0.0591, 'fg3m': 0.0456, 'reb': 0.0096, 'ast': 0.0309, 'stl': 0.0361, 'blk': 0.0654, 'tov': 0.029, 'fg_pct': 0.0102, 'ft_pct': 0.0287}  # fmt: skip
# stats whose offset is APPLIED when league_offset is on (others estimated, reported only): SELECTED IN-SAMPLE on the
# rolling-origin backtests
# (this season weeks 2-8, ESPN prior 2024-25 / 2025-26): FGA, FG%, REB, BLK do not worsen all-player player-week RMSE
# in any of the three; FTA, FT%, STL, TOV, AST, 3PM do. Even these four worsen >= 24 mpg PTS (section 2c: not adopted).
LEAGUE_OFFSET_APPLIED = ("fga", "reb", "blk", "fg_pct")
LEAGUE_OFFSET_CLIP = (0.85, 1.15)  # safety bound on an applied ratio (not fitted; the fitted ratios are well inside)


def league_offsets(prior: pd.DataFrame, played: pd.DataFrame, tau: dict[str, float] | None = None,
                   applied: tuple[str, ...] | None = None) -> dict[str, dict]:
    """League-level ratio actual / prior per OFFSET_STATS from games played to date.

    prior: player_id, mpg, STATS (per-game line; rows with mpg <= 0 are ignored); played: box-score rows of games
    PLAYED (player_id, COUNT_COLS). Rates are compared at actual minutes (prior per-minute rate x minutes), so the
    minutes model's errors do not enter; FG% / FT% compare makes with prior % x actual attempts. Per stat: raw ratio,
    its se (ratio estimator, clustered by player), weight tau^2 / (tau^2 + se^2), the applied ratio
    1 + weight x (raw - 1) clipped to LEAGUE_OFFSET_CLIP, and the sample (players, games). Stats not in `applied`
    (default LEAGUE_OFFSET_APPLIED) are reported with ratio 1 (`applied` False)."""
    tau = tau or LEAGUE_OFFSET_TAU
    applied = LEAGUE_OFFSET_APPLIED if applied is None else applied
    pj = prior.drop_duplicates("player_id").set_index("player_id")
    mpg = pd.to_numeric(pj["mpg"], errors="coerce").fillna(0.0)
    pj = pj[mpg > 0]
    d = played[played["player_id"].isin(pj.index)]
    out: dict[str, dict] = {}
    for s in OFFSET_STATS:
        if s in OFFSET_PCT:
            mk, at = OFFSET_PCT[s]
            att = pd.to_numeric(pj[at], errors="coerce").fillna(0.0)
            pct = pd.to_numeric(pj[mk], errors="coerce").fillna(0.0) / att.where(att > 0)
            pct = pct.reindex(d["player_id"]).to_numpy()
            ok = np.isfinite(pct)  # players without prior attempts have no prior % to compare with
            exp = np.where(ok, pct, 0.0) * d[at].to_numpy(float)
            act = np.where(ok, d[mk].to_numpy(float), 0.0)
        else:
            rate = pd.to_numeric(pj[s], errors="coerce").fillna(0.0) / pj["mpg"].astype(float)
            exp = rate.reindex(d["player_id"]).to_numpy() * d["min"].to_numpy(float)
            act = d[s].to_numpy(float)
        g = pd.DataFrame({"pid": d["player_id"].to_numpy(), "a": act, "e": exp}).groupby("pid").sum()
        A, E, n = float(g["a"].sum()), float(g["e"].sum()), len(g)
        if E <= 0 or n < 2:
            out[s] = {"raw": 1.0, "se": None, "weight": 0.0, "ratio": 1.0, "tau": tau[s],
                      "players": n, "games": len(d), "applied": s in applied}
            continue
        raw = A / E
        se = float(np.sqrt(n / (n - 1) * float(((g["a"] - raw * g["e"]) ** 2).sum())) / E)
        w = tau[s] ** 2 / (tau[s] ** 2 + se**2)
        ratio = float(np.clip(1.0 + w * (raw - 1.0), *LEAGUE_OFFSET_CLIP)) if s in applied else 1.0
        out[s] = {"raw": round(raw, 5), "se": round(se, 5), "weight": round(w, 4), "ratio": round(ratio, 5),
                  "tau": tau[s], "players": n, "games": len(d), "applied": s in applied}
    return out


def apply_league_offsets(df: pd.DataFrame, offsets: dict[str, dict],
                         mask: pd.Series | np.ndarray | None = None) -> pd.DataFrame:
    """The prior rescaled by the league ratios (rows in `mask`, default all): per-minute rates x ratio (mpg unchanged),
    makes = (prior % x ratio) x rescaled attempts (capped at attempts), 3PM capped at FGM, PTS from the makes with the
    row's own scoring ratio pts / (2 FGM + 3PM + FTM), as in shrink_line."""
    out = df.copy()
    m = np.ones(len(out), bool) if mask is None else np.asarray(mask, bool)
    c = {s: float(offsets.get(s, {}).get("ratio", 1.0)) for s in OFFSET_STATS}
    f = {s: pd.to_numeric(out[s], errors="coerce").fillna(0.0).to_numpy(float) for s in STATS}
    raw = 2 * f["fgm"] + f["fg3m"] + f["ftm"]
    pts_ratio = np.where(raw > 0, f["pts"] / np.where(raw > 0, raw, 1.0), 1.0)
    new = dict(f)
    for s in RATE_STATS:
        new[s] = f[s] * c[s]
    for pct, (mk, at) in OFFSET_PCT.items():
        new[mk] = np.minimum(f[mk] * c[at] * c[pct], new[at])
    new["fg3m"] = np.minimum(new["fg3m"], new["fgm"])
    new["pts"] = np.where(raw > 0, pts_ratio * (2 * new["fgm"] + new["fg3m"] + new["ftm"]), f["pts"])
    for s in STATS:
        if not np.allclose(new[s], f[s]):  # untouched stats keep their exact prior values
            out[s] = np.where(m, np.round(new[s], 3), f[s])
    return out


# -------------------------------------------------------------------------------------------------- update
@dataclass(frozen=True)
class UpdateSummary:
    as_of: str
    players: int
    updated: int
    max_team_games: int
    warnings: list[str] = field(default_factory=list)
    unlisted: list[str] = field(default_factory=list)  # projected, team played >= 3 games, never in a box score
    unmatched: list[str] = field(default_factory=list)  # played in a box score, no projection row
    team_minutes: dict = field(default_factory=dict)  # team budget report (team_minutes.constrain), if applied
    population_summary: str = ""  # "population rows: N (top by mpg: ...)"
    league_offsets: dict = field(default_factory=dict)  # stat -> league_offsets() entry (empty = off)


def playoff_mult_remaining(m: np.ndarray, s_rem: float, s_season: float) -> np.ndarray:
    """Playoff-week availability multiplier relative to the REMAINING-season average.

    `m` is relative to the full-season average with playoff share `s_season`; keeping the ratio of playoff-week to
    other-week availability fixed, rho = m (1 - s) / (1 - s m) and m_rem = rho / (s_rem rho + 1 - s_rem)
    (m_rem = m at s_rem = s; 1 once only playoff weeks remain)."""
    m = np.asarray(m, float)
    rho = m * (1 - s_season) / np.maximum(1 - s_season * m, 1e-9)
    return rho / (s_rem * rho + 1 - s_rem)


def update_projections(prior: pd.DataFrame, player_games: pd.DataFrame, team_games: pd.DataFrame, as_of: str,
                       games_missed: dict[str, float] | None = None, skip_window: dict[str, float] | None = None,
                       injuries: pd.DataFrame | None = None, playoff_share_remaining: float | None = None,
                       playoff_share_season: float | None = None,
                       fantasy_games: dict[str, int] | None = None,
                       minutes_model: str = "ewma", population_prior: bool = True,
                       positions: dict[str, str] | None = None,
                       team_minutes: TeamMinutesParams | None = None,
                       league_offset: bool = False) -> tuple[pd.DataFrame, UpdateSummary]:
    """Rest-of-season projections as of `as_of` (ISO date, games on that date included).

    minutes_model: "ewma" (default, fantasy.model.minutes: recency-weighted, from his minutes in games played in date
    order) or "shrink" (the pre-0.5.0 equal-weight shrink of season mpg toward the prior). Per-minute rates are shrunk
    toward the prior in minutes either way; players without a game played keep the prior line.

    fantasy_games: team -> its scheduled games through the fantasy-season end (`fantasy_season_games`; default
    FANTASY_TEAM_GAMES); remaining = that minus the team's completed games, so games later on `as_of` itself that are
    not final yet still count as remaining. This is the window the availability model was fitted on.

    prior: preseason projections (player_id, team, gp, gp_sd, mpg, STATS, status, ...); player_games / team_games: the
    ESPN ingester's tables (regular-season rows used). Players without box-score rows keep their prior stats; their
    availability is updated from their team's games (all missed).

    games_missed: preseason `games_missed` overrides (player_id -> m opening games expected out; the preseason gp is
    gp_healthy x (82 - m) / 82, gp_sd = sd_healthy + 0.15 m). Missing those games is not news: the update uses the
    healthy prior gp x 82 / (82 - m), skips the window (the first m team games, or up to his first game if he returns
    earlier), excludes the window's remaining games from the expected remaining games and keeps the return-timing
    sd 0.15 x (games of the window still to come). skip_window: the same window skip WITHOUT rescaling the prior
    (preseason day-to-day players, GTD_EXPECTED_MISSED, a prior). The historical fit had no preseason injury info.
    injuries: current feed (player_id, status, injury_note) -> `status`/`injury_note` (absent = healthy, except that a
    preseason injury status is kept while its games_missed / skip window still has games to come and he has not
    played); without it a preseason out/gtd is cleared once the player has played and is not in a missed streak.
    playoff_share_remaining / _season: fantasy-playoff share of the remaining / full calendar -> `playoff_mult`
    renormalised to the remaining-season average (playoff_mult_remaining).

    population_prior (T-023, pop-prior-*): every player who played in the box scores without a prior row gets one,
    from POP_PRIOR (per-minute rates, percentages, mpg, availability share), shrunk toward his observed games with
    STAT_N0 x POP_N0_MULT; his timeline starts at his first listing (or game 1 if listed within ENTRY_GRACE games).
    Such rows have `source` = POP_SOURCE and `prior_source` = "population" (every other row: "projection"): low
    confidence. positions: player_id -> positions for those rows (e.g. data/manual/positions_overrides.csv).
    team_minutes (T-022, team-min-*): rescale each team's rest-of-season mpg so sum(ros_share x mpg) meets the team
    budget (fantasy.model.team_minutes); per-minute rates unchanged, counting stats and mpg_next5 scale with mpg.
    league_offset (T-025, league-offset-*): before the per-player shrink, the prior of every projection row
    (prior_source = projection; population rows keep POP_PRIOR) is rescaled by the league ratios actual / prior
    estimated from all games played so far by projected players (league_offsets / apply_league_offsets); players
    without a game get the rescaled prior too. The offsets are in UpdateSummary.league_offsets.
    """
    if minutes_model not in MINUTES_MODELS:
        raise ValueError(f"unknown minutes_model {minutes_model!r}; choose from {MINUTES_MODELS}")
    games_missed, skip_window = games_missed or {}, skip_window or {}
    tg = team_games[(team_games["regular_season"].astype(bool)) & (team_games["game_date"].astype(str) <= as_of)]
    tg = tg.assign(game_id=tg["game_id"].astype(str), game_date=tg["game_date"].astype(str))
    schedules = {t: d.sort_values(["game_date", "game_id"])[["game_id", "game_date"]].reset_index(drop=True)
                 for t, d in tg.groupby("team")}
    pg = player_games[(player_games["regular_season"].astype(bool))
                      & (player_games["game_date"].astype(str) <= as_of)].copy()
    pg["game_id"] = pg["game_id"].astype(str)
    pg["game_date"] = pg["game_date"].astype(str)
    pg[COUNT_COLS] = pg[COUNT_COLS].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    pg["played"] = pg["played"].astype(bool) & (pg["min"] > 0)
    pg = pg[pg["player_id"].astype(str).str.len() > 0].reset_index(drop=True)
    warnings: list[str] = []
    # canonical-id collisions: two ESPN players whose names map to one slug would merge into one timeline
    ids = pg.get("espn_player_id", pd.Series("", index=pg.index)).fillna("").astype(str)
    n_ids = ids[ids.str.len() > 0].groupby(pg["player_id"]).nunique()
    if (n_ids > 1).any():
        warnings.append(f"player_id collisions (one slug, several ESPN players; their rows are merged, one row per "
                        f"game kept): {', '.join(sorted(n_ids[n_ids > 1].index)[:15])}")
    pg = pg.sort_values("min", ascending=False).drop_duplicates(["game_id", "player_id"])
    by_player = dict(tuple(pg.groupby("player_id")))
    df = prior.copy().reset_index(drop=True)
    for c in ("gp", "gp_sd", "mpg", *STATS):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    if "status" not in df:
        df["status"] = ""
    df["prior_source"] = "projection"
    new_ids: set[str] = set()
    if population_prior:
        pop = population_rows(pg, set(df["player_id"].astype(str)), positions)
        if len(pop):
            new_ids = set(pop["player_id"])
            for c in pop.columns.difference(df.columns):
                df[c] = "" if pop[c].dtype == object else np.nan
            df = pd.concat([df, pop.reindex(columns=df.columns)], ignore_index=True)
            for c in ("gp", "gp_sd", "mpg", *STATS):
                df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    offsets: dict[str, dict] = {}
    if league_offset:
        proj_rows = (df["prior_source"] == "projection").to_numpy()
        offsets = league_offsets(df[proj_rows], pg[pg["played"]])
        df = apply_league_offsets(df, offsets, proj_rows)
    rows = []
    for r in df.itertuples(index=False):
        mine = by_player.get(r.player_id)
        tl = player_timeline(mine, schedules, None if r.player_id in new_ids else str(r.team))
        k_all, x_all, streak_all, dnp_all = timeline_features(tl)
        m_gm = float(games_missed.get(r.player_id, 0.0) or 0.0)
        m = m_gm or float(skip_window.get(r.player_id, 0.0) or 0.0)
        first_play = int(np.argmax(tl["played"].to_numpy(bool))) if x_all else k_all
        w = int(min(np.ceil(m), first_play, k_all))  # expected-out games already elapsed (uninformative)
        k, x, streak, dnp = timeline_features(tl.iloc[w:])
        team_now = str(tl["team"].iloc[-1]) if len(tl) else str(r.team)
        n_team = len(schedules.get(team_now, []))
        rem_nba = max(SEASON_GAMES - n_team, 0)  # every remaining NBA game (season_gp_exp)
        n_fant = fantasy_games.get(team_now, FANTASY_TEAM_GAMES) if fantasy_games else FANTASY_TEAM_GAMES
        rem = max(int(n_fant) - n_team, 0)  # remaining fantasy-season games (the fitted target's window)
        left = 0.0 if x_all else min(max(0.0, m - k_all), rem)  # expected-out games still to come
        gp_h = min(float(r.gp) * SEASON_GAMES / max(SEASON_GAMES - m_gm, 1.0), 80.0) if m_gm else float(r.gp)
        # healthy prior sd (preseason: gp_sd = sd_healthy + 0.15 m, see RETURN_SD_PER_GAME), on the share scale
        # chosen so that before any game the output reproduces the preseason gp_sd exactly
        sd_h0 = max(float(r.gp_sd) - RETURN_SD_PER_GAME * m_gm, 0.0) / (SEASON_GAMES - m_gm if m_gm else 82.0)
        rows.append({"k": k, "x": x, "streak": streak, "dnp": dnp, "k_all": k_all, "x_all": x_all,
                     "streak_all": streak_all, "dnp_all": dnp_all, "rem": rem, "rem_nba": rem_nba, "left": left,
                     "p0": min(max(gp_h / 82, 0.0), 1.0), "sd0": sd_h0,
                     "team_now": team_now, "listed_any": mine is not None and len(mine) > 0, "m": m})
    feat = pd.DataFrame(rows)
    rem = feat["rem"].to_numpy(float)
    avail = rem - feat["left"].to_numpy(float)
    mu_h, sd_h = ros_availability(feat["p0"], feat["sd0"], feat["k"], feat["x"], feat["streak"], feat["dnp"],
                                  np.maximum(avail, 1))
    frac = np.where(rem > 0, avail / np.maximum(rem, 1), 0.0)
    mu = mu_h * frac
    sd = sd_h * frac + RETURN_SD_PER_GAME * feat["left"].to_numpy(float) / np.maximum(rem, 1)
    out = df.copy()
    out["gp_preseason"], out["gp_sd_preseason"] = df["gp"], df["gp_sd"]
    out["team_games"], out["games_played"] = feat["k_all"], feat["x_all"]
    out["missed_streak"], out["dnp_dressed"] = feat["streak_all"], feat["dnp_all"]
    out["ros_team_games"] = feat["rem"]  # remaining team games through the fantasy-season end
    out["ros_share"] = np.round(mu, 4)
    out["ros_games"] = np.round(mu * rem, 1)
    out["fantasy_gp_exp"] = np.round(feat["x_all"] + mu * rem, 1)  # games in the fantasy season (to Mar 21)
    # the 82-game season total (same share applied to every remaining NBA game; the fit does not cover the last weeks)
    out["season_gp_exp"] = np.round(feat["x_all"] + mu_h * np.maximum(feat["rem_nba"].to_numpy(float) - feat["left"]
                                                                      .to_numpy(float), 0.0), 1)
    out["gp"] = np.round(mu * SEASON_GAMES, 1)  # a RATE: 82 x per-game play probability, not a count
    out["gp_sd"] = np.maximum(np.round(sd * SEASON_GAMES, 1), GP_SD_FLOOR)
    moved = feat["team_now"] != df["team"].astype(str)
    out.loc[moved, "team"] = feat.loc[moved, "team_now"]
    # status: current injury feed, else clear a preseason out/gtd once he is back
    out["status_preseason"] = df["status"]
    if injuries is not None:
        st = injuries.drop_duplicates("player_id").set_index("player_id")
        feed = out["player_id"].map(st["status"])
        # a silent feed does not clear a preseason injury whose expected-out window still has games to come
        pre = df["status"].fillna("").astype(str)
        keep = feed.isna() & (feat["left"] > 0) & ~pre.isin(["", "healthy"])
        out["status"] = feed.fillna("healthy").where(~keep, pre)
        if "injury_note" in st:
            note = out["player_id"].map(st["injury_note"]).fillna("")
            if "injury_note" in df:
                note = note.where(~keep, df["injury_note"].fillna("").astype(str))
            out["injury_note"] = note
    else:
        back = df["status"].isin(["out", "gtd"]) & (feat["x_all"] > 0) & (feat["streak_all"] == 0)
        out.loc[back, "status"] = "healthy"
    if playoff_share_remaining is not None and "playoff_mult" in out:
        pm = pd.to_numeric(out["playoff_mult"], errors="coerce").fillna(1.0).to_numpy()
        out["playoff_mult_preseason"] = pm
        s_season = playoff_share_season if playoff_share_season is not None else PLAYOFF_CALENDAR_SHARE
        out["playoff_mult"] = np.round(playoff_mult_remaining(pm, playoff_share_remaining, s_season), 4)
    updated = 0
    out["mpg_next5"] = df["mpg"]
    for i, r in df.iterrows():
        mine = by_player.get(r["player_id"])
        if mine is None or not mine["played"].any():
            continue
        played = mine[mine["played"]].sort_values(["game_date", "game_id"])
        mins = played["min"].to_numpy(float)
        mpg = project_mpg(mins, float(r["mpg"]), default_params("ros")) if minutes_model == "ewma" else None
        n0 = POP_N0 if r["player_id"] in new_ids else None
        line = shrink_line(r, played[COUNT_COLS].sum(), float(len(played)), mpg=mpg, n0=n0)
        line["mpg_next5"] = (project_mpg(mins, float(r["mpg"]), default_params("next5")) if minutes_model == "ewma"
                             else line["mpg"])
        line["fg3m"] = min(line["fg3m"], line["fgm"])
        for c, v in line.items():
            out.at[i, c] = round(v, 3)
        updated += 1
    if team_minutes is not None:
        out, tm_report = constrain_team_minutes(out, mu, team_minutes, extra_mpg_cols=("mpg_next5",))
        for c in ("mpg", "mpg_next5", *STATS):
            out[c] = out[c].astype(float).round(3)
        warnings += [] if tm_report["teams"] else ["team minute budget: no team with enough projected players"]
    else:
        tm_report = {}
    out["inseason_as_of"] = as_of
    out["inseason_version"] = inseason_model_version(minutes_model, population_prior, team_minutes is not None,
                                                     league_offset)
    team_n = {t: len(s) for t, s in schedules.items()}
    unlisted = sorted(out.loc[~feat["listed_any"] & (feat["m"] == 0)
                              & (df["team"].map(team_n).fillna(0) >= 3), "player_id"])
    unmatched = sorted(new_ids) if population_prior else sorted(
        {p for p in pg.loc[pg["played"], "player_id"] if p not in set(df["player_id"])})
    pop_summary = ""
    if new_ids:
        pr = out[out["player_id"].isin(new_ids)].sort_values("mpg", ascending=False)
        pop_summary = (f"population rows: {len(pr)} (top by mpg: "
                       + ", ".join(f"{r.player_id} {r.mpg:.1f}" for r in pr.head(5).itertuples()) + ")")
        warnings += possible_id_mismatches(out[out["player_id"].isin(new_ids)], out[out["player_id"].isin(unlisted)])
    summary = UpdateSummary(as_of=as_of, players=len(out), updated=updated,
                            max_team_games=int(max(team_n.values(), default=0)), warnings=warnings,
                            unlisted=unlisted, unmatched=unmatched, team_minutes=tm_report,
                            population_summary=pop_summary, league_offsets=offsets)
    return out, summary


# ---------------------------------------------------------------------------------------------------- write
def _sha(path) -> str:
    import hashlib
    from pathlib import Path

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


STILL_OUT_FILE = "still_out_2026_27.csv"


def load_injury_feed(as_of: str) -> tuple[pd.DataFrame | None, str]:
    """Current ESPN injury report (`fantasy data fetch-injuries`) as (player_id, status, injury_note), or None when it
    is missing or older than INJURY_FEED_MAX_AGE_DAYS before `as_of`; plus a note for the meta.

    Age is in US Eastern calendar days (the box scores' dates): fetched_at is UTC, so an evening fetch is already the
    next UTC day. A feed fetched the morning after `as_of` (age -1: as_of = yesterday's games) is accepted; a feed
    fetched 2+ days after `as_of` is refused (backfill: it would leak the future)."""
    from datetime import date, datetime

    from fantasy.data.boxscores import ET
    from fantasy.data.injuries import model_status, parse_espn
    from fantasy.data.provenance import RAW_DIR, read_provenance

    path = RAW_DIR / "espn" / "injuries.json"
    if not path.exists():
        return None, "no injury feed (run `fantasy data fetch-injuries`): preseason status kept unless back"
    raw = str((read_provenance(path) or {}).get("fetched_at") or "")
    fetched = ""
    if raw:
        try:
            ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            fetched = (ts.astimezone(ET) if ts.tzinfo else ts).date().isoformat()
        except ValueError:
            fetched = raw[:10]
    age = (date.fromisoformat(as_of) - date.fromisoformat(fetched)).days if fetched else None
    if age is None or not INJURY_FEED_MIN_AGE_DAYS <= age <= INJURY_FEED_MAX_AGE_DAYS:
        return None, f"injury feed fetched {fetched or '?'} is stale for {as_of}: preseason status kept unless back"
    inj = parse_espn(path)
    if inj.empty:
        return inj.assign(status=[], injury_note=[]), f"injury feed {fetched}: empty"
    still = load_still_out(as_of)
    inj["status"] = [model_status(a, b) for a, b in zip(inj["status"], inj["fantasy_status"], strict=True)]
    inj["injury_note"] = (inj["injury"].astype(str) + ": " + inj["comment"].astype(str).str[:120]).str.strip(": ")
    feed, note = inj[["player_id", "status", "injury_note"]], f"injury feed fetched {fetched}"
    still = still[~still["player_id"].isin(feed["player_id"])]  # the feed's own row wins
    if not still.empty:
        feed = pd.concat([feed, still], ignore_index=True)
        note += f"; still out by manual overlay ({STILL_OUT_FILE}): {', '.join(still['player_id'])}"
    return feed, note


def load_still_out(as_of: str) -> pd.DataFrame:
    """Manual overlay (player_id, status, injury_note) of injured players the ESPN feed dropped, active while
    `as_of` <= `until`. ESPN and Yahoo blank a player on a G League rehab assignment (Leonard, 2026-12-14); read as
    "healthy", his missed games get spread over the whole season in the simulator instead of one current spell."""
    from fantasy.model.projections import load_manual

    df = load_manual(STILL_OUT_FILE)
    cols = ["player_id", "status", "injury_note"]
    if df.empty or "until" not in df.columns:
        return pd.DataFrame(columns=cols)
    return df.loc[df["until"].str.strip() >= as_of, cols].reset_index(drop=True)


def playoff_share_remaining(as_of: str) -> tuple[float, float]:
    """(fantasy-playoff share of the NBA games after `as_of`, share of the whole season) from the NBA schedule."""
    from datetime import date, timedelta

    from fantasy.data.provenance import RAW_DIR
    from fantasy.league.settings import load_settings
    from fantasy.model.projections import (
        _raw,  # noqa: F401  (keeps the raw-dir convention in one place)
    )

    sched = pd.read_csv(RAW_DIR / "bbref_schedule" / "nba_2027_games.csv")
    end = date.fromisoformat(load_settings().playoff_end_date)
    start = end - timedelta(days=20)
    d = pd.to_datetime(sched["date"]).dt.date
    in_po = (d >= start) & (d <= end)
    after = d > date.fromisoformat(as_of)
    s_rem = float((in_po & after).sum() / max(after.sum(), 1))
    return s_rem, float(in_po.mean())


def fantasy_season_games(end: str | None = None) -> dict[str, int]:
    """team -> its scheduled games through the fantasy-season end (default: the league's playoff_end_date,
    Mar 21, 2027 = the NBA's last day - FANTASY_END_DAYS) from the NBA schedule."""
    from fantasy.data.provenance import RAW_DIR
    from fantasy.league.settings import load_settings

    sched = pd.read_csv(RAW_DIR / "bbref_schedule" / "nba_2027_games.csv")
    s = sched[sched["date"].astype(str) <= (end or load_settings().playoff_end_date)]
    return {str(t): int(n) for t, n in pd.concat([s["home"], s["visitor"]]).value_counts().items()}


def write_inseason(as_of: str, season: int = 2027, prior_path=None, out_path=None,
                   minutes_model: str = "ewma", population_prior: bool = True,
                   team_minutes: TeamMinutesParams | None = None, league_offset: bool = False) -> dict:
    """Read the preseason projections and the season's ESPN box scores, write the rest-of-season projections
    (default data/processed/projections_2026_27.inseason.csv, the default `load_projections()` file from then on)
    and a .meta.json next to them. Returns the meta dict (+ the biggest availability movers)."""
    import json
    import subprocess
    from pathlib import Path

    from fantasy.data.boxscores import (
        load_player_games,
        load_team_games,
        player_games_path,
        team_games_path,
    )
    from fantasy.league.settings import REPO_ROOT, load_settings
    from fantasy.model.lines import DEFAULT_PROJECTIONS, INSEASON_PROJECTIONS
    from fantasy.model.projections import load_manual

    prior_path = Path(prior_path or DEFAULT_PROJECTIONS)
    out_path = Path(out_path or INSEASON_PROJECTIONS)
    warnings: list[str] = []
    prior = pd.read_csv(prior_path)
    pg, tg = load_player_games(season), load_team_games(season)
    ov_path = REPO_ROOT / "data" / "manual" / "player_overrides_2026_27.csv"
    ov = load_manual("player_overrides_2026_27.csv")
    gm = pd.to_numeric(ov.get("games_missed", pd.Series(dtype=float)), errors="coerce")
    games_missed = {pid: float(v) for pid, v in zip(ov["player_id"], gm, strict=True) if v and v > 0}
    base_meta = REPO_ROOT / "data" / "processed" / "projections_2026_27.base.meta.json"
    if base_meta.exists():
        built = {i["path"]: i["sha256"] for i in json.loads(base_meta.read_text()).get("inputs", [])}
        if built.get("data/manual/player_overrides_2026_27.csv") not in (None, _sha(ov_path)):
            warnings.append("player_overrides changed since the preseason build: games_missed windows may not match "
                            "the prior (rebuild with `fantasy data build-projections` or revert the in-season edit)")
    # PRIOR (not fitted): a player listed day-to-day before the opener is expected to miss ~1 game, so missing the
    # opener is not news (the historical fit had no preseason injury status); his prior is not rescaled
    gtd = prior.loc[prior.get("status", pd.Series("", index=prior.index)).astype(str) == "gtd", "player_id"]
    skip = {pid: GTD_EXPECTED_MISSED for pid in gtd if pid not in games_missed}
    injuries, inj_note = load_injury_feed(as_of)
    s_rem, s_sched = playoff_share_remaining(as_of)
    # rescale relative to the full-season share that consumers decode playoff_mult with (lines.PLAYOFF_CALENDAR_SHARE)
    s_rem_cal = s_rem * PLAYOFF_CALENDAR_SHARE / s_sched if s_sched > 0 else s_rem
    fantasy_end = load_settings().playoff_end_date
    pov = load_manual("positions_overrides.csv")
    positions = dict(zip(pov["player_id"], pov["positions"], strict=True)) if not pov.empty else {}
    out, summ = update_projections(prior, pg, tg, as_of, games_missed=games_missed, skip_window=skip,
                                   injuries=injuries, playoff_share_remaining=min(s_rem_cal, 1.0),
                                   playoff_share_season=PLAYOFF_CALENDAR_SHARE,
                                   fantasy_games=fantasy_season_games(fantasy_end), minutes_model=minutes_model,
                                   population_prior=population_prior, positions=positions,
                                   team_minutes=team_minutes, league_offset=league_offset)
    warnings += summ.warnings
    if summ.unlisted:
        warnings.append(f"{len(summ.unlisted)} projected players never in a box score although their team played "
                        f">= 3 games (injured, waived or an id mismatch?): {', '.join(summ.unlisted[:15])}")
    if summ.unmatched and not population_prior:
        warnings.append(f"{len(summ.unmatched)} players in box scores without a projection row (not projected): "
                        f"{', '.join(summ.unmatched[:15])}")
    out.to_csv(out_path, index=False, lineterminator="\n")
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                             text=True, check=True).stdout.strip()
    except Exception:  # pragma: no cover - not a git checkout
        sha = "unknown"
    seen = out[out["team_games"] > 0]
    movers = seen.reindex((seen["gp"] - seen["gp_preseason"]).abs().sort_values(ascending=False).index).head(10)
    meta = {
        "model_version": inseason_model_version(minutes_model, population_prior, team_minutes is not None,
                                                league_offset),
        "as_of": as_of,
        "git_sha": sha,
        "output": str(out_path),
        "prior": str(prior_path),
        "prior_sha256": _sha(prior_path),
        "rows": len(out),
        "players_with_box_scores": summ.updated,
        "max_team_games": summ.max_team_games,
        "gp_semantics": "gp is a RATE, not a count: 82 x expected share of the remaining fantasy-season team games "
                        f"played (per-game play probability x 82; fantasy season ends {fantasy_end}); ros_team_games / "
                        "ros_games = remaining team games / expected games through that date; fantasy_gp_exp = games "
                        "played + ros_games; season_gp_exp = 82-game season total (games played + the same share of "
                        "every remaining NBA game)",
        "availability": {"version": ROS_AVAIL_VERSION, **ROS_AVAIL_FIT},
        "stats": {"version": STAT_SHRINK_VERSION, "n0": STAT_N0, "n0_se": STAT_N0_SE,
                  "units": "mpg: games; fg_pct: fga; ft_pct: fta; others: minutes",
                  "report": "scripts/inseason_model/report_stats.json"},
        "minutes": ({"model": "ewma", "version": MINUTES_MODEL_VERSION,
                     "mpg": {"horizon": "ros", **model_meta(default_params("ros"))},
                     "mpg_next5": {"horizon": "next5", **model_meta(default_params("next5")),
                                   "use": "lineup / streaming: per-game counting stats x mpg_next5 / mpg"}}
                    if minutes_model == "ewma" else
                    {"model": "shrink", "version": STAT_SHRINK_VERSION, "n0_games": STAT_N0["mpg"],
                     "mpg_next5": "= mpg"}),
        "population_prior": ({"version": POP_PRIOR_VERSION, "summary": summ.population_summary,
                              "prior": POP_PRIOR, "n0_mult": POP_N0_MULT,
                              "fit_note": "constants pooled over 2024-25 + 2025-26 (the backtest used leave-one-"
                                          "season-out versions); n0_mult and share selected on those seasons",
                              "source": POP_SOURCE, "players": summ.unmatched,
                              "rule": "players with box-score minutes but no prior row: population per-minute prior "
                                      "shrunk toward observed (STAT_N0 x n0_mult), minutes model from the prior mpg, "
                                      "availability from the ros model with the population share; LOW CONFIDENCE "
                                      "(prior_source = population)"}
                             if population_prior else "off"),
        "team_minutes": ({**team_minutes.as_dict(), **summ.team_minutes} if team_minutes is not None else "off"),
        "league_offset": ({"version": LEAGUE_OFFSET_VERSION, "offsets": summ.league_offsets,
                           "rule": "prior per-minute rates and FG%/FT% of projection rows x ratio before the "
                                   "per-player shrink; raw = sum(actual) / sum(prior rate x actual minutes) "
                                   "(pct: makes / (prior % x attempts)) over all games played by projected players; "
                                   "ratio = 1 + w (raw - 1), w = tau^2 / (tau^2 + se^2), se clustered by player",
                           "report": "scripts/inseason_model/report_league_offset.json"}
                          if league_offset else "off"),
        "games_missed_overrides": len(games_missed),
        "gtd_window_prior": {"players": len(skip), "games": GTD_EXPECTED_MISSED},
        "status": inj_note,
        "playoff_share": {"remaining_schedule": round(s_rem, 4), "season_schedule": round(s_sched, 4),
                          "remaining_used": round(min(s_rem_cal, 1.0), 4), "season_used": PLAYOFF_CALENDAR_SHARE},
        "latest_box_score_date": str(pg["game_date"].max()),
        "warnings": warnings,
        "inputs": [{"path": str(p), "sha256": _sha(p)}
                   for p in (prior_path, player_games_path(season), team_games_path(season), ov_path)],
        "sha256": _sha(out_path),
    }
    # team_games 0 is excluded: a games_missed player's rate there changes mechanically (his out-games are a larger
    # share of the 68-71 fantasy-season games than of 82; season_gp_exp still equals the preseason gp)
    early = out[out["team_games"].between(1, LOW_CONF_MAX_K)
                & ((out["gp"] - out["gp_preseason"]).abs() > LOW_CONF_DGP)]
    meta["low_confidence"] = {
        "rule": f"|gp - gp_preseason| > {LOW_CONF_DGP:g} (either direction) after 1-{LOW_CONF_MAX_K} team games: check "
                "the reason (injury news, waived/not with team, coach's decision, a star returning) before acting; "
                "early moves are damped by k/5 (a prior) but history mixes undeclared injuries into early absences",
        "players": sorted(early["player_id"]),
    }
    meta["movers"] = [{"player_id": r.player_id, "gp_preseason": r.gp_preseason, "gp": r.gp,
                       "played": int(r.games_played), "team_games": int(r.team_games)} for r in movers.itertuples()]
    meta_path = out_path.with_name(out_path.stem + ".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2, default=str) + "\n")
    return meta
