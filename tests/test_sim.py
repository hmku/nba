import json
from datetime import date

import numpy as np
import pytest
from typer.testing import CliRunner

from fantasy.draft.order import draft_order
from fantasy.league.settings import LeagueSettings
from fantasy.model.lines import load_projections
from fantasy.sim.context import build_context
from fantasy.sim.engine import SimParams, bracket_positions, priority_values
from fantasy.sim.league import LeagueState, complete_rosters, from_draft, from_json
from fantasy.sim.schedule import (
    allstar_break,
    build_calendar,
    fill_tbd_games,
    fit_week1_end,
    load_schedule_json,
    parse_bbref_month,
    round_robin,
    schedule_to_json,
    uniform_schedule,
)

TEAMS = list(range(1, 13))


@pytest.fixture(scope="module")
def ctx(proj_path):
    return build_context(load_projections(proj_path), LeagueSettings(), TEAMS, nba=uniform_schedule(["TST"]))


def _snake_league(ctx, seed=0, noise=1.0):
    empty = LeagueState(rosters={t: [] for t in TEAMS}, my_team=1, source="test")
    rem = [(p.overall, p.slot) for p in draft_order(12, 13, "snake_3rr")]
    return complete_rosters(empty, rem, ctx.values, ctx.market, ctx.settings, seed=seed, noise=noise)


def _params(**kw):
    # mechanics tests run without IL replacement (the default since season-sim-0.6.0); IL tests opt in explicitly
    base = dict(n_sims=300, seed=1, il_replacement=False)
    base.update(kw)
    return SimParams(**base)


# ---------------------------------------------------------------- schedules
def test_round_robin_each_team_once_per_week_and_all_pairs_meet():
    s = round_robin(TEAMS, 17)
    assert s.validate(TEAMS) == []
    for w in range(1, 18):
        seen = [t for p in s.weeks[w] for t in p]
        assert sorted(seen) == TEAMS
    pairs = {frozenset(p) for w in range(1, 12) for p in s.weeks[w]}
    assert len(pairs) == 66  # every pair exactly once in the first 11 weeks
    assert s.weeks[12] == s.weeks[1]
    assert s.opponent(1, 1) is not None


def test_round_robin_odd_team_count_has_byes():
    s = round_robin([1, 2, 3, 4, 5], 5)
    for w in range(1, 6):
        assert len(s.weeks[w]) == 2


def test_calendar_week1_and_allstar_merge():
    cal = build_calendar(20, start=date(2026, 10, 20))
    assert cal[0].start == date(2026, 10, 20) and cal[0].end == date(2026, 10, 25)
    assert cal[1].start.weekday() == 0 and (cal[1].end - cal[1].start).days == 6
    merged = build_calendar(20, start=date(2026, 10, 20), merge=(date(2027, 2, 19), date(2027, 2, 24)))
    long = [w for w in merged if (w.end - w.start).days == 13]
    assert len(long) == 1 and long[0].start == date(2027, 2, 15)
    assert merged[-1].week == 20
    longw1 = build_calendar(3, start=date(2026, 10, 20), week1_end=date(2026, 11, 1))
    assert longw1[1].start == date(2026, 11, 2)


def test_calendar_fitted_to_playoff_end_date():
    """Yahoo settings: weeks 18-20 end Sun 2027-03-21. With Mon-Sun weeks and the All-Star merge that
    requires a two-week week 1 (Oct 20 - Nov 1) and puts the playoffs on Mar 1-7, 8-14, 15-21."""
    asb = (date(2027, 2, 19), date(2027, 2, 24))
    w1 = fit_week1_end(20, date(2027, 3, 21), start=date(2026, 10, 20), merge=asb)
    assert w1 == date(2026, 11, 1)
    cal = build_calendar(20, start=date(2026, 10, 20), week1_end=w1, merge=asb)
    assert [(w.start, w.end) for w in cal[17:]] == [
        (date(2027, 3, 1), date(2027, 3, 7)), (date(2027, 3, 8), date(2027, 3, 14)),
        (date(2027, 3, 15), date(2027, 3, 21))]
    assert cal[16].start == date(2027, 2, 15) and cal[16].end == date(2027, 2, 28)  # All-Star week 17
    # without the All-Star merge week 1 would have to absorb three weeks
    assert fit_week1_end(20, date(2027, 3, 21), start=date(2026, 10, 20)) == date(2026, 11, 8)
    with pytest.raises(ValueError):
        fit_week1_end(20, date(2027, 3, 20), start=date(2026, 10, 20), merge=asb)  # not a Sunday
    with pytest.raises(ValueError):
        fit_week1_end(20, date(2027, 2, 28), start=date(2026, 10, 20), merge=asb)  # too early


def test_context_calendar_follows_settings(ctx):
    assert ctx.calendar[-1].end == date(2027, 3, 21) and ctx.calendar[-1].week == 20
    assert ctx.calendar[17].start == date(2027, 3, 1)
    s = LeagueSettings(playoff_end_date="2027-03-28")
    c2 = build_context(ctx.proj, s, TEAMS, nba=ctx.nba)
    assert c2.calendar[-1].end == date(2027, 3, 28) and c2.calendar[0].end == date(2026, 11, 8)


def test_uniform_schedule_is_3_5_games_per_week():
    s = uniform_schedule(["AAA", "BBB", "CCC"], date(2026, 10, 20), date(2026, 12, 14))
    _, M = s.plays_matrix([date.fromordinal(date(2026, 10, 20).toordinal() + k) for k in range(56)])
    assert np.allclose(M[:-1].sum(axis=1) / 8, 3.5)


def test_parse_bbref_month_and_tbd_fill():
    row = ('<tr ><th scope="row" class="left " data-stat="date_game" csk="202610200DET" ><a>Tue</a></th>'
           '<td data-stat="visitor_team_name" csk="BOS.202610200DET" ><a>Boston</a></td>'
           '<td data-stat="home_team_name" csk="DET.202610200DET" ><a>Detroit</a></td></tr>')
    assert parse_bbref_month("<table>" + row + row.replace("BOS", "NYK").replace("DET", "CHO") + "</table>") == [
        ("2026-10-20", "BOS", "DET"), ("2026-10-20", "NYK", "CHO")]
    s = uniform_schedule(["AAA", "BBB"], date(2026, 10, 20), date(2026, 11, 30))
    s.games = [g for g in s.games if not (date(2026, 11, 1) <= g[0] <= date(2026, 11, 30))] + \
        [(date(2026, 12, 20), "AAA", "BBB")]
    filled, added = fill_tbd_games(s, target=20)
    assert added > 0
    from collections import Counter
    c = Counter(t for _, v, h in filled.games for t in ({v, h}))
    assert c["AAA"] >= 20 and c["BBB"] >= 20


