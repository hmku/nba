"""Calibrated simulator constants (docs/research/sim_calibration.md). Game noise: tests/test_noise.py."""

from datetime import timedelta

import numpy as np
import pytest

from fantasy.draft.order import draft_order
from fantasy.league.settings import LeagueSettings
from fantasy.model.lines import STATS, load_projections
from fantasy.model.noise import game_var_matrix
from fantasy.sim import calibration as cal
from fantasy.sim.context import build_context
from fantasy.sim.engine import FACTOR_STATS, SeasonSimulator, SimParams
from fantasy.sim.league import LeagueState, complete_rosters
from fantasy.sim.schedule import uniform_schedule

TEAMS = list(range(1, 13))
NOERR = dict(vol_sd=0.0, stat_sd=0.0, fg_pct_sd=0.0, ft_pct_sd=0.0)


@pytest.fixture(scope="module")
def ctx(proj_path):
    return build_context(load_projections(proj_path), LeagueSettings(), TEAMS, nba=uniform_schedule(["TST"]))


@pytest.fixture(scope="module")
def league(ctx):
    empty = LeagueState(rosters={t: [] for t in TEAMS}, my_team=1, source="test")
    rem = [(p.overall, p.slot) for p in draft_order(12, 13, "snake_3rr")]
    return complete_rosters(empty, rem, ctx.values, ctx.market, ctx.settings, seed=0)


def test_defaults_are_the_fitted_constants():
    p = SimParams()
    assert p.vol_sd is None and p.fg_pct_sd is None and p.ft_pct_sd is None  # by projected mpg
    assert p.stat_sd is None and p.stat_sds == cal.STAT_SD and set(cal.STAT_SD) == set(FACTOR_STATS)
    assert p.noise_corr and not hasattr(p, "game_var")  # one noise model; no constant-CV switch
    C = np.array(cal.NOISE_CORR)
    assert np.allclose(C, C.T) and np.allclose(np.diag(C), 1.0)
    np.linalg.cholesky(C)  # positive definite
    assert not hasattr(cal, "GAME_VAR") and not hasattr(cal, "GAME_CV_POOLED")  # moved to model.noise / deleted
    assert SimParams().il_rep_availability == cal.IL_REP_AVAILABILITY


def test_per_stat_and_scalar_stat_sd(ctx):
    pid = ctx.values.index[0]
    base = ctx.proj.df.loc[pid, STATS].to_numpy(dtype=float)
    # scalar 0 everywhere -> means equal the projection
    mu = ctx.simulator(SimParams(n_sims=50, **NOERR))._player_arrays([pid])["mu"][:, 0]
    assert np.allclose(mu, base[None, :])
    # only REB gets a stat-specific factor -> only REB varies
    sds = {s: 0.0 for s in FACTOR_STATS} | {"reb": 0.3}
    mu = ctx.simulator(SimParams(n_sims=400, vol_sd=0, stat_sd=None, stat_sds=sds, fg_pct_sd=0, ft_pct_sd=0))._player_arrays([pid])["mu"][:, 0]
    i = STATS.index("reb")
    assert np.log(mu[:, i] / base[i]).std() == pytest.approx(0.3, rel=0.15)
    others = [j for j in range(len(STATS)) if j != i]
    assert np.allclose(mu[:, others], base[None, others])


