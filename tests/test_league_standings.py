"""Banked standings: validation of Muse's snapshots and their use by the season simulator (T-018)."""

from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pytest
from synthetic import league_schedule_weeks

from fantasy.league import standings as S
from fantasy.league.settings import LeagueSettings
from fantasy.model.lines import load_projections
from fantasy.sim import calibration as cal
from fantasy.sim.context import build_context
from fantasy.sim.engine import SimParams
from fantasy.sim.league import LeagueState
from fantasy.sim.schedule import FantasyWeek, MatchupSchedule, uniform_schedule

NAMES = {1: "Me", 2: "It’s Two", 3: "Three", 4: "Four"}
CAL = [FantasyWeek(k, date(2026, 10, 19) + timedelta(7 * (k - 1)), date(2026, 10, 25) + timedelta(7 * (k - 1)))
       for k in range(1, 4)]
SCHED = MatchupSchedule(weeks={1: [(1, 2), (3, 4)], 2: [(1, 3), (2, 4)], 3: [(1, 4), (2, 3)]}, source="t", calendar=CAL)
W1 = {1: "6-3-0", 2: "3-6-0", 3: "4-4-1", 4: "4-4-1"}
W2 = {1: "11-7-0", 2: "10-8-0", 3: "8-9-1", 4: "6-11-1"}


def snap(records: dict[int, str], at: str, names: dict[int, str] = NAMES) -> dict:
    return {"snapshot_id": f"s-{at}", "observed_at": at,
            "payload": {"teams": [{"team_name": names[t].replace("’", "'"), "record": r} for t, r in records.items()]}}


def test_import_accepts_balanced_weeks_and_keeps_the_newest():
    res = S.import_snapshots([snap(W1, "2026-10-26T12:00:00+00:00"), snap(W2, "2026-11-02T12:00:00+00:00"),
                              snap(W2, "2026-11-03T12:00:00+00:00")], NAMES, SCHED, 9)
    assert [w.week for w in res.weeks] == [1, 2] and not res.rejected and not res.warnings
    assert res.weeks[1].observed_at.startswith("2026-11-03")
    assert res.weeks[1].records[3] == (8, 9, 1) and res.weeks[1].points(3) == (8.5, 9.5)


@pytest.mark.parametrize(("records", "at", "why"), [
    ({**W1, 1: "7-2-0"}, "2026-10-26T12:00:00+00:00", "do not balance"),
    ({**W1, 1: "6-4-0"}, "2026-10-26T12:00:00+00:00", "different numbers"),
    (W1, "2026-10-25T12:00:00+00:00", "ends 2026-10-25"),  # read before the week was over
    ({1: "5-4-0", 2: "4-5-0", 3: "4-5-0", 4: "4-5-0"}, "2026-10-26T12:00:00+00:00", "do not balance"),
    ({1: "6-3-0", 2: "4-5-0", 3: "3-6-0", 4: "5-4-0"}, "2026-10-26T12:00:00+00:00", "does not balance"),  # 1 v 2 differ
    ({t: r for t, r in W1.items() if t != 4}, "2026-10-26T12:00:00+00:00", "missing teams"),
])
def test_import_rejects_bad_reads(records, at, why):
    res = S.import_snapshots([snap(records, at)], NAMES, SCHED, 9)
    assert not res.weeks and why in res.rejected[0]["reason"]


def test_import_rejects_invented_names_and_stops_at_a_gap():
    bad = snap(W1, "2026-10-26T12:00:00+00:00", {**NAMES, 1: "Alex's Great Team"})
    res = S.import_snapshots([bad, snap(W2, "2026-11-02T12:00:00+00:00")], NAMES, SCHED, 9)
    assert not res.weeks and "unknown team" in res.rejected[0]["reason"] and "week 1" in res.warnings[0]


def test_stored_weeks_survive_a_bad_read_and_roundtrip(tmp_path):
    ok = S.import_snapshots([snap(W1, "2026-10-26T12:00:00+00:00")], NAMES, SCHED, 9).weeks
    p = S.save_standings(ok, tmp_path / "s.json")
    stored = S.load_standings(p)
    assert stored == ok and S.load_standings(tmp_path / "none.json") == []
    wrong = snap({1: "5-4-0", 2: "3-6-0", 3: "5-4-0", 4: "5-4-0"}, "2026-10-27T12:00:00+00:00")
    assert S.import_snapshots([wrong], NAMES, SCHED, 9, stored).weeks == stored


def test_browser_capture_rebuilds_missed_weeks_and_must_match_the_page():
    stored = S.import_snapshots([snap(W1, "2026-10-26T12:00:00+00:00")], NAMES, SCHED, 9).weeks
    raw = {"captured_at": "2026-11-02T12:00:00+00:00", "standings": {NAMES[t]: r for t, r in W2.items()},
           "results": {"2": [["Me", 5, 4, "Three"], ["Its Two", 7, 2, "Four"]]}}
    res = S.import_snapshots(S.capture_snapshots(raw, stored, NAMES), NAMES, SCHED, 9, stored)
    assert [w.week for w in res.weeks] == [1, 2] and res.weeks[1].records[1] == (11, 7, 0)
    assert "browser capture" in res.weeks[1].source
    raw["results"]["2"][0] = ["Me", 6, 3, "Three"]
    with pytest.raises(S.StandingsError, match="do not give"):
        S.capture_snapshots(raw, stored, NAMES)


