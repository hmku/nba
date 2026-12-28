"""T-006 stream scan and T-008 trade scan (synthetic data, offline)."""

import json
from datetime import date, timedelta

import numpy as np
import pytest

from fantasy.inseason.freeagents import FreeAgent, load_free_agents, realistic_refills
from fantasy.inseason.possim import PositionAwareSimulator
from fantasy.inseason.streamscan import StreamParams, scan_streams, season_verdict
from fantasy.inseason.trade import Trade, apply_trade
from fantasy.inseason.tradeeval import EvalParams, SetSpec
from fantasy.inseason.tradescan import (
    ScanParams,
    Screen,
    enumerate_trades,
    games_per_week,
    resimulate_top,
    screen_trades,
    simulate_shortlist,
    start_shares,
    trade_rows,
)
from fantasy.league.settings import LeagueSettings
from fantasy.lineup.plan import generic_per_game_values
from fantasy.lineup.players import RosterPlayer, parse_positions
from fantasy.model.lines import load_projections
from fantasy.sim.context import build_context
from fantasy.sim.engine import SimParams
from fantasy.sim.league import LeagueState
from fantasy.sim.schedule import NBASchedule, uniform_schedule


# ---------------------------------------------------------------- free agents
def test_load_free_agents_waiver_timing(tmp_path):
    cap = {"captured_at": "2026-10-20T03:25:00Z", "players": [
        {"player_id": "a", "name": "A", "team": "BKN", "positions": "PG,SG", "status": None, "ownership": "FA"},
        {"player_id": "b", "name": "B", "team": "GS", "positions": "C", "status": "Q", "ownership": "W (Oct 22)",
         "waiver_until": "Oct 22"},
        {"player_id": "c", "name": "C", "team": "NYK", "positions": "SF", "status": "O", "ownership": "FA"},
        {"player_id": None, "name": "Unknown Guy", "team": "NYK", "positions": "SF", "status": None}]}
    p = tmp_path / "fa.json"
    p.write_text(json.dumps(cap))
    fas, warnings = load_free_agents(p, date(2026, 10, 20))
    by = {f.player_id: f for f in fas}
    assert set(by) == {"a", "b", "c"} and "Unknown Guy" in warnings[0]
    assert by["a"].waiver_until is None and by["a"].available_from(date(2026, 10, 20)) == date(2026, 10, 20)
    assert by["b"].waiver_until == date(2026, 10, 22) and by["b"].ownership == "W (Oct 22)"
    assert by["a"].team == "BRK" and by["b"].team == "GSW" and by["b"].positions == ("C",)
    assert realistic_refills(fas, {"a": 1.0, "b": 2.0, "c": 9.0}) == ["b", "a"]  # O-tagged c excluded


def test_load_free_agents_blanket_note_and_year_rollover(tmp_path):
    cap = {"source": "Yahoo league pages read 2026-12-30 ~03:25 UTC",
           "notes": "All listed players were on waivers 'W (Jan 1)' at read time.",
           "players": [{"player_id": "a", "name": "A", "team": "NYK", "positions": "PG"}]}
    p = tmp_path / "fa.json"
    p.write_text(json.dumps(cap))
    fas, w = load_free_agents(p, date(2027, 1, 5))
    assert fas[0].waiver_until == date(2027, 1, 1) and fas[0].waiver_source == "capture notes"
    assert any("re-capture" in x for x in w)


def test_season_verdict():
    d = lambda x, se: {"delta": x, "delta_se": se}  # noqa: E731
    assert season_verdict({"p_playoffs": d(0.02, 0.005), "p_title": d(0.0, 0.01)}) == "helps"
    assert season_verdict({"p_playoffs": d(0.005, 0.005), "p_title": d(0.01, 0.01)}) == "noise"
    assert season_verdict({"p_playoffs": d(-0.02, 0.005), "p_title": d(0.05, 0.01)}) == "tradeoff"
    assert season_verdict({"p_playoffs": d(-0.02, 0.005), "p_title": d(0.0, 0.01)}) == "hurts"