def test_error_sds_by_projected_minutes(ctx):
    sim = ctx.simulator(SimParams(n_sims=1))
    assert sim.error_sds(34.0) == cal.ERROR_BY_MPG[0][1:]
    assert sim.error_sds(26.0) == cal.ERROR_BY_MPG[1][1:]
    assert sim.error_sds(12.0) == cal.ERROR_BY_MPG[2][1:]
    assert sim.error_sds(float("nan")) == (cal.VOL_SD, cal.FG_PCT_SD, cal.FT_PCT_SD)
    assert sim.error_sds(34.0)[0] < sim.error_sds(26.0)[0] < sim.error_sds(12.0)[0]
    # explicit values override the tiers
    assert ctx.simulator(SimParams(n_sims=1, vol_sd=0.1, fg_pct_sd=0.0)).error_sds(34.0) == (0.1, 0.0, cal.ERROR_BY_MPG[0][3])
    # a star's simulated volume factor has the 30+ mpg sd
    pid = ctx.proj.df["mpg"].idxmax()
    assert float(ctx.proj.df.loc[pid, "mpg"]) >= 30
    mu = ctx.simulator(SimParams(n_sims=2000, stat_sd=0.0))._player_arrays([pid])["mu"][:, 0]
    i = STATS.index("reb")
    assert np.log(mu[:, i] / float(ctx.proj.df.loc[pid, "reb"])).std() == pytest.approx(cal.ERROR_BY_MPG[0][1], rel=0.1)


def test_simulator_uses_the_shared_noise_model(ctx):
    m = np.array([[10.0, 20.0, 3.0, 4.0, 1.5, 25.0, 6.0, 4.0, 1.0, 0.6, 2.0]])
    assert np.array_equal(ctx.simulator(SimParams(n_sims=1)).game_variance(m), game_var_matrix(m))
    with pytest.raises(TypeError):
        SimParams(n_sims=1, game_var="cv")  # type: ignore[call-arg]


def _partial_corr(res, a, b):
    ia, ib = res.cats.index(a), res.cats.index(b)
    X = res.totals[..., [ia, ib]].astype(float)
    G = res.games.astype(float)[..., None]
    X, G = X - X.mean(0, keepdims=True), G - G.mean(0, keepdims=True)
    X, G = X.reshape(-1, 2), G.reshape(-1)
    R = X - np.outer(G, (G @ X) / (G @ G))
    return float(np.corrcoef(R.T)[0, 1])


def test_noise_correlation_raises_category_correlation(ctx, league):
    on = ctx.simulator(SimParams(n_sims=300, seed=2, streaming=False, **NOERR)).run(league)
    off = ctx.simulator(SimParams(n_sims=300, seed=2, streaming=False, noise_corr=False, **NOERR)).run(league)
    # REB and AST share a minutes shock (fitted noise corr 0.16); given games they are ~independent without it
    assert _partial_corr(on, "reb", "ast") > _partial_corr(off, "reb", "ast") + 0.05
    # the means are unaffected
    assert abs(on.totals.mean() - off.totals.mean()) < 0.01 * abs(off.totals.mean())


# ------------------------------------------------------------------------------------- in-season error shrink (0.11.0)
def _inseason_df(ctx, games):
    df = ctx.proj.df.copy()
    df["inseason_version"] = "test"
    df["games_played"] = games
    return df


def _inseason_sim(ctx, games, df=None, **kw):
    from fantasy.sim.engine import SeasonSimulator

    df = _inseason_df(ctx, games) if df is None else df
    return SeasonSimulator(df, ctx.values, ctx.replacement, ctx.settings, ctx.nba, ctx.calendar, ctx.matchups,
                           SimParams(**kw))


ONE = {k: (1.0, 0.0, 1.0) for k in cal.INSEASON_ERROR_SHRINK}