# ---------------------------------------------------------------- simulator
TEAMS = list(range(1, 13))


@pytest.fixture(scope="module")
def setup(proj_path):
    nba = uniform_schedule(["TST"])
    proj = load_projections(proj_path)

    def make(standings=None, as_of=None):
        return build_context(proj, LeagueSettings(), TEAMS, nba=nba, standings=standings, as_of=as_of)

    full = make()
    ids = list(full.values.index)
    league = LeagueState(rosters={t: ids[t - 1:156:12] for t in TEAMS}, my_team=1, source="test")
    return make, full, league


def _banked(week: int, best: int = 12) -> S.WeekStandings:
    half = 9 * week
    rec = {t: (half // 2, half - half // 2, 0) for t in TEAMS}
    rec[best] = (half, 0, 0)
    return S.WeekStandings(week, rec)


def test_banked_weeks_are_added_not_simulated(setup):
    make, full, league = setup
    end6 = next(w for w in full.calendar if w.week == 6).end
    ctx = make([_banked(5), _banked(6)], end6 + timedelta(1))
    assert ctx.banked.week == 6 and ctx.calendar[0].week == 7
    res = ctx.simulator(SimParams(n_sims=60, seed=1)).run(league)
    assert res.regular_weeks[0] == 7 and res.params["banked_through_week"] == 6
    left = 9 * len(res.regular_weeks)
    i, j = res.tindex(12), res.tindex(1)
    assert np.allclose(res.cat_wins[:, i] + res.cat_losses[:, i], 54 + left)
    assert res.cat_wins[:, i].min() >= 54 and res.cat_losses[:, i].max() <= left
    assert res.cat_wins[:, j].min() >= 27
    # without standings nothing changes: whole season, nothing banked
    base = full.simulator(SimParams(n_sims=60, seed=1)).run(league)
    assert full.banked is None and base.regular_weeks[0] == 1 and base.params["banked_through_week"] == 0
    assert res.playoff[:, i].mean() > base.playoff[:, base.tindex(12)].mean()


def test_only_weeks_over_before_as_of_are_banked(setup):
    make, full, _ = setup
    w3 = next(w for w in full.calendar if w.week == 3)
    c = make([_banked(2), _banked(3)], w3.end)  # week 3's last day: not over yet
    assert c.banked.week == 2 and c.calendar[0].week == 3 and not any("re-simulated" in w for w in c.warnings)
    late = make([_banked(2)], w3.end + timedelta(1))
    assert late.banked.week == 2 and any("weeks 3-3 are re-simulated" in w for w in late.warnings)
    assert make([_banked(2)], full.calendar[0].start).banked is None
    with pytest.raises(ValueError, match="not the league's teams"):
        make([S.WeekStandings(2, {1: (9, 9, 0), 2: (9, 9, 0)})], w3.end)


def test_player_listed_out_is_out_from_the_current_week(setup):
    """Before 0.10.0 his absence started on opening night, so he was back by the time the real season reached him."""
    make, full, _ = setup
    end = next(w for w in full.calendar if w.week == 8).end
    ctx = make([_banked(8)], end + timedelta(1))
    pid = ctx.values.index[0]
    for c in (ctx, full):
        c.proj.df.loc[pid, "status"] = "out"
    try:
        new = ctx.simulator(SimParams(n_sims=200, seed=0))
        old = full.simulator(SimParams(n_sims=200, seed=0))
        h_new = new._player_arrays([pid])["health"][:, 0]
        h_old = old._player_arrays([pid])["health"][:, 0]
    finally:
        ctx.proj.df.loc[pid, "status"] = ""
    k = old.fdays.index(new.fdays[0])
    assert h_new[:, :5].mean() < 0.5 * h_old[:, k : k + 5].mean()


def test_double_count_is_refused(setup):
    _, full, _ = setup
    full_banked = type(full)(**{**full.__dict__, "banked": _banked(3)})
    with pytest.raises(ValueError, match="already banked"):
        full_banked.simulator(SimParams(n_sims=5))


def test_standings_cli(tmp_path, monkeypatch, db_url):
    from typer.testing import CliRunner

    import fantasy.sim.schedule as sched
    from fantasy.cli import app
    from fantasy.ops import intel

    state = tmp_path / "state.json"
    state.write_text(json.dumps({"teams": {str(t): {"name": n} for t, n in NAMES.items()}}))
    sp = tmp_path / "schedule.json"
    sp.write_text(json.dumps(league_schedule_weeks(SCHED)))
    monkeypatch.setattr(sched, "LEAGUE_SCHEDULE_PATH", sp)

    class Src:
        def snapshots(self, *a):
            return [snap(W1, "2026-10-26T12:00:00+00:00"), snap({**W2, 1: "18-0-0"}, "2026-11-02T12:00:00+00:00")]

        def close(self):
            pass

    monkeypatch.setattr(intel, "source", lambda rest: Src())
    out_file = tmp_path / "st.json"
    args = ["league", "standings", "--state", str(state), "--file", str(out_file), "--json"]
    js = json.loads(CliRunner().invoke(app, args).output)
    assert js["ok"] and js["through_week"] == 1 and len(js["rejected"]) == 1 and not out_file.exists()
    js = json.loads(CliRunner().invoke(app, [*args, "--write"]).output)
    assert js["written"] and S.load_standings(out_file)[0].records[1] == (6, 3, 0)
    assert json.loads(CliRunner().invoke(app, [*args, "--write"]).output)["changed_weeks"] == []


def _health(ctx, pid, n=3000, **cols):
    df = ctx.proj.df
    old = df.copy()
    try:
        for c, v in {"status": "out", "games_played": 20, "missed_streak": 1, "gp": 60.0, **cols}.items():
            df[c] = df[c].astype(object) if c in df else None
            df.loc[pid, c] = v
        sim = ctx.simulator(SimParams(n_sims=n, seed=0))
        arr = sim._player_arrays([pid])
    finally:
        for c in list(df.columns):
            if c not in old:
                del df[c]
            else:
                df[c] = old[c]
    return sim, arr["health"][:, 0]


def test_current_absence_length_follows_games_missed(setup):
    """One missed game is not a month out (season-sim-0.10.0 review): the current absence uses fitted return hazards."""
    make, full, _ = setup
    ctx = make([_banked(8)], next(w for w in full.calendar if w.week == 8).end + timedelta(1))
    pid = ctx.values.index[0]
    sim, h1 = _health(ctx, pid, missed_streak=1)
    _, h10 = _health(ctx, pid, missed_streak=10)
    _, h_season = _health(ctx, pid, games_played=0)  # has not played yet: the whole missed share is this absence
    row = sim.team_row[ctx.proj.df.loc[pid, "team"]]
    games = np.flatnonzero(sim.plays[row])
    h = cal.RETURN_HAZARD
    assert h1[:, games[0]].mean() == pytest.approx(h[0][0], abs=0.03)  # some "out" tags are stale: he plays the next game
    assert h10[:, games[0]].mean() == pytest.approx(h[3][0], abs=0.03)
    assert h1[:, games[2]].mean() > h10[:, games[2]].mean() + 0.15
    assert not h_season[:, games[0]].any()
    # the season total stays at gp in every case (P(played) = 60/82 of the remaining games)
    for x in (h1, h_season):
        assert x[:, games].mean() == pytest.approx(60 / 82, abs=0.03)
    assert h1[:, games[len(games) // 2]].mean() < 0.95  # he can be hurt again later


def test_current_absence_starts_at_as_of_mid_week(setup):
    make, full, _ = setup
    w9 = next(w for w in full.calendar if w.week == 9)
    ctx = make([_banked(8)], w9.start + timedelta(4))
    sim, h = _health(ctx, ctx.values.index[0])
    assert sim.today == 4
    games = [d for d in np.flatnonzero(sim.plays[sim.team_row["TST"]]) if d <= 5]
    assert h[:, games].mean() < 0.35 and not h[:, :4].any()  # out on the days already played, then the hazards


def test_mid_week_mean_availability_is_gp_from_today(setup):
    make, full, _ = setup
    w9 = next(w for w in full.calendar if w.week == 9)
    ctx = make([_banked(8)], w9.end)
    sim, h = _health(ctx, ctx.values.index[0], gp=40.0, n=6000)
    games = [d for d in np.flatnonzero(sim.plays[sim.team_row["TST"]]) if d >= sim.today]
    assert sim.today == 6 and h[:, games].mean() == pytest.approx(40 / 82, abs=0.02)


def test_stream_cap_scales_with_matchup_length(setup):
    _, full, league = setup
    thin = LeagueState(rosters={t: ps[:2] for t, ps in league.rosters.items()}, my_team=1, source="test")
    res = full.simulator(SimParams(n_sims=20, seed=0, il_replacement=False)).run(thin)
    days = np.array([len(w.days()) for w in res.weeks])
    assert len(set(days)) > 1
    assert np.allclose(res.stream_games.max(axis=(0, 2)), res.params["stream_cap_games_per_week"] * days / 7, atol=1e-4)


def test_finished_playoff_round_is_flagged(setup):
    make, full, _ = setup
    w18 = next(w for w in full.calendar if w.week == 18)
    assert not any("playoff week" in w for w in make([_banked(17)], w18.end).warnings)
    assert any("playoff week(s) [18]" in w for w in make([_banked(17)], w18.end + timedelta(1)).warnings)