def test_allstar_break_detection():
    s = uniform_schedule(["AAA", "BBB"], date(2026, 10, 20), date(2027, 4, 11))
    s.games = [g for g in s.games if not (date(2027, 2, 13) <= g[0] <= date(2027, 2, 18))]
    assert allstar_break(s) == (date(2027, 2, 13), date(2027, 2, 18))


def test_schedule_json_roundtrip(tmp_path):
    cal = build_calendar(20)
    s = round_robin(TEAMS, 17)
    p = tmp_path / "s.json"
    p.write_text(schedule_to_json(s, cal))
    back = load_schedule_json(p)
    assert back.weeks[5] == s.weeks[5] and len(back.calendar) == 20 and back.calendar[17].week == 18


# ---------------------------------------------------------------- league state
def test_complete_rosters_fills_without_duplicates(ctx):
    lg = _snake_league(ctx)
    assert all(len(v) == 13 for v in lg.rosters.values())
    allp = [p for v in lg.rosters.values() for p in v]
    assert len(allp) == len(set(allp)) == 156
    assert sum(len(v) for v in lg.projected.values()) == 156 and "expected_picks" in lg.source


def test_from_draft_partial_and_reserved(ctx):
    draft = {"draft_id": "mock-x", "num_teams": 12, "num_rounds": 13, "order_type": "snake_3rr", "my_slot": 1,
             "config": {}}
    picks = [{"overall_pick": i + 1, "team_slot": pk.slot, "player_id": ctx.market[i]}
             for i, pk in enumerate(draft_order(12, 13, "snake_3rr")[:5])]
    lg = from_draft(draft, picks)
    assert lg.rosters[1] == [ctx.market[0]] and lg.rosters[5] == [ctx.market[4]] and lg.rosters[12] == []
    from fantasy.sim.league import remaining_order
    rem = remaining_order(draft, picks)
    assert len(rem) == 156 - 5
    target = ctx.market[5]  # the next market player: others would take him first
    full = complete_rosters(lg, rem, ctx.values, ctx.market, ctx.settings, seed=0, noise=0.0,
                            my_plan=[target], reserved={target})
    assert target in full.rosters[1]


def test_league_json(tmp_path):
    p = tmp_path / "lg.json"
    p.write_text(json.dumps({"my_team": 3, "teams": {"3": {"name": "Me", "players": ["a"]}, "4": ["b", "c"]}}))
    lg = from_json(p)
    assert lg.my_team == 3 and lg.rosters == {3: ["a"], 4: ["b", "c"]} and lg.team_name(3) == "Me"
    assert lg.with_change(3, ["d"], ["a"]).rosters[3] == ["d"]
    with pytest.raises(ValueError):
        lg.with_change(3, ["b"], [])


# ---------------------------------------------------------------- engine
def test_deterministic_given_seed(ctx):
    lg = _snake_league(ctx)
    a = ctx.simulator(_params(n_sims=100)).run(lg)
    b = ctx.simulator(_params(n_sims=100)).run(lg)
    c = ctx.simulator(_params(n_sims=100, seed=2)).run(lg)
    assert np.array_equal(a.totals, b.totals) and np.array_equal(a.champion, b.champion)
    assert not np.array_equal(a.totals, c.totals)


def test_stronger_team_more_likely_to_make_playoffs(ctx):
    # team 1 gets the 13 best players by value, everybody else snake-drafts the rest
    best = list(ctx.values.index[:13])
    rest = [p for p in ctx.market if p not in best]
    rosters = {1: best}
    for i, t in enumerate(TEAMS[1:]):
        rosters[t] = rest[i::11][:13]
    lg = LeagueState(rosters=rosters, my_team=1, source="test")
    res = ctx.simulator(_params()).run(lg)
    p = res.playoff.mean(axis=0)
    assert p[0] > 0.9 and p[0] == p.max()
    assert (res.champion == 0).mean() > 0.3
    assert res.cat_wins[:, 0].mean() > res.cat_wins[:, 1:].mean() + 10
    # all standings ranks are a permutation each sim
    assert (np.sort(res.rank, axis=1) == np.arange(1, 13)).all()


def test_turnovers_lower_is_better(ctx):
    sim = ctx.simulator(_params(n_sims=10))
    C = len(sim.cats)
    ti = [c.key for c in sim.cats].index("tov")
    a, b = np.zeros(C, dtype=np.float32), np.zeros(C, dtype=np.float32)
    a[ti], b[ti] = 10, 20
    w, lo = sim.compare(a, b)
    assert w[ti] and not lo[ti]
    pi = [c.key for c in sim.cats].index("pts")
    a[pi], b[pi] = 10, 20
    w, lo = sim.compare(a, b)
    assert lo[pi] and not w[pi]


def test_fg_pct_is_makes_over_attempts(ctx):
    """Team FG% must be sum(makes)/sum(attempts), not the mean of player percentages."""
    df = ctx.proj.df
    pct = df["fgm"] / df["fga"]
    hi_vol = df["fga"].idxmax()
    lo_pct = pct.drop(hi_vol).idxmin()
    others = [p for p in df.index if p not in (hi_vol, lo_pct)][:2]
    lg = LeagueState(rosters={1: [hi_vol, lo_pct], 2: others}, my_team=1, source="t")
    prm = _params(n_sims=2000, vol_sd=0, stat_sd=0, fg_pct_sd=0, ft_pct_sd=0, rest_share=0, streaming=False)
    sim = ctx.simulator(prm)
    res = sim.run(lg)
    ci = res.cats.index("fg_pct")
    got = float(res.totals[:, :, 0, ci][res.games[:, :, 0] > 0].mean())
    a = df.loc[[hi_vol, lo_pct]]
    w = a["gp"].to_numpy()  # expected games played weight each player's volume
    makes_over_att = float((a["fgm"] * w).sum() / (a["fga"] * w).sum())
    mean_of_pcts = float(pct.loc[[hi_vol, lo_pct]].mean())
    assert abs(got - makes_over_att) < abs(got - mean_of_pcts)
    assert abs(got - makes_over_att) < 0.012


