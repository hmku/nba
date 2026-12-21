"""League-level stat offsets before the per-player shrink (inseason league-offset-*, T-025): synthetic data only."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from fantasy.model import inseason as I


def _prior(n: int = 40, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    mpg = rng.uniform(15, 36, n)
    fga = 0.42 * mpg
    fgm = 0.47 * fga
    fta, fg3m = 0.12 * mpg, 0.08 * mpg
    ftm = 0.78 * fta
    return pd.DataFrame({
        "player_id": [f"p{i}" for i in range(n)], "name": [f"P{i}" for i in range(n)], "team": "AAA",
        "positions": "SF", "gp": 70.0, "gp_sd": 10.0, "mpg": mpg, "fgm": fgm, "fga": fga, "ftm": ftm, "fta": fta,
        "fg3m": fg3m, "pts": 2 * fgm + fg3m + ftm, "reb": 0.2 * mpg, "ast": 0.1 * mpg, "stl": 0.03 * mpg,
        "blk": 0.02 * mpg, "tov": 0.05 * mpg, "status": "healthy", "playoff_mult": 1.0})


def _games(prior: pd.DataFrame, n_games: int, fga_mult: float = 0.95, fg_mult: float = 0.97,
           seed: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Box scores where every player shoots fga_mult x his prior FGA rate and fg_mult x his prior FG% (noisy)."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2026-10-20", periods=n_games, freq="2D").strftime("%Y-%m-%d")
    tg = pd.DataFrame({"game_id": [f"G{i}" for i in range(n_games)], "game_date": dates, "team": "AAA",
                       "regular_season": True})
    rows = []
    for r in prior.itertuples():
        for gid, d in zip(tg["game_id"], dates, strict=True):
            m = r.mpg
            fga = rng.poisson(fga_mult * r.fga)
            fgm = rng.binomial(fga, min(fg_mult * r.fgm / r.fga, 1.0))
            rows.append({"game_id": gid, "game_date": d, "team": "AAA", "player_id": r.player_id,
                         "regular_season": True, "played": True, "min": m, "fga": fga, "fgm": fgm,
                         "fg3m": min(rng.poisson(r.fg3m), fgm), "fg3a": 3.0, "fta": rng.poisson(r.fta),
                         "ftm": 0.0, "reb": rng.poisson(r.reb), "ast": rng.poisson(r.ast), "stl": rng.poisson(r.stl),
                         "blk": rng.poisson(r.blk), "tov": rng.poisson(r.tov)})
    pg = pd.DataFrame(rows)
    pg["ftm"] = np.floor(0.78 * pg["fta"])
    pg["pts"] = 2 * pg["fgm"] + pg["fg3m"] + pg["ftm"]
    return pg, tg


def test_offsets_recover_league_level_and_shrink_toward_one():
    prior = _prior()
    pg, _ = _games(prior, 30)
    off = I.league_offsets(prior, pg, tau={s: 1e9 for s in I.OFFSET_STATS})  # no shrink: ratio = raw
    assert set(off) == set(I.OFFSET_STATS)
    assert off["fga"]["raw"] == pytest.approx(0.95, abs=0.02) and off["fga"]["ratio"] == off["fga"]["raw"]
    assert off["fg_pct"]["raw"] == pytest.approx(0.97, abs=0.02)  # makes / (prior % x actual attempts)
    assert off["reb"]["raw"] == pytest.approx(1.0, abs=0.03)
    for s, v in off.items():
        assert v["applied"] == (s in I.LEAGUE_OFFSET_APPLIED)
        if not v["applied"]:
            assert v["ratio"] == 1.0  # estimated and reported, not applied
    shrunk = I.league_offsets(prior, pg)
    r, raw = shrunk["fga"]["ratio"], shrunk["fga"]["raw"]
    assert raw < r < 1.0 and 0 < shrunk["fga"]["weight"] < 1  # pulled toward 1 by its sampling noise
    # fewer games -> larger se -> more shrinkage toward 1
    few = I.league_offsets(prior, _games(prior, 2)[0])
    assert few["fga"]["se"] > shrunk["fga"]["se"] and few["fga"]["weight"] < shrunk["fga"]["weight"]
    assert I.league_offsets(prior, pg.iloc[:0])["fga"]["ratio"] == 1.0  # no games: no offset


def test_apply_keeps_percentages_from_makes_and_attempts():
    prior = _prior(5)
    off = {s: {"ratio": 1.0} for s in I.OFFSET_STATS}
    off["fga"]["ratio"], off["fg_pct"]["ratio"], off["reb"]["ratio"] = 0.9, 0.95, 1.1
    mask = np.array([True, True, True, True, False])
    out = I.apply_league_offsets(prior, off, mask)
    a, b = prior.iloc[0], out.iloc[0]
    assert b["mpg"] == a["mpg"]
    assert b["fga"] == pytest.approx(0.9 * a["fga"], abs=1e-3)
    assert b["fgm"] / b["fga"] == pytest.approx(0.95 * a["fgm"] / a["fga"], abs=1e-3)  # FG% x ratio, from makes
    assert b["reb"] == pytest.approx(1.1 * a["reb"], abs=1e-3) and b["ast"] == pytest.approx(a["ast"], abs=1e-3)
    assert b["pts"] == pytest.approx(2 * b["fgm"] + b["fg3m"] + b["ftm"], abs=2e-3)  # scoring identity kept
    assert (out["fg3m"] <= out["fgm"] + 1e-9).all() and (out["fgm"] <= out["fga"] + 1e-9).all()
    assert out.iloc[4][I.STATS].astype(float).to_numpy() == pytest.approx(prior.iloc[4][I.STATS].astype(float)
                                                                          .to_numpy(), abs=1e-3)  # not masked


def test_update_applies_offsets_to_the_prior_before_the_shrink():
    prior = _prior()
    pg, tg = _games(prior, 30)
    as_of = str(tg["game_date"].max())
    # a projected player who never played, and a box-score player without a projection row (population prior)
    extra = prior.iloc[[0]].assign(player_id="idle", name="Idle")
    rookie = pg[pg["player_id"] == "p1"].assign(player_id="rookie", player_name="Rookie")
    new, summ = I.update_projections(pd.concat([prior, extra]), pd.concat([pg, rookie]), tg, as_of,
                                     league_offset=True)
    old, summ_old = I.update_projections(pd.concat([prior, extra]), pd.concat([pg, rookie]), tg, as_of)  # default off
    assert summ_old.league_offsets == {} and set(summ.league_offsets) == set(I.OFFSET_STATS)
    c_fga, c_fg = summ.league_offsets["fga"]["ratio"], summ.league_offsets["fg_pct"]["ratio"]
    assert c_fga < 1 and c_fg < 1
    n, o = new.set_index("player_id"), old.set_index("player_id")
    # the idle player keeps the prior line, rescaled
    assert n.loc["idle", "fga"] == pytest.approx(c_fga * o.loc["idle", "fga"], abs=2e-3)
    assert n.loc["idle", "fgm"] / n.loc["idle", "fga"] == pytest.approx(
        c_fg * o.loc["idle", "fgm"] / o.loc["idle", "fga"], abs=1e-3)
    # players with games: the shrunk line moves toward the league level (lower FGA and FG%) but not all the way
    p = n.loc[prior["player_id"]]
    q = o.loc[prior["player_id"]]
    assert (p["fga"] / p["mpg"] < q["fga"] / q["mpg"] + 1e-6).all()
    assert (p["fgm"] / p["fga"]).mean() < (q["fgm"] / q["fga"]).mean()
    # population rows keep the population prior (identical in both runs)
    assert n.loc["rookie", "fga"] == pytest.approx(o.loc["rookie", "fga"], abs=1e-6)
    assert n.loc["rookie", "prior_source"] == "population"
    assert (new["inseason_version"] == I.inseason_model_version("ewma", league_offset=True)).all()
    assert (old["inseason_version"] == I.INSEASON_MODEL_VERSION).all()
    assert I.LEAGUE_OFFSET_VERSION not in I.INSEASON_MODEL_VERSION  # off by default (not adopted)
    # idle (no-game) rows carry the rescaled prior rounded like every other output row
    assert n.loc["idle", "fga"] == round(n.loc["idle", "fga"], 3)


def test_before_any_game_the_prior_is_unchanged():
    prior = _prior()
    pg, tg = _games(prior, 3)
    new, summ = I.update_projections(prior, pg.iloc[:0], tg.iloc[:0], "2026-10-19", league_offset=True)
    assert all(v["ratio"] == 1.0 and v["se"] is None for v in summ.league_offsets.values())
    json.dumps(summ.league_offsets, allow_nan=False)  # strict JSON for the meta
    assert new.set_index("player_id").loc[prior["player_id"], "fga"].to_numpy() == pytest.approx(
        prior["fga"].to_numpy(), abs=1e-3)


def test_zero_attempt_prior_rows_do_not_enter_the_pct_ratio():
    prior = _prior()
    pg, _ = _games(prior, 20)
    base = I.league_offsets(prior, pg, tau={s: 1e9 for s in I.OFFSET_STATS})
    zero = prior.copy()
    zero.loc[0, ["fga", "fgm", "fg3m"]] = 0.0  # no prior attempts: no prior FG% to compare his makes with
    z = I.league_offsets(zero, pg, tau={s: 1e9 for s in I.OFFSET_STATS})
    p0 = pg[pg["player_id"] != "p0"]
    ref = I.league_offsets(prior, p0, tau={s: 1e9 for s in I.OFFSET_STATS})
    assert z["fg_pct"]["raw"] == pytest.approx(ref["fg_pct"]["raw"], abs=1e-4)  # his makes are excluded too
    assert abs(z["fg_pct"]["raw"] - base["fg_pct"]["raw"]) < 0.02


def test_clip_binds_and_applied_empty_means_no_change():
    prior = _prior()
    pg, _ = _games(prior, 30, fga_mult=0.6)
    off = I.league_offsets(prior, pg, tau={s: 1e9 for s in I.OFFSET_STATS})
    assert off["fga"]["raw"] < I.LEAGUE_OFFSET_CLIP[0] and off["fga"]["ratio"] == I.LEAGUE_OFFSET_CLIP[0]
    none = I.league_offsets(prior, pg, applied=())
    assert all(v["ratio"] == 1.0 and not v["applied"] for v in none.values())
    out = I.apply_league_offsets(prior, none)
    assert out[I.STATS].to_numpy(float) == pytest.approx(prior[I.STATS].to_numpy(float))