# ---------------------------------------------------------------- season sim with windows
@pytest.fixture(scope="module")
def ctx(proj_path):
    return build_context(load_projections(proj_path), LeagueSettings(), [1, 2], nba=uniform_schedule(["TST"]))


def _sim(ctx, n=60, seed=3):
    return PositionAwareSimulator(ctx.proj.df, ctx.values, ctx.replacement, ctx.settings, ctx.nba, ctx.calendar,
                                  ctx.matchups, SimParams(n_sims=n, seed=seed, playoff_teams=2))


def test_windows_keep_runs_paired_and_cut_games(ctx):
    pids = list(ctx.values.index[:27])
    lg = LeagueState(rosters={1: pids[0:26:2], 2: pids[1:26:2]}, my_team=1, source="t")
    sim = _sim(ctx)
    base = sim.run(lg)
    late = ctx.calendar[-1].end + timedelta(days=30)
    alt = lg.copy()
    alt.rosters[1] = [*alt.rosters[1], pids[26]]
    same = sim.run(alt, {pids[26]: (late, None)})  # never active -> identical to base
    assert np.allclose(same.totals, base.totals) and np.array_equal(same.champion, base.champion)
    # swap from the first day: the dropped player never plays, so it equals the plain roster change
    first = ctx.calendar[0].start
    swap = sim.run(alt, {pids[26]: (first, None), pids[24]: (None, first)})
    plain = lg.copy()
    plain.rosters[1] = [p for p in plain.rosters[1] if p != pids[24]] + [pids[26]]
    assert np.allclose(swap.totals, sim.run(plain).totals)
    # a mid-season swap lies between: early weeks equal base, late weeks equal the plain swap
    mid = ctx.calendar[5].start
    m = sim.run(alt, {pids[26]: (mid, None), pids[24]: (None, mid)})
    assert np.allclose(m.totals[:, :5], base.totals[:, :5])


# ---------------------------------------------------------------- stream scan
def _players(ids, df, team):
    return [RosterPlayer(p, str(df.loc[p, "name"]), parse_positions(df.loc[p, "positions"]), team, None, None,
                         float(df.loc[p, "gp"])) for p in ids]


def test_scan_streams_week_and_rule(ctx, proj_path):
    df = ctx.proj.df
    vals = ctx.values
    ids = list(vals.index)
    me = _players(ids[1:27:2], df, "AAA")
    opp = _players(ids[2:27:2], df, "BBB")
    d0 = date(2026, 11, 2)
    days = [d0 + timedelta(i) for i in range(7)]
    nba = NBASchedule(games=[(d, "AAA", "BBB") for d in days] + [(d, "CCC", "DDD") for d in days[::2]], source="t")
    good, waiver, out = ids[0], ids[30], ids[31]
    fas = [FreeAgent(good, "Good", "CCC", parse_positions(df.loc[good, "positions"]), None, None, "player"),
           FreeAgent(waiver, "Waiver", "AAA", parse_positions(df.loc[waiver, "positions"]), None, days[5], "player"),
           FreeAgent(out, "Out", "AAA", ("PG",), "O", None, "player"),
           FreeAgent(ids[1], "Rostered", "AAA", ("PG",), None, None, "player")]
    st = ctx.settings
    generic = generic_per_game_values(load_projections(proj_path), st)

    def stub(add, drop, eff):
        up = add == good
        d = {"delta": 0.03 if up else 0.0, "delta_se": 0.005}
        return {"p_playoffs": d, "p_title": d, "exp_cat_wins": d}

    # season_top 6: with lineup-0.4.1 (best visited plan on a non-converging fixed point) the 3 good pairs tie on week
    # gain, so top-2-by-week + top-2-by-proxy (season_top=4) could drop one of them
    params = StreamParams(week_sims=300, season_top=6, waiver_lag=0)
    assert fas[1].available_from(d0, 1) == days[6]  # default lag: plays the day after the claim processes
    rep = scan_streams(df, st, nba, me, opp, fas, days, generic, vals["value"], params, season_eval=stub)
    assert rep["n_pairs_scanned"] == 2 * 3  # 2 eligible free agents x 3 default drops
    rows = {(r["add"], r["drop"]): r for r in rep["pairs"]}
    g = next(r for r in rep["pairs"] if r["add"] == good)
    assert g["add_games"] == 4 and g["add_starts"] <= 4 and g["week_d_exp_cats"] > 0
    w = next(r for r in rows.values() if r["add"] == waiver)
    assert w["effective"] == days[5].isoformat() and w["add_games"] == 2 and w["ownership"].startswith("W")
    assert rep["recommendation"]["add"] == good and all(x["add"] == good for x in rep["recommend"])
    assert all("week_mc" in r and "season" in r for r in rep["pairs"] if r["add"] == good)
    blocked = scan_streams(df, st, nba, me, opp, fas, days, generic, vals["value"],
                           StreamParams(week_sims=0, season_top=2), season_eval=stub, adds_used=6)
    assert blocked["recommend"] == [] and blocked["blocked"] and blocked["adds"]["remaining"] == 0
    none = scan_streams(df, st, nba, me, opp, fas, days, generic, vals["value"], StreamParams(week_sims=0, season_top=2),
                        season_eval=lambda a, d, e: {k: {"delta": 0.0, "delta_se": 0.01}
                                                     for k in ("p_playoffs", "p_title", "exp_cat_wins")})
    assert none["recommendation"] is None  # nothing beats noise -> recommend nothing