def test_lineup_cap_limits_player_games(ctx):
    # 16 players on one NBA team (synthetic: everyone is "TST") -> all play the same days
    ids = list(ctx.values.index[:16])
    lg = LeagueState(rosters={1: ids, 2: list(ctx.values.index[16:32])}, my_team=1, source="t")
    capped = ctx.simulator(_params(n_sims=200, streaming=False)).run(lg)
    loose = ctx.simulator(_params(n_sims=200, streaming=False, active=16)).run(lg)
    days = np.array([len(w.days()) for w in capped.weeks])
    _, M = ctx.nba.plays_matrix([d for w in capped.weeks for d in w.days()])
    game_days = np.add.reduceat(M[0].astype(int), np.cumsum(np.r_[0, days[:-1]]))
    assert (capped.games[:, :, 0] <= 10 * game_days[None, :] + 1e-6).all()
    assert capped.games[:, :, 0].mean() < loose.games[:, :, 0].mean() - 1
    pts = capped.cats.index("pts")
    assert capped.totals[:, :, 0, pts].mean() < loose.totals[:, :, 0, pts].mean()


def test_streaming_adds_games(ctx):
    lg = _snake_league(ctx)
    on = ctx.simulator(_params(n_sims=100)).run(lg)
    off = ctx.simulator(_params(n_sims=100, streaming=False)).run(lg)
    assert on.games.mean() > off.games.mean()
    days = max(len(w.days()) for w in on.weeks)
    assert on.stream_games.max() <= on.params["stream_cap_games_per_week"] * days / 7 + 1e-4


def test_injury_spells_miss_whole_weeks(ctx):
    sim = ctx.simulator(_params(n_sims=400))
    pid = ctx.values.index[0]
    arr = sim._player_arrays([pid])
    played = arr["health"][:, 0]
    wk = np.stack([played[:, a:b].sum(-1) for a, b in sim.week_slices], axis=1)
    p_zero_week = (wk == 0).mean()
    assert p_zero_week > 0.03  # spells, not iid misses (iid at ~15% would almost never zero a 3-4 game week)
    gp = float(ctx.proj.df.loc[pid, "gp"])
    team_games = sim.plays[0].sum()
    assert abs(played.sum(1).mean() / team_games - gp / 82) < 0.08


@pytest.mark.parametrize("rest", [0.25, 0.0])
def test_availability_flat_at_gp_share_every_week(ctx, rest):
    """Regression (season-sim-0.7.0): spell placement must not make availability U-shaped or biased low."""
    from fantasy.sim.engine import SeasonSimulator

    pid = ctx.values.index[0]
    for gp in (30, 45, 60, 75):
        df = ctx.proj.df.copy()
        df.loc[pid, ["gp", "gp_sd", "status"]] = [gp, 10.0, ""]
        sim = SeasonSimulator(df, ctx.values, ctx.replacement, ctx.settings, ctx.nba, ctx.calendar, ctx.matchups,
                              _params(n_sims=8000, rest_share=rest, use_playoff_mult=False))
        h = sim._player_arrays([pid])["health"][:, 0]
        plays = sim.plays[sim.team_row[str(df.loc[pid, "team"])]]
        wk = np.array([h[:, a:b].sum() / (plays[a:b].sum() * len(h)) for a, b in sim.week_slices])
        assert np.abs(wk - gp / 82).max() < 0.02, (gp, rest, wk.round(3))
        # the fitted games-played sd is not inflated by the placement (Beta sd 10 games)
        assert abs(h.sum(1).std() / plays.sum() * 82 - 10.0) < 1.0


def test_bracket_and_playoffs(ctx):
    assert bracket_positions(8) == [1, 8, 4, 5, 2, 7, 3, 6]
    sim = ctx.simulator(_params(n_sims=4))
    W, T, C = len(sim.calendar), 12, len(sim.cats)
    totals = np.zeros((4, W, T, C), dtype=np.float32)
    tov = [c.key for c in sim.cats].index("tov")
    strength = np.arange(T, dtype=np.float32)  # team index 11 strongest
    totals[:] = strength[None, None, :, None]
    totals[..., tov] = -strength[None, None, :]  # fewer TO for stronger teams
    week_pos = {w.week: i for i, w in enumerate(sim.calendar)}
    seeds = np.tile(np.array([0, 1, 2, 3, 4, 11]), (4, 1))  # seed 6 is the strongest team
    champ, runner = sim._playoffs(totals, seeds, week_pos)
    # wk18: 4v5 -> team 4, 3v6 -> team 11 (1, 2 byes); wk19: team 4 beats seed 1, team 11 beats seed 2
    assert (champ == 11).all() and (runner == 4).all()
    # seed 1 strongest overall but awful in week 18: the bye protects it
    t2 = totals.copy()
    t2[:, :, 0, :] = 100
    t2[:, :, 0, tov] = -100
    t2[:, week_pos[18], 0, :] = -100
    t2[:, week_pos[18], 0, tov] = 1000
    champ2, _ = sim._playoffs(t2, seeds, week_pos)
    assert (champ2 == 0).all()
    # ties in categories go to the higher seed
    flat = np.zeros_like(totals)
    champ3, runner3 = sim._playoffs(flat, seeds, week_pos)
    assert (champ3 == 0).all() and (runner3 == 1).all()


def test_playoff_reseeding(ctx):
    """Seeds 1..6 = teams 0..5. Week 18: 4 beats 5, 6 beats 3. Week 19 strengths: seed 1 beats seed 6
    but loses to seed 4. Re-seeded (league setting): 1 v 6 and 2 v 4 -> seed 1 survives; fixed
    bracket: 1 v 4 -> seed 1 is out."""
    W, T = len(ctx.calendar), 12
    week_pos = {w.week: i for i, w in enumerate(ctx.calendar)}
    seeds = np.tile(np.arange(6), (2, 1))
    sim = ctx.simulator(_params(n_sims=2))
    tov = [c.key for c in sim.cats].index("tov")
    totals = np.zeros((2, W, T, len(sim.cats)), dtype=np.float32)

    def set_week(week, strength):  # strength by team index; higher = better in every category
        st = np.asarray(strength, dtype=np.float32)
        full = np.zeros(T, dtype=np.float32)
        full[: len(st)] = st
        totals[:, week_pos[week]] = full[None, :, None]
        totals[:, week_pos[week], :, tov] = -full[None, :]

    set_week(18, [9, 9, 1, 5, 2, 8])  # 4 (idx 3) beats 5; 6 (idx 5) beats 3
    set_week(19, [5, 1, 0, 9, 0, 2])  # seed 1 > seed 6, seed 1 < seed 4, seed 4 > seed 2
    set_week(20, [5, 1, 0, 3, 0, 2])
    assert sim.reseed is True  # LeagueSettings default (verified: reseeding yes)
    champ, runner = sim._playoffs(totals, seeds, week_pos)
    assert (champ == 0).all() and (runner == 3).all()  # final: seed 1 v seed 4 in week 20
    fixed = ctx.simulator(_params(n_sims=2, reseed=False))
    champ_f, _ = fixed._playoffs(totals, seeds, week_pos)
    assert (champ_f == 3).all()  # seed 1 eliminated by seed 4 in week 19