def test_error_shrink_defaults_and_k(ctx):
    from fantasy.model.inseason import POP_SOURCE
    from fantasy.sim.engine import POP_SOURCE as ENGINE_POP_SOURCE

    assert ENGINE_POP_SOURCE == POP_SOURCE
    assert SimParams().error_shrink and SimParams().error_shrink_fit == cal.INSEASON_ERROR_SHRINK
    assert set(cal.INSEASON_ERROR_SHRINK) == {"vol", *FACTOR_STATS, "fg_pct", "ft_pct"}
    # preseason file (no inseason_version): no shrink, median-neutral
    pre = ctx.simulator(SimParams(n_sims=1))
    assert set(pre.error_shrink_k(40.0).values()) == {1.0} and not pre.mean_neutral
    sim = _inseason_sim(ctx, 0.0, n_sims=1)
    assert sim.inseason_error and sim.mean_neutral
    k0, k10, k40 = (sim.error_shrink_k(g) for g in (0.0, 10.0, 40.0))
    assert all(0 < k40[c] <= k10[c] <= k0[c] <= 1.0 for c in k0)
    c, n0, f = cal.INSEASON_ERROR_SHRINK["vol"]
    assert k40["vol"] == pytest.approx(c * (f + (1 - f) * n0 / (n0 + 40)))
    assert k40["vol"] > c * f - 1e-12  # the floor: the volume error never shrinks to zero
    assert set(sim.error_shrink_k(None).values()) == {1.0}  # no games count -> no shrink
    big = _inseason_sim(ctx, 0.0, n_sims=1, error_shrink_fit={k: (5.0, 1.0, 1.0) for k in cal.INSEASON_ERROR_SHRINK})
    assert set(big.error_shrink_k(3.0).values()) == {1.0}  # capped at the preseason size
    off = _inseason_sim(ctx, 30.0, n_sims=1, error_shrink=False)
    assert set(off.error_shrink_k(30.0).values()) == {1.0} and not off.mean_neutral


def test_shrunk_sds_match_the_per_stat_total_variance(ctx):
    sim = _inseason_sim(ctx, 25.0, n_sims=1)
    vol, stat, fg, ft = sim.shrunk_sds(0.25, 0.03, 0.04, 25.0)
    k = sim.error_shrink_k(25.0)
    assert vol == pytest.approx(0.25 * np.sqrt(k["vol"])) and fg == pytest.approx(0.03 * np.sqrt(k["fg_pct"]))
    for i, s_ in enumerate(FACTOR_STATS):
        total = vol**2 + stat[i] ** 2
        assert total == pytest.approx(max(k[s_] * (0.25**2 + cal.STAT_SD[s_] ** 2), k["vol"] * 0.25**2))


def test_games_played_missing_pop_prior_and_unknown_ids_keep_preseason_error(ctx):
    df = _inseason_df(ctx, 30.0)
    pids = list(df.index[:3])
    df.loc[pids[0], "games_played"] = np.nan
    df["prior_source"] = "projection"
    df.loc[pids[1], "prior_source"] = "population"
    sim = _inseason_sim(ctx, 30.0, df=df, n_sims=1)
    assert sim._games_played(pids[0]) is None and sim._games_played(pids[1]) is None
    assert sim._games_played(pids[2]) == 30.0
    assert sim._games_played("__not_in_projections__") is None
    i = STATS.index("reb")
    for pid in pids[:2]:  # same draws as without the shrink (but mean-neutral)
        a = _inseason_sim(ctx, 30.0, df=df, n_sims=500)._player_arrays([pid])["mu"][:, 0, i]
        b = _inseason_sim(ctx, 30.0, df=df, n_sims=500, error_shrink_fit=ONE)._player_arrays([pid])["mu"][:, 0, i]
        assert np.allclose(a, b)


def test_error_shrink_scales_the_drawn_factors_with_common_random_numbers(ctx):
    pid = ctx.proj.df["mpg"].idxmax()
    base = float(ctx.proj.df.loc[pid, "reb"])
    i = STATS.index("reb")
    pre = _inseason_sim(ctx, 30.0, n_sims=3000, error_shrink=False)._player_arrays([pid])["mu"][:, 0, i]
    sim = _inseason_sim(ctx, 30.0, n_sims=3000, mean_neutral=False)
    post = sim._player_arrays([pid])["mu"][:, 0, i]
    k = sim.error_shrink_k(30.0)
    vol_sd = cal.ERROR_BY_MPG[0][1]
    assert np.log(pre / base).std() == pytest.approx(np.hypot(vol_sd, cal.STAT_SD["reb"]), rel=0.08)
    expect = np.sqrt(max(k["reb"] * (vol_sd**2 + cal.STAT_SD["reb"] ** 2), k["vol"] * vol_sd**2))
    assert np.log(post / base).std() == pytest.approx(expect, rel=0.08)
    # no shrink + median-neutral = preseason draws exactly (common random numbers)
    same = _inseason_sim(ctx, 30.0, n_sims=3000, error_shrink_fit=ONE, mean_neutral=False)
    assert np.allclose(same._player_arrays([pid])["mu"][:, 0, i], pre)