def test_scan_streams_opponent_untagged_player_in_il(ctx, proj_path):
    """2026-11-09: opponent with an untagged player in IL (Caruso) made stream/opportunity fail infeasible_roster."""
    df = ctx.proj.df
    ids = list(ctx.values.index)
    me = _players(ids[1:27:2], df, "AAA")
    opp = _players(ids[2:27:2], df, "BBB")
    x = ids[28]
    opp.append(RosterPlayer(x, str(df.loc[x, "name"]), parse_positions(df.loc[x, "positions"]), "BBB", None, "IL",
                            float(df.loc[x, "gp"])))  # 14 non-IL-eligible players > 13 starting + bench slots
    d0 = date(2026, 11, 2)
    days = [d0 + timedelta(i) for i in range(7)]
    nba = NBASchedule(games=[(d, "AAA", "BBB") for d in days], source="t")
    fas = [FreeAgent(ids[0], "Good", "AAA", parse_positions(df.loc[ids[0], "positions"]), None, None, "player")]
    generic = generic_per_game_values(load_projections(proj_path), ctx.settings)
    rep = scan_streams(df, ctx.settings, nba, me, opp, fas, days, generic, ctx.values["value"],
                       StreamParams(week_sims=0, season_top=0), season_eval=None)
    assert rep["n_pairs_scanned"] >= 1


def test_scan_streams_il_drop_needs_a_free_active_spot(ctx, proj_path):
    """2026-12-20: 13 healthy + 2 IL; dropping an IL player frees no active spot, yet he was the week_only drop."""
    df, ids = ctx.proj.df, list(ctx.values.index)
    me = _players(ids[1:27:2], df, "AAA")
    il = [RosterPlayer(x, str(df.loc[x, "name"]), parse_positions(df.loc[x, "positions"]), "AAA", "O", "IL", 40.0)
          for x in ids[-2:]]  # lowest season values: the old default drops
    opp = _players(ids[2:27:2], df, "BBB")
    days = [date(2026, 11, 2)]
    nba = NBASchedule(games=[(days[0], "AAA", "BBB")], source="t")
    fas = [FreeAgent(ids[0], "Good", "AAA", parse_positions(df.loc[ids[0], "positions"]), None, None, "player")]
    generic = generic_per_game_values(load_projections(proj_path), ctx.settings)

    def scan(players, **kw):
        return scan_streams(df, ctx.settings, nba, players, opp, fas, days, generic, ctx.values["value"],
                            StreamParams(week_sims=0, season_top=0), season_eval=None, **kw)

    il_ids = {p.player_id for p in il}
    rep = scan([*me, *il])
    assert rep["roster"]["free_spots"] == 0 and rep["n_pairs_scanned"] == 3
    assert not il_ids & {r["drop"] for r in rep["pairs"]}
    asked = scan([*me, *il], drops=[il[0].player_id])  # explicit request: reported, not scanned
    assert asked["roster"]["infeasible_drops"] == [il[0].player_id] and asked["n_pairs_scanned"] == 0
    assert None in {r["drop"] for r in scan([*me[1:], *il])["pairs"]}  # open active spot: no drop needed