def test_report_outputs(ctx):
    from fantasy.sim.report import matchup_report, paired_delta, season_summary

    lg = _snake_league(ctx)
    sim = ctx.simulator(_params(n_sims=200))
    res = sim.run(lg)
    s = season_summary(res, lg, 1)
    assert len(s["league_table"]) == 12
    assert abs(sum(r["p_playoffs"] for r in s["league_table"]) - 6) < 1e-3
    assert abs(sum(r["p_title"] for r in s["league_table"]) - 1) < 1e-3
    assert len(s["my_team"]["weekly_matchups"]) == 17
    assert abs(sum(s["my_team"]["final_standing_dist"].values()) - 1) < 1e-3
    assert set(s["team_profiles"]["2"]["rank"]) == set(res.cats)
    m = matchup_report(res, lg, 1, 3)
    assert m["opponent"] == res.matchups.opponent(1, 3) and 0 <= m["p_win"] <= 1
    # roster change with common random numbers: dropping the best player hurts
    best = max(lg.rosters[1], key=lambda p: ctx.values.loc[p, "value"])
    fa = [p for p in ctx.values.index if all(p not in v for v in lg.rosters.values())][-1]
    alt = sim.run(lg.with_change(1, [fa], [best]))
    d = paired_delta(res, alt, 1)
    assert d["exp_cat_wins"]["delta"] < 0
    same = paired_delta(res, sim.run(lg), 1)
    assert same["p_playoffs"]["delta"] == 0 and same["exp_cat_wins"]["delta_se"] == 0


# ---------------------------------------------------------------- CLI + persistence
def test_cli_season_compare_and_draft_check(proj_path, db_url, tmp_path):
    from sqlalchemy import select

    from fantasy.cli import app
    from fantasy.db.engine import get_engine
    from fantasy.db.schema import model_runs

    r = CliRunner()
    nba = tmp_path / "missing.csv"  # -> uniform fallback, no network/data dependency
    common = ["--projections", str(proj_path), "--nba-schedule", str(nba), "--json"]
    out = r.invoke(app, ["draft", "init", "--draft-id", "mock-s1", "--mock", "--json"])
    assert out.exit_code == 0, out.output
    out = r.invoke(app, ["sim", "season", "--draft-id", "mock-s1", "--complete-rosters", "--sims", "60", *common])
    assert out.exit_code == 0, out.output
    js = json.loads(out.output)
    assert js["ok"] and js["my_team"]["team"] == 1 and js["run_id"]
    assert any("uniform 3.5" in w for w in js["warnings"]) and any("EXPECTED" in w for w in js["warnings"])
    with get_engine().connect() as c:
        row = c.execute(select(model_runs).where(model_runs.c.run_id == js["run_id"])).mappings().one()
    assert row["kind"] == "season_sim" and row["inputs"]["projections_sha256"] and row["summary"]["my_team"]
    roster = js["rosters"]["1"]["players"]
    out = r.invoke(app, ["sim", "compare", "--draft-id", "mock-s1", "--complete-rosters", "--sims", "60",
                         "--drop", roster[0], "--add", "player-250", *common])
    assert out.exit_code == 0, out.output
    assert "delta" in json.loads(out.output)["p_playoffs"] and isinstance(json.loads(out.output)["notes"], list)
    out = r.invoke(app, ["sim", "matchup", "--week", "2", "--draft-id", "mock-s1", "--complete-rosters",
                         "--sims", "60", *common])
    assert out.exit_code == 0, out.output
    assert len(json.loads(out.output)["categories"]) == 9
    out = r.invoke(app, ["sim", "draft-check", "--draft-id", "mock-s1", "--candidates", "player-000,player-001",
                         "--sims", "40", *common])
    assert out.exit_code == 0, out.output
    dc = json.loads(out.output)
    assert [c["player_id"] for c in dc["candidates"]] == ["player-000", "player-001"]
    assert dc["candidates"][0]["p_playoffs_diff_vs_first"] == 0
    assert dc["candidates"][1]["my_completed_roster"][0] == "player-001"
    out = r.invoke(app, ["sim", "season", "--draft-id", "nope", *common])
    assert out.exit_code == 1 and not json.loads(out.output)["ok"]


# ---------------------------------------------------------------- post-draft: names, partial schedules, H2H matrix
def test_schedule_json_team_names_and_partial_weeks(tmp_path, proj_path):
    from fantasy.sim.schedule import fill_missing_weeks

    names = {f"Team {t}": t for t in TEAMS}
    p = tmp_path / "s.json"
    wk1 = [["team 1", "Team 7"], [2, 8], ["3", 9], [4, 10], [5, 11], [6, 12]]
    p.write_text(json.dumps({"source": "muse scoreboard wk1", "weeks": [{"week": 1, "matchups": wk1}]}))
    s = load_schedule_json(p, names)
    assert s.weeks[1][0] == (1, 7) and s.weeks[1][2] == (3, 9) and s.calendar is None
    filled = fill_missing_weeks(s, TEAMS, list(range(1, 18)))
    assert filled.assumed_weeks == list(range(2, 18)) and filled.weeks[1] == s.weeks[1]
    assert filled.opponent(1, 1) == 7 and "round_robin" in filled.source
    p.write_text(json.dumps({"weeks": [{"week": 1, "matchups": [["Nobody", "Team 2"]]}]}))
    with pytest.raises(ValueError, match="unknown team"):
        load_schedule_json(p, names)
    # through build_context: partial week dates are ignored with a warning; names resolve via team_names
    p.write_text(json.dumps({"weeks": [{"week": 1, "start": "2026-10-20", "end": "2026-10-25", "matchups": wk1}]}))
    c = build_context(load_projections(proj_path), LeagueSettings(), TEAMS, schedule_file=p,
                      nba=uniform_schedule(["TST"]), team_names={t: f"Team {t}" for t in TEAMS})
    assert c.matchups.opponent(1, 1) == 7 and c.matchups.assumed_weeks == list(range(2, 18))
    assert any("ignored" in w for w in c.warnings) and any("ASSUMED round robin" in w for w in c.warnings)
    info = c.matchup_info()
    assert info["assumed_weeks"][0] == 2 and not info["all_assumed"]


def test_no_schedule_is_all_assumed(ctx):
    info = ctx.matchup_info()
    assert info["all_assumed"] and info["assumed_weeks"] == list(range(1, 18)) and "ASSUMPTION" in info["note"]