def test_mean_neutral_keeps_the_projected_mean(ctx):
    df = ctx.proj.df
    pid = df.loc[df["fg3m"] > 0.5, "mpg"].idxmin()  # low-minute shooter: the biggest error sds
    i = STATS.index("fg3m")
    base = float(ctx.proj.df.loc[pid, "fg3m"])
    big = {k: (1.0, 0.0, 1.0) for k in cal.INSEASON_ERROR_SHRINK}  # preseason sizes, to make the effect large
    med = _inseason_sim(ctx, 0.0, n_sims=20000, error_shrink_fit=big, mean_neutral=False)._player_arrays([pid])["mu"]
    neu = _inseason_sim(ctx, 0.0, n_sims=20000, error_shrink_fit=big)._player_arrays([pid])["mu"]
    assert med[:, 0, i].mean() / base > 1.05  # exp(s^2 / 2) inflation of the median-neutral draws
    assert neu[:, 0, i].mean() / base == pytest.approx(1.0, abs=0.015)


def test_error_shrink_narrows_weekly_totals_only_in_season(ctx, league):
    pre = _inseason_sim(ctx, 30.0, n_sims=400, seed=3, error_shrink=False).run(league)
    post = _inseason_sim(ctx, 30.0, n_sims=400, seed=3).run(league)
    k = pre.cats.index("pts")
    assert post.totals[:, 0, :, k].std(axis=0).mean() < pre.totals[:, 0, :, k].std(axis=0).mean()
    assert post.sources["inseason_error_shrink"] and not pre.sources["inseason_error_shrink"]
    # a preseason file is untouched by the flag
    a = ctx.simulator(SimParams(n_sims=100, seed=3)).run(league)
    b = ctx.simulator(SimParams(n_sims=100, seed=3, error_shrink=False)).run(league)
    assert np.array_equal(a.totals, b.totals)


def test_position_aware_simulator_picks_up_the_shrink(ctx):
    from fantasy.inseason.possim import make_sim

    sim = make_sim(ctx, 1, 0, proj_df=_inseason_df(ctx, 30.0))
    assert sim.inseason_error and sim.mean_neutral and sim.error_shrink_k(30.0)["vol"] < 1.0
    assert not make_sim(ctx, 1, 0).inseason_error


def test_zero_games_mid_season_keeps_preseason_error(ctx):
    """Review 2026-12-21: a 0-game player once the season is under way (long injury) gets no shrink; on day 0 he does."""
    df = _inseason_df(ctx, 30.0)
    pid = df.index[0]
    df.loc[pid, "games_played"] = 0.0
    assert _inseason_sim(ctx, 30.0, df=df, n_sims=1)._games_played(pid) is None
    day0 = _inseason_df(ctx, 0.0)
    assert _inseason_sim(ctx, 0.0, df=day0, n_sims=1)._games_played(day0.index[0]) == 0.0