def test_scan_streams_started_games_do_not_count(ctx, proj_path):
    """T-021 (2026-10-31): Collier's UTA@POR was Final, yet the evening scan credited him with that game."""
    df, ids = ctx.proj.df, list(ctx.values.index)
    me = _players(ids[1:27:2], df, "AAA")
    opp = _players(ids[2:27:2], df, "BBB")
    d0 = date(2026, 11, 2)
    days = [d0 + timedelta(i) for i in range(3)]
    nba = NBASchedule(games=[(d, a, b) for d in days for a, b in (("AAA", "BBB"), ("CCC", "DDD"))], source="t")
    pos = parse_positions(df.loc[ids[0], "positions"])
    fas = [FreeAgent(ids[0], "Good", "CCC", pos, None, None, "player"),
           FreeAgent(ids[30], "Waiver", "CCC", pos, None, days[1], "player")]
    generic = generic_per_game_values(load_projections(proj_path), ctx.settings)

    def scan(started=(), window=days):
        rep = scan_streams(df, ctx.settings, nba, me, opp, fas, window, generic, ctx.values["value"],
                           StreamParams(week_sims=0, season_top=0, waiver_lag=0), season_eval=None, started=started)
        return {a: next(r for r in rep["pairs"] if r["add"] == a) for a in (ids[0], ids[30])}

    base, late = scan(), scan({"CCC", "DDD"})
    good, waiver = ids[0], ids[30]
    assert (base[good]["add_games"], base[good]["drop_games_lost"], base[good]["effective"]) == (3, 3, days[0].isoformat())
    # Yahoo #174: with either player's game started the whole move waits for tomorrow
    assert (late[good]["add_games"], late[good]["drop_games_lost"], late[good]["effective"]) == (2, 2, days[1].isoformat())
    assert late[good]["week_d_exp_cats"] < base[good]["week_d_exp_cats"]
    assert late[waiver] == base[waiver]  # moves on a later day anyway
    assert scan({"AAA", "BBB"})[good] == late[good]  # only the drop's game has started: same


def test_scan_streams_started_open_spot_and_no_day_left(ctx, proj_path):
    df, ids = ctx.proj.df, list(ctx.values.index)
    me, opp = _players(ids[1:25:2], df, "AAA"), _players(ids[2:27:2], df, "BBB")  # 12 players: one open spot
    days = [date(2026, 11, 2) + timedelta(i) for i in range(2)]
    nba = NBASchedule(games=[(d, a, b) for d in days for a, b in (("AAA", "BBB"), ("CCC", "DDD"))], source="t")
    fas = [FreeAgent(ids[0], "Good", "CCC", parse_positions(df.loc[ids[0], "positions"]), None, None, "player")]
    generic = generic_per_game_values(load_projections(proj_path), ctx.settings)
    calls = []

    def helps(add, drop, eff):
        calls.append(eff)
        d = {"delta": 0.03, "delta_se": 0.005}
        return {"p_playoffs": d, "p_title": d, "exp_cat_wins": d}

    def scan(window, started):
        calls.clear()
        return scan_streams(df, ctx.settings, nba, me, opp, fas, window, generic, ctx.values["value"],
                            StreamParams(week_sims=0, season_top=8), season_eval=helps, started=started)

    spot = next(r for r in scan(days, {"AAA"})["pairs"] if r["drop"] is None)
    assert spot["add_games"] == 2 and spot["effective"] == days[0].isoformat()  # no drop: only the add's game matters
    rep = scan(days, {"CCC"})
    assert set(calls) == {days[1]} and rep["recommend"]
    # last day of the week and his game is on: he never plays for me this week, so the chain result is not about him
    rep = scan(days[:1], {"CCC"})
    assert not calls and rep["recommend"] == [] and rep["week_only"] == []
    assert {r["season_verdict"] for r in rep["pairs"]} == {"no_stint"}