def test_weekly_h2h_matrix(ctx):
    from fantasy.sim.report import season_summary

    lg = _snake_league(ctx)
    res = ctx.simulator(_params(n_sims=100)).run(lg)
    s = season_summary(res, lg, 1)
    mx = s["my_team"]["weekly_h2h_matrix"]
    assert [w["week"] for w in mx] == list(range(1, 18)) and set(mx[0]["vs"]) == {str(t) for t in TEAMS[1:]}
    # the scheduled opponent's cell equals that week's weekly_matchups entry
    w3 = mx[2]
    wm = next(w for w in s["my_team"]["weekly_matchups"] if w["week"] == 3)
    assert w3["scheduled_opponent"] == wm["opponent"] and w3["vs"][str(wm["opponent"])]["p_win"] == wm["p_win"]
    assert wm["opponent_assumed"] and s["matchup_schedule"]["assumed_weeks"] == list(range(1, 18))
    assert set(w3["vs"]["2"]["cat_win_probs"]) == set(res.cats)


def test_team_names_and_league_json_from_draft():
    from fantasy.sim.league import league_json_from_draft, parse_team_names

    assert parse_team_names(["A", "B"], 12) == {1: "A", 2: "B"}
    assert parse_team_names({"names": {"2": "B"}}, 12) == {2: "B"}
    with pytest.raises(ValueError):
        parse_team_names(["A", "A"], 12)
    with pytest.raises(ValueError):
        parse_team_names({"13": "X"}, 12)
    draft = {"draft_id": "d1", "num_teams": 2, "num_rounds": 2, "order_type": "snake", "my_slot": 1, "config": {}}
    picks = [{"overall_pick": 1, "team_slot": 1, "player_id": "a"}, {"overall_pick": 2, "team_slot": 2, "player_id": "b"},
             {"overall_pick": 3, "team_slot": 2, "player_id": "c"}]
    js = league_json_from_draft(draft, picks, {1: "Me", 2: "You"}, "test")
    assert js["teams"]["2"] == {"name": "You", "players": ["b", "c"]} and js["draft_id"] == "d1"
    assert js["picks_recorded"] == 3 and js["picks_total"] == 4 and js["source"] == "test"


def test_cli_export_league_and_scenario(proj_path, db_url, tmp_path):
    from fantasy.cli import app

    r = CliRunner()
    from fantasy.draft import store

    assert r.invoke(app, ["draft", "init", "--draft-id", "mock-x1", "--mock", "--json"]).exit_code == 0
    d = store.get_draft("mock-x1")
    for i in range(12):
        store.record_pick(d, i + 1, f"player-{i:03d}", f"P{i}", "manual")
    names = tmp_path / "names.json"
    names.write_text(json.dumps({"source": "t", "names": [f"T{i}" for i in range(1, 13)]}))
    lf = tmp_path / "league.json"
    out = r.invoke(app, ["sim", "export-league", "--draft-id", "mock-x1", "--names-file", str(names), "--out", str(lf),
                         "--json"])
    assert out.exit_code == 0, out.output
    js = json.loads(out.output)
    assert js["picks_recorded"] == 12 and js["teams"]["3"]["name"] == "T3"
    out = r.invoke(app, ["sim", "season", "--league-file", str(lf), "--sims", "40", "--projections", str(proj_path),
                         "--nba-schedule", str(tmp_path / "none.csv"), "--scenario", "post-draft: actual rosters",
                         "--json"])
    assert out.exit_code == 0, out.output
    s = json.loads(out.output)
    assert s["scenario"] == "post-draft: actual rosters" and s["draft_id"] == "mock-x1"
    assert s["matchup_schedule"]["all_assumed"] and s["my_team"]["name"] == "T1"


def test_from_yahoo_capture_maps_team_ids_to_slots(tmp_path):
    from fantasy.cli import app
    from fantasy.sim.schedule import from_yahoo_capture

    cap = {"source": "test", "teams": {"11": {"name": "Me", "draft_slot": 1}, "5": {"name": "B", "draft_slot": 12},
                                       "1": {"name": "C", "draft_slot": 3}, "2": {"name": "D", "draft_slot": 4}},
           "weeks": [{"week": 1, "start": "2026-10-20", "end": "2026-10-25", "matchups_yahoo_team_ids": [[11, 5], [1, 2]]},
                     {"week": 18, "start": "2027-03-01", "end": "2027-03-07", "matchups_yahoo_team_ids": []}]}
    out = from_yahoo_capture(cap)
    assert out["weeks"][0]["matchups"] == [[1, 12], [3, 4]] and "matchups" not in out["weeks"][1]
    assert out["team_names"]["12"] == "B" and out["weeks"][1]["end"] == "2027-03-07"
    p = tmp_path / "cap.json"
    p.write_text(json.dumps(cap))
    dst = tmp_path / "league_schedule.json"
    r = CliRunner().invoke(app, ["sim", "import-schedule", "--yahoo-capture", str(p), "--out", str(dst), "--json"])
    assert r.exit_code == 0, r.output
    assert load_schedule_json(dst).opponent(1, 1) == 12
    cap["weeks"][0]["matchups_yahoo_team_ids"] = [[11, 99]]
    with pytest.raises(ValueError, match="not in capture"):
        from_yahoo_capture(cap)


# ---------------------------------------------------------------- IL replacement (opt-in)
def _sim_with(ctx, df, **kw):
    from fantasy.sim.engine import SeasonSimulator

    return SeasonSimulator(df, ctx.values, ctx.replacement, ctx.settings, ctx.nba, ctx.calendar, ctx.matchups,
                           _params(**kw))


def test_il_replacement_off_paths_reproduce_default_exactly(ctx):
    lg = _snake_league(ctx)
    base = ctx.simulator(_params(n_sims=80)).run(lg)
    assert base.il_games is None
    for kw in ({"il_slots": 0}, {"il_min_spell_days": 1e9}):
        r = ctx.simulator(_params(n_sims=80, il_replacement=True, **kw)).run(lg)
        assert np.array_equal(base.totals, r.totals) and np.array_equal(base.games, r.games)
        assert np.array_equal(base.rank, r.rank) and np.array_equal(base.champion, r.champion)
        assert r.il_games is not None and r.il_games.sum() == 0