# ---------------------------------------------------------------- healthy start (option, T-034; sim_calibration.md section 10)
def _avail(ctx, on, as_of, n=8000, out_now=(), **cols):
    """Simulated health of one player (N, days) for an in-season row `cols`, and the simulator."""
    pid = ctx.values.index[0]
    df = ctx.proj.df.copy()
    row = {"gp": 55.0, "gp_sd": 12.0, "status": "healthy", "games_played": 20, "missed_streak": 0, **cols}
    for c, v in row.items():
        if v is not None:  # None = leave the column out (preseason file)
            df[c] = df[c].astype(object) if c in df else None
            df.loc[pid, c] = v
    sim = SeasonSimulator(df, ctx.values, ctx.replacement, ctx.settings, ctx.nba, ctx.calendar, ctx.matchups,
                          SimParams(n_sims=n, seed=0, healthy_start=on, use_playoff_mult=False), as_of=as_of)
    sim._out_now = {pid} if out_now else set()
    arr = sim._player_arrays([pid])
    return sim, arr


def _games(ctx, sim):
    return np.flatnonzero(sim.plays[sim.team_row["TST"]])


@pytest.mark.parametrize("gp", [35.0, 55.0, 75.0])
@pytest.mark.parametrize("day", [0, 30])
def test_healthy_start_keeps_the_share_and_moves_absences_later(ctx, gp, day):
    as_of = ctx.calendar[0].start + timedelta(day)
    sim, old = _avail(ctx, False, as_of, gp=gp)
    _, new = _avail(ctx, True, as_of, gp=gp)
    assert sim.today == day
    g = _games(ctx, sim)
    g = g[g >= day]
    h0, h1 = old["health"][:, 0][:, g], new["health"][:, 0][:, g]
    assert h1.mean() == pytest.approx(gp / 82, abs=0.015)  # gp = share of the games from today on
    assert h1.sum(1).std() / len(g) == pytest.approx(12 / 82, abs=0.03)  # its spread is not inflated
    rest_only = 1 - 0.25 * (1 - gp / 82)
    assert h0[:, 0].mean() == pytest.approx(gp / 82, abs=0.03)
    # not in a spell today: the next game is missed (almost) only through a one-game rest
    assert h0[:, 0].mean() + 0.6 * (rest_only - gp / 82) < h1[:, 0].mean() < rest_only + 0.03
    assert h1[:, -10:].mean() < h1[:, :5].mean() - 0.5 * (rest_only - gp / 82)  # and he pays for it later
    assert np.array_equal(old["mu"], new["mu"])  # same random numbers for everything else


def test_healthy_start_is_off_by_default_and_leaves_everybody_else_alone(ctx):
    assert SimParams().healthy_start is False  # built, not adopted (section 10)
    d = ctx.calendar[0].start + timedelta(7)
    same = [dict(status="out", missed_streak=3), dict(status="out", games_played=0), dict(status="out_for_season"), dict(status="gtd"),
            dict(missed_streak=2), dict(games_played=0), dict(games_played=None, missed_streak=None), dict(out_now=True)]
    for kw in same:
        a, b = (_avail(ctx, on, d, n=200, **kw)[1] for on in (False, True))
        assert all(np.array_equal(a[k], b[k]) for k in a), kw
    a, b = (_avail(ctx, on, None, n=200)[1] for on in (False, True))  # preseason / draft time: no `as_of`
    assert all(np.array_equal(a[k], b[k]) for k in a)
    a, b = (_avail(ctx, on, d, n=200)[1] for on in (False, True))
    assert not np.array_equal(a["health"], b["health"])


def test_spells_after_today_are_disjoint_and_inside_the_window():
    rng = np.random.default_rng(0)
    n, now, end = 20000, 5.0, 100.0
    tot = rng.random(n) * 90
    L1 = tot * rng.random(n)
    L2 = tot - L1
    s1, s2 = SeasonSimulator._spells_after(now, end, rng.random(n), rng.random(n), L1, L2)
    for s, L in ((s1, L1), (s2, L2)):
        assert (s >= now).all() and (s + L <= end + 1e-9).all()
    assert (np.minimum(s1 + L1, s2 + L2) <= np.maximum(s1, s2) + 1e-9).all()