def test_opportunity_move_day_and_window(ctx):
    from fantasy.inseason.opportunity_run import _move

    d0 = date(2026, 11, 2)
    df = ctx.proj.df.copy()
    a, drop = list(ctx.values.index[:2])
    df.loc[a, "team"], df.loc[drop, "team"] = "CCC", "AAA"
    c = {"player_id": a, "team": "CCC", "window_games": 3.0}
    today, other = [(d0, "CCC", "DDD")], [(d0, "AAA", "BBB")]
    assert _move(c, df, {}, d0, 1, (), drop, today) == (d0, 3.0)
    assert _move(c, df, {}, d0, 1, {"CCC"}, drop, today) == (d0 + timedelta(days=1), 2.0)
    assert _move(c, df, {}, d0, 1, {"AAA"}, drop, today) == (d0 + timedelta(days=1), 2.0)
    assert _move(c, df, {}, d0, 1, {"AAA"}, drop, other) == (d0 + timedelta(days=1), 3.0)  # his team is off today


def test_parse_started_and_warning(tmp_path):
    from datetime import datetime

    import typer

    from fantasy.data.boxscores import ET
    from fantasy.inseason.cli import parse_started, started_warning

    d0 = date(2026, 12, 28)
    csv = tmp_path / "nba.csv"
    csv.write_text("date,visitor,home\n2026-12-28,UTA,PHO\n2026-12-28,GSW,LAL\n2026-12-29,POR,BRK\n")
    assert parse_started("", False, d0) is None and parse_started("none", False, d0) == frozenset()
    assert parse_started("UTA, PHX,gs", False, d0, csv) == {"UTA", "PHO", "GSW"}
    for bad in ("UTH", "UTA;LAL", "POR"):  # typo, separator, not playing today
        with pytest.raises(typer.Exit):
            parse_started(bad, False, d0, csv)
    noon, morning = datetime(2026, 12, 28, 18, 30, tzinfo=ET), datetime(2026, 12, 28, 7, 0, tzinfo=ET)
    assert started_warning(d0, None, noon) and not started_warning(d0, None, morning)
    assert not started_warning(d0, frozenset(), noon) and not started_warning(d0, None, noon + timedelta(days=1))


# ---------------------------------------------------------------- trade scan
def test_enumerate_and_fa_refill():
    lg = LeagueState(rosters={1: list("abc"), 2: list("def"), 3: list("ghi")}, my_team=1, source="t")
    assert len(enumerate_trades(lg, 1, ("1-1",))) == 2 * 9
    assert len(enumerate_trades(lg, 1, ("1-1", "2-1", "1-2"), partners=[2])) == 9 + 3 * 3 + 3 * 3
    import pandas as pd

    vals = pd.DataFrame({"name": list("abcdefghxy"), "value": [9, 8, 7, 6, 5, 4, 3, 2, 1, 0.5]},
                        index=list("abcdefghxy"))
    new, moves = apply_trade(lg, 1, Trade(2, ["b", "c"], ["d"]), vals, 3, fa_pool=["y", "x"])
    assert moves[1]["add"] == ["y"] and sorted(new.rosters[1]) == ["a", "d", "y"]