def test_il_replacement_adds_games_only_during_long_spells(ctx):
    lg = _snake_league(ctx)
    off = ctx.simulator(_params(n_sims=150)).run(lg)
    sim = ctx.simulator(_params(n_sims=150, il_replacement=True, il_min_spell_days=10))
    on = sim.run(lg)
    assert on.il_games.sum() > 0
    assert (on.games >= off.games - 1e-4).all()  # IL fills open slots; streaming is still capped
    days = max(len(w.days()) for w in on.weeks)
    assert on.stream_games.max() <= on.params["stream_cap_games_per_week"] * days / 7 + 1e-4
    # independently: recorded spells are >= the threshold and the player is never healthy inside them
    pids = list(dict.fromkeys(p for t in lg.team_ids for p in lg.rosters[t]))
    arr = sim._player_arrays(pids)
    s, e = arr["il_start"][:, :-1], arr["il_end"][:, :-1]
    ln = e - s
    spell = ln[..., 0::2] + ln[..., 1::2]  # each spell is at most 2 pieces (wrapped past the window end)
    assert ((spell == 0) | (spell >= 10 - 1e-9)).all() and (spell > 0).any()
    t_mid = sim.fday_offset + 0.5
    inside = ((t_mid >= s[..., None]) & (t_mid < e[..., None])).any(axis=2)  # (N, P, D)
    assert not (inside & arr["health"][:, :-1]).any()
    # team-week IL slot-days = sum over days of min(#rostered players inside a long spell, il_slots)
    pidx = {p: i for i, p in enumerate(pids)}
    for ti, t in enumerate(lg.team_ids[:3]):
        js = [pidx[p] for p in lg.rosters[t]]
        n = np.minimum(inside[:, js].sum(axis=1), 3)  # (N, D)
        want = np.stack([n[:, a:b].sum(1) for a, b in sim.week_slices], axis=1)
        assert np.array_equal(on.il_slot_days[:, :, ti], want)


def test_il_replacement_capped_at_il_slots_and_symmetric(ctx):
    lg = _snake_league(ctx)
    df = ctx.proj.df.copy()
    hurt = lg.rosters[1][:5]
    df.loc[hurt, "status"] = "out_for_season"
    df.loc[hurt, "gp"] = 0.0
    sim = _sim_with(ctx, df, n_sims=60, il_replacement=True)
    r = sim.run(lg)
    days = np.array([b - a for a, b in sim.week_slices], dtype=float)
    assert (r.il_slot_days <= 3 * days[None, :, None] + 1e-6).all()
    assert np.allclose(r.il_slot_days[:, :, 0], 3 * days[None, :])  # 5 out all season -> 3 slots every day
    per_rep = sim.team_game_share * sim.p.il_rep_availability
    max_wk = np.array([3 * per_rep[a:b].sum() for a, b in sim.week_slices])
    assert (r.il_games[:, :, 0] <= max_wk[None, :] + 1e-4).all() and r.il_games[:, :, 0].mean() > 0
    # symmetric: swapping two teams' rosters swaps their IL usage exactly (player-keyed random streams)
    sw = LeagueState(rosters={**lg.rosters, 1: lg.rosters[2], 2: lg.rosters[1]}, my_team=1, source="t")
    r2 = sim.run(sw)
    assert np.array_equal(r.il_games[:, :, 0], r2.il_games[:, :, 1])
    assert np.array_equal(r.il_slot_days[:, :, 1], r2.il_slot_days[:, :, 0])


def test_il_replacement_position_aware(ctx):
    from fantasy.inseason.possim import PositionAwareSimulator

    lg = _snake_league(ctx)
    mk = lambda **kw: PositionAwareSimulator(ctx.proj.df, ctx.values, ctx.replacement, ctx.settings, ctx.nba,  # noqa: E731
                                             ctx.calendar, ctx.matchups, _params(n_sims=60, **kw))
    off, on = mk().run(lg), mk(il_replacement=True).run(lg)
    assert on.il_games.sum() > 0 and (on.games >= off.games - 1e-4).all()


def test_il_replacement_is_default_since_0_6_0():
    from fantasy.sim import SIM_VERSION
    assert SimParams().il_replacement is True
    assert SIM_VERSION == "season-sim-0.10.0"


# ---------------------------------------------------------------- roster cap (season-sim-0.8.0)
def _capped_league(ctx, extra=True, gp_out=55.0):
    """Team 1 = its 13 snake picks (+ the best undrafted player); its 5th-best is listed out (in a spell from day 0)."""
    lg = _snake_league(ctx)
    df = ctx.proj.df.copy()
    hurt = lg.rosters[1][4]
    df.loc[hurt, "status"] = "out"
    df.loc[hurt, "gp"] = gp_out
    if extra:
        taken = {p for ps in lg.rosters.values() for p in ps}
        fa = next(p for p in ctx.values.sort_values("value", ascending=False).index if p not in taken)
        lg.rosters[1] = lg.rosters[1] + [fa]
    return lg, df, hurt


def _value_rows(sim, lg, t):
    val = priority_values(sim.values)
    return sorted(dict.fromkeys(lg.rosters[t]), key=lambda p: -float(val.get(p, -99.0)))


def test_roster_cap_13_plus_il_only_13_non_il_after_return(ctx):
    lg, df, hurt = _capped_league(ctx)
    sim = _sim_with(ctx, df, n_sims=200, il_replacement=True)
    r = sim.run(lg)
    D = len(sim.fdays)
    rows = r.cap_rosters[0]
    assert rows == _value_rows(sim, lg, 1)
    assert len(rows) == 14 and sim.active_roster == 13 == ctx.settings.num_rounds
    dd = r.cap_drop_day[:, 0, :14]
    rel = dd < D
    assert (rel.sum(axis=1) <= 1).all() and rel.any(axis=1).mean() > 0.2  # at most one release, and it happens
    # independent check on the raw draws: every day, rostered minus IL-slotted players <= 13; a release happens on a
    # day the 14 would otherwise exceed it and hits the lowest-value player not in a spell
    pids = list(dict.fromkeys(p for t in lg.team_ids for p in _value_rows(sim, lg, t)))
    arr = sim._player_arrays(pids)
    js = [pids.index(p) for p in rows]
    s, e = arr["il_start"][:, js], arr["il_end"][:, js]  # (N, 14, 4)
    t_mid = sim.fday_offset + 0.5
    tm = t_mid[None, None, :, None]
    out = ((tm >= s[:, :, None, :]) & (tm < e[:, :, None, :])).any(axis=3)  # (N, 14, D) in an IL-qualifying spell
    assert out[:, rows.index(hurt), 0].all()  # listed out: in his spell (an IL slot) from day 0
    alive = np.arange(D)[None, None, :] < dd[..., None]
    non_il = alive.sum(axis=1) - np.minimum((out & alive).sum(axis=1), sim.il_slots)
    assert (non_il <= 13).all()
    for n in np.flatnonzero(rel.any(axis=1))[:40]:
        r_, d = int(np.flatnonzero(rel[n])[0]), int(dd[n].min())
        assert not out[n, r_, d] and (d == 0 or out[n, :, d - 1].any())  # healthy that day; someone was Out before
        assert all(out[n, k, d] for k in range(r_ + 1, 14))  # every lower-value player is Out that day
    # the released player accumulates nothing from his release day (health cleared in the arrays the run uses)
    sim._apply_roster_cap(arr, np.array([js]), np.ones((1, 14, D), dtype=bool))
    for n in np.flatnonzero(rel.any(axis=1))[:40]:
        r_ = int(np.flatnonzero(rel[n])[0])
        assert not arr["health"][n, js[r_], int(dd[n, r_]):].any()


def test_roster_cap_keeps_injured_star_releases_worst_per_game(ctx):
    """season-sim-0.9.0 regression (2026-11-16, Leonard): a star listed out with few projected games has the lowest
    SEASON value on his team, but is never the one released on his return; lineup rows follow per-game value."""
    lg = _snake_league(ctx)
    df = ctx.proj.df.copy()
    star = sorted(lg.rosters[1], key=lambda p: -float(priority_values(ctx.values).get(p, -99.0)))[2]
    df.loc[star, "status"] = "out"
    df.loc[star, "gp"] = 3.0  # season value collapses, per-game value does not
    taken = {p for ps in lg.rosters.values() for p in ps}
    fa = next(p for p in ctx.values.sort_values("value", ascending=False).index if p not in taken)
    lg.rosters[1] = lg.rosters[1] + [fa]
    from fantasy.model.lines import ProjectionSet
    from fantasy.model.valuation import compute_values
    from fantasy.sim.engine import SeasonSimulator

    values, _, repl = compute_values(ProjectionSet(df=df, path=ctx.proj.path, sha256=ctx.proj.sha256), ctx.settings)
    sim = SeasonSimulator(df, values, repl, ctx.settings, ctx.nba, ctx.calendar, ctx.matchups,
                          _params(n_sims=200, il_replacement=True))
    season, per_game = sim.values["value"], priority_values(sim.values)
    mates = [p for p in lg.rosters[1] if p != star]
    assert season[star] < min(season[p] for p in mates)  # the trap: last by season value
    assert per_game[star] > sorted(per_game[p] for p in mates)[-3]  # still top-3 per game
    r = sim.run(lg)
    rows, D = r.cap_rosters[0], len(sim.fdays)
    assert rows == _value_rows(sim, lg, 1) and rows.index(star) <= 2
    dd = r.cap_drop_day[:, 0, :14]
    assert (dd < D).any(axis=1).mean() > 0.1  # releases happen
    assert (dd[:, rows.index(star)] == D).all()  # never the star


def test_roster_cap_never_binds_at_13(ctx):
    lg, df, _ = _capped_league(ctx, extra=False)
    on = _sim_with(ctx, df, n_sims=100).run(lg)
    off = _sim_with(ctx, df, n_sims=100, roster_cap=False).run(lg)
    assert on.cap_drop_day is not None and (on.cap_drop_day == len(_sim_with(ctx, df).fdays)).all()
    assert off.cap_drop_day is None
    assert np.array_equal(on.totals, off.totals) and np.array_equal(on.rank, off.rank)  # IL replacement off here
    assert on.params["roster_cap"] is True and on.params["active_roster"] == 13 and off.params["roster_cap"] is False


def test_roster_cap_removes_il_inflation_paired(ctx):
    lg, df, hurt = _capped_league(ctx, gp_out=70.0)
    rows = _value_rows(_sim_with(ctx, df, n_sims=1), lg, 1)
    lowest = rows[-1] if rows[-1] != hurt else rows[-2]
    lg13 = lg.with_change(1, [], [lowest])
    d = {}
    for cap in (True, False):
        # every healthy player starts (active 13, no streaming) so depth shows up in the totals in this synthetic world
        sim = _sim_with(ctx, df, n_sims=1500, il_replacement=True, roster_cap=cap, active=13, streaming=False)
        a, b = sim.run(lg), sim.run(lg13)
        d[cap] = (a.cat_wins[:, 0] - b.cat_wins[:, 0]).mean()  # paired: same seeds, same player draws
    assert d[False] > 1.0  # without the cap the 14th player is a full-season extra
    assert abs(d[True]) < 0.35 * d[False]  # with it only the IL-period depth remains (real, and small)


def test_roster_cap_il_replacement_only_below_13(ctx):
    lg13, df, hurt = _capped_league(ctx, extra=False, gp_out=30.0)
    lg14, _, _ = _capped_league(ctx, extra=True, gp_out=30.0)
    sim = _sim_with(ctx, df, n_sims=200, il_replacement=True)
    r13, r14 = sim.run(lg13), sim.run(lg14)
    # week 1: the out player is in his spell from day 0 (gp 30 -> a long spell)
    assert (r13.il_slot_days[:, 0, 0] > 0).all() and (r14.il_slot_days[:, 0, 0] > 0).all()
    assert r13.il_games[:, 0, 0].mean() > 0  # 13 + 1 Out: a replacement fills open slots in week 1
    # 14 with one Out: the 14th man is the replacement; IL replacement only when a second player is also Out
    assert r14.il_games[:, :, 0].sum() < 0.8 * r13.il_games[:, :, 0].sum()
    assert r14.il_games[:, :, 0].sum() > 0
    assert np.array_equal(r13.il_games[:, :, 1:], r14.il_games[:, :, 1:])  # other teams untouched


def test_league_file_out_status_sets_out_now(tmp_path):
    p = tmp_path / "lg.json"
    p.write_text(json.dumps({"my_team": 1, "teams": {
        "1": {"players": ["a", "b", "c"], "lineup": {"c": "IL"}, "status": {"a": "Q", "c": "O", "zz": "O"}},
        "2": {"players": ["d"], "status": {"d": "INJ"}}}}))
    lg = from_json(p)
    assert lg.out_now == {"c", "d"} and lg.copy().out_now == {"c", "d"}


def test_roster_cap_counts_only_window_members_position_aware(ctx):
    """A mid-season swap (dropped player window (None, e), added (e, None)) is 13 -> 13: nobody is released."""
    from fantasy.inseason.possim import PositionAwareSimulator

    lg, df, _ = _capped_league(ctx)  # 14 players
    sim = PositionAwareSimulator(df, ctx.values, ctx.replacement, ctx.settings, ctx.nba, ctx.calendar,
                                 ctx.matchups, _params(n_sims=60, il_replacement=True))
    e = sim.fdays[40]
    swap = {lg.rosters[1][-1]: (e, None), lg.rosters[1][-2]: (None, e)}
    D = len(sim.fdays)
    assert (sim.run(lg, swap).cap_drop_day[:, 0] == D).all()
    assert (sim.run(lg).cap_drop_day[:, 0] < D).any()  # without the window the 14th is released at some point