def test_trade_scan_pipeline(ctx):
    pids = list(ctx.values.index[:26])
    lg = LeagueState(rosters={1: pids[0::2], 2: pids[1::2]}, my_team=1, source="t")
    st = ctx.settings
    sim = _sim(ctx, n=60)
    base = sim.run(lg)
    regular = [w.week for w in ctx.calendar if w.week < min(st.playoff_weeks)]
    days = [d for w in ctx.calendar if w.week in regular[:3] for d in w.days()]
    gpw = games_per_week(ctx.nba, ctx.calendar, regular)
    assert 3.0 < gpw["TST"] < 4.0  # uniform schedule: 3.5 games / 7 days
    shares = start_shares(lg, ctx.proj.df, ctx.values, st, ctx.nba, days, n_sims=5)
    assert shares[0] == pytest.approx(1.0) and (np.diff(shares[:13]) <= 1e-9).all()
    screen = Screen(base, lg, ctx.proj.df, ctx.values, st, gpw, shares)
    same = screen.score({1: lg.rosters[1], 2: lg.rosters[2]})
    assert 0 < same[1] < 9 and 0 < same[2] < 9
    pool = [p for p in ctx.values.index if p not in set(pids)]
    params = ScanParams(top_per_team=2, kinds=("1-1", "2-1"), partner_tol=5.0, naive_tol=99.0, top_po_per_team=0)
    rows, n = screen_trades(screen, lg, 1, ctx.values, 13, pool, params)
    assert n == 13 * 13 + 78 * 13 and 1 <= len(rows) <= 2
    assert all(r["proxy_me"] > 0 for r in rows)
    po_weeks = list(st.playoff_weeks)
    po = Screen(base, lg, ctx.proj.df, ctx.values, st, games_per_week(ctx.nba, ctx.calendar, po_weeks), shares,
                weeks=po_weeks)
    rows_po, _ = screen_trades(screen, lg, 1, ctx.values, 13, pool,
                               ScanParams(top_per_team=2, kinds=("1-1",), partner_tol=5.0, naive_tol=99.0,
                                          top_po_per_team=1), po)
    assert 1 <= len(rows_po) <= 3 and len({id(r) for r in rows_po}) == len(rows_po)
    assert all(r["proxy_me"] > 0 or r["proxy_po_me"] > 0 for r in rows_po)
    spec = SetSpec(ctx, pool, sim_kw={"playoff_teams": 2})
    simulate_shortlist(rows, lg, 1, {"blend": spec, "market": spec}, 13, n_sims=60, seed=3, refill_skip=0)
    table = trade_rows(rows, ctx.values, ctx.proj.df, ctx.nba, ctx.calendar, st.playoff_weeks, gpw, lg,
                       ["blend", "market"])
    for r in table:
        a, b = r["sim"]["blend"], r["sim"]["market"]
        assert a["me"] == b["me"]  # same set twice -> identical paired deltas
        assert r["helps_all"] == (a["verdict"] == "helps")
        assert r["partner_ok"] == (a["partner"]["p_playoffs"]["delta"] >= -0.01)
        sched = r["decomposition"]["schedule"]
        assert len(sched["d_playoff_games_by_week"]) == len(st.playoff_weeks)
        assert r["decomposition"]["projection_disagreement"] == {"market": {"p_playoffs": 0.0, "p_title": 0.0}}
    # stage 2 (M4): fresh seeds, seed-averaged, sorted by class
    by_label = {r["trade"].label(ctx.values["name"]): r for r in rows}
    ep = EvalParams(n_sims=40, seeds=(11, 12), refill_skip=0)
    resimulate_top(table, by_label, lg, 1, {"blend": spec}, 13, ep, top=1)
    rs = table[0]["resim"]
    assert rs["seeds"] == [11, 12] and rs["by_set"]["blend"]["me"]["p_title"]["n_seeds"] == 2
    assert rs["class"] in {"helps", "speculative", "floor_only", "noise", "hurts", "mixed"}