def test_noop_trade_delta_zero_for_14_man_team_with_il_player(ctx):
    from fantasy.inseason.trade import Trade, evaluate_trades

    lg, df, hurt = _capped_league(ctx)
    lg.out_now = {hurt}
    sim = _sim_with(ctx, df, n_sims=100, il_replacement=True)
    base, rows = evaluate_trades(sim, lg, 1, [Trade(2, [], [])], ctx.values, ctx.settings.num_rounds)
    assert rows[0]["refill_moves"] == {}
    assert all(v["delta"] == 0 and v["delta_se"] == 0 for v in rows[0]["me"].values())


def test_yahoo_out_only_player_starts_out_but_keeps_later_absence_risk(ctx):
    lg = _snake_league(ctx)
    pid = lg.rosters[1][0]
    assert ctx.proj.df.loc[pid, "status"] not in ("out", "out_for_season")
    sim = ctx.simulator(_params(n_sims=400))
    plays = sim.plays[sim.team_row.get(str(ctx.proj.df.loc[pid, "team"]), len(sim.team_row))]
    base = sim._player_arrays([pid])
    sim._out_now = {pid}
    yo = sim._player_arrays([pid])
    sim._out_now = set()
    h0, h1 = base["health"][:, 0], yo["health"][:, 0]
    first_game = int(np.flatnonzero(plays)[0])
    # out from day 0 for at least il_min_spell_days in every sim (his first spell is rotated to day 0, floor 7 days)
    early = plays & (sim.fday_offset - sim.window_start < sim.p.il_min_spell_days - 0.5)
    assert early[first_game] and not h1[:, early].any()
    # after his day-0 spell he still misses games (rests, and a second spell with the usual probability)
    end1 = yo["il_end"][:, 0, 0] - sim.window_start  # day-0 spell end on the window axis
    t_w = sim.fday_offset - sim.window_start
    after = (t_w[None, :] >= end1[:, None] + 1) & plays[None, :]
    miss_after = (~h1 & after).sum() / after.sum()
    assert 0.02 < miss_after < 0.5
    # about the same total availability as without the Yahoo status (timing changes; the 7-day floor adds a little)
    assert -0.06 < h1[:, plays].mean() - h0[:, plays].mean() <= 0.005


# ---------------------------------------------------------------- add monotonicity + compare notes
def _open_spot_league(ctx, out=False):
    """Team 1 = its snake picks minus the 13th (an open spot); with out=True its 5th-best is listed Out."""
    lg = _snake_league(ctx)
    lg.rosters[1] = lg.rosters[1][:12]
    df = ctx.proj.df.copy()
    if out:
        df.loc[lg.rosters[1][4], ["status", "gp"]] = ["out", 40.0]
    return lg, df


def _paired_cat_wins(sim, lg, add):
    from fantasy.sim.report import paired_delta

    return paired_delta(sim.run(lg), sim.run(lg.with_change(1, [add], [])), 1)["exp_cat_wins"]


def test_clearly_better_add_does_not_hurt_open_spot(ctx):
    lg, df = _open_spot_league(ctx)
    taken = {p for ps in lg.rosters.values() for p in ps}
    fa = next(p for p in ctx.values.sort_values("value", ascending=False).index if p not in taken)
    assert ctx.values.loc[fa, "value"] > 0  # clearly better than replacement (value is relative to replacement)
    d = _paired_cat_wins(_sim_with(ctx, df, n_sims=300, il_replacement=True), lg, fa)
    assert d["delta"] > -2 * d["delta_se"], d


def test_clearly_better_add_does_not_hurt_one_out(ctx):
    """Open spot + one Out player: the add does not take the IL replacement's roster spot (n_rep is unchanged, 12 -> 13
    players with one Out) but crowds out IL-replacement games via the daily starting slots (`open_day`), so it is
    measured vs a replacement-level pickup; a full-games player at replacement x1.2 must still not lower exp cat wins."""
    from fantasy.model.lines import STATS

    lg, df = _open_spot_league(ctx, out=True)
    row = df.loc[lg.rosters[1][0]].copy()
    row[STATS] = ctx.replacement[STATS].to_numpy() * 1.2
    row[["name", "gp", "gp_sd", "status"]] = ["Rep Plus", 82.0, 1.0, "healthy"]
    df.loc["rep-plus"] = row
    d = _paired_cat_wins(_sim_with(ctx, df, n_sims=300, il_replacement=True), lg, "rep-plus")
    assert d["delta"] > -2 * d["delta_se"], d


def test_add_to_13_with_one_out_lowers_il_replacement_games(ctx):
    lg, df, _ = _capped_league(ctx, extra=False)  # 13 with one Out: one IL replacement carried
    taken = {p for ps in lg.rosters.values() for p in ps}
    fa = next(p for p in ctx.values.sort_values("value", ascending=False).index if p not in taken)
    sim = _sim_with(ctx, df, n_sims=100, il_replacement=True)
    before, after = sim.run(lg), sim.run(lg.with_change(1, [fa], []))
    ti = before.tindex(1)
    assert after.il_games[:, :, ti].sum() < before.il_games[:, :, ti].sum()


def test_roster_notes_release_and_il_replacement(ctx):
    from fantasy.sim.report import compare_notes, roster_notes

    names = ctx.values["name"]
    lg14, df14, _ = _capped_league(ctx)  # 14 with one Out: the cap releases someone when he returns
    sim = _sim_with(ctx, df14, n_sims=100, il_replacement=True)
    notes = roster_notes(sim.run(lg14), lg14, 1, sim, names)
    assert any(n.startswith("assumes the roster cap releases ") and "% of sims" in n for n in notes)
    assert not any("replacement(s) carried" in n for n in notes)  # 14 - 1 Out = 13: no open spot
    lg13, df13, _ = _capped_league(ctx, extra=False)  # 13 with one Out: no release, IL replacement fills his spot
    sim = _sim_with(ctx, df13, n_sims=100, il_replacement=True)
    notes = roster_notes(sim.run(lg13), lg13, 1, sim, names)
    assert notes == [n for n in notes if "1 replacement(s) carried from day 0" in n] and len(notes) == 1
    lg, df = _open_spot_league(ctx)  # 12, nobody Out: neither assumption
    sim = _sim_with(ctx, df, n_sims=60, il_replacement=True)
    assert roster_notes(sim.run(lg), lg, 1, sim, names) == []
    sim = _sim_with(ctx, df13, n_sims=60, il_replacement=False, roster_cap=False)
    assert roster_notes(sim.run(lg13), lg13, 1, sim, names) == []  # both mechanisms off
    assert compare_notes(["a", "b"], ["a", "c"]) == ["before & after: a", "before: b", "after: c"]
