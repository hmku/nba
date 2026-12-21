"""League-level stat offsets for the in-season update (league-offset-*, T-025): tau fit + rolling-origin backtest.

Usage:
  python scripts/inseason_model/fit_league_offset.py [--out scripts/inseason_model/report_league_offset.json]
      [--current-through 2026-12-20] [--seasons 2025 2026] [--n-boot 300]

1. tau (sd of the league-level ratio actual / prior around 1 across seasons): ESPN preseason projections
   (data/raw/espn/projections_YYYY_YY.csv, 2018-19..2025-26) vs bbref season totals
   (data/raw/bbref_sumitrodatta/player_totals.csv): per season and stat, ratio = sum(actual) / sum(ESPN per-minute
   rate x actual minutes) (FG%/FT%: makes / (ESPN % x actual attempts)); tau^2 = mean((ratio - 1)^2) - mean(se^2)
   (method of moments). A proxy: production's prior is the 50/50 ours + ESPN blend, not ESPN alone.
2. Rolling-origin backtest with the production code (fantasy.model.inseason.update_projections), old
   (league_offset=False) vs new (True), offsets fitted on games before the evaluation week only:
   - this season (box scores 2027): prior = data/processed/projections_2026_27.csv as committed before each league
     week's start (noon ET), as_of = the Sunday before, evaluated on that league week's games (weeks 2..);
   - prior seasons (box scores 2025, 2026): prior = ESPN's preseason projections for that season, 7-day weeks from
     the opener, origins through the fantasy-season end (~ week 21).
   Metrics on games played by projection rows: per-game error actual - projected line (bias, RMSE) per stat; FG% / FT%
   as makes - projected % x actual attempts; player-week sums (what weekly categories see); delta RMSE new - old with
   a cluster bootstrap over players (paired). Subgroup: projected mpg >= 24 (rostered quality).
"""

from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from fantasy.data.ids import canonical_id  # noqa: E402
from fantasy.model import inseason as I  # noqa: E402

EVAL = ["pts", "fgm", "fga", "fg3m", "ftm", "fta", "reb", "ast", "stl", "blk", "tov"]
PCT = {"fg%": ("fgm", "fga"), "ft%": ("ftm", "fta")}
ESPN_SEASONS = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]
WEEK_CUTOFF = "12:00 -0400"


def tag(y: int) -> str:
    return f"{y - 1}_{y % 100:02d}"


# ---------------------------------------------------------------------------------------------------- tau
def season_ratios() -> pd.DataFrame:
    tot = pd.read_csv(ROOT / "data/raw/bbref_sumitrodatta/player_totals.csv")
    tot = tot[tot["lg"] == "NBA"]
    rows = []
    for y in ESPN_SEASONS:
        p = ROOT / f"data/raw/espn/projections_{tag(y)}.csv"
        if not p.exists():
            continue
        e = pd.read_csv(p).drop_duplicates("player_id").set_index("player_id")
        e = e[e["mpg"] > 0]
        t = tot[tot["season"] == y].copy()
        t = t.sort_values("g", ascending=False).drop_duplicates("player")  # TOT row (max games) for traded players
        t["pid"] = t["player"].map(canonical_id)
        t = t[t["pid"].isin(e.index) & (t["mp"] > 0)]
        if len(t) < 50:  # no bbref totals for that season in the local file
            continue
        act = {"fga": t["fga"], "fta": t["fta"], "fg3m": t["x3p"], "reb": t["trb"], "ast": t["ast"],
               "stl": t["stl"], "blk": t["blk"], "tov": t["tov"], "pts": t["pts"]}
        ej = e.reindex(t["pid"])
        for s, a in act.items():
            ex = (ej[s] / ej["mpg"]).to_numpy() * t["mp"].to_numpy(float)
            rows.append(_ratio(y, s, a.to_numpy(float), ex, len(t)))
        for s, (mk, at), bm, ba in (("fg_pct", ("fgm", "fga"), "fg", "fga"), ("ft_pct", ("ftm", "fta"), "ft", "fta")):
            pct = (ej[mk] / ej[at].where(ej[at] > 0)).fillna(0).to_numpy()
            rows.append(_ratio(y, s, t[bm].to_numpy(float), pct * t[ba].to_numpy(float), len(t)))
    return pd.DataFrame(rows)


def _ratio(y: int, s: str, a: np.ndarray, e: np.ndarray, n: int) -> dict:
    ok = np.isfinite(e)
    a, e = a[ok], e[ok]
    r = a.sum() / e.sum()
    se = np.sqrt(len(a) / (len(a) - 1) * ((a - r * e) ** 2).sum()) / e.sum()
    return {"season": y, "stat": s, "ratio": r, "se": se, "players": int(ok.sum())}


def fit_tau(sr: pd.DataFrame) -> dict:
    out = {}
    for s, g in sr.groupby("stat"):
        m2 = float(((g["ratio"] - 1) ** 2).mean() - (g["se"] ** 2).mean())
        out[s] = {"tau": float(np.sqrt(max(m2, 0.0))), "mean_ratio": float(g["ratio"].mean()),
                  "sd_ratio": float(g["ratio"].std()), "seasons": int(len(g)),
                  "ratios": {int(k): round(float(v), 4) for k, v in zip(g["season"], g["ratio"], strict=True)}}
    return out


# ------------------------------------------------------------------------------------------------ backtest
def git(*a: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout


def prior_at(date: str, path: str = "data/processed/projections_2026_27.csv") -> pd.DataFrame:
    sha = git("log", "-1", "--format=%h", f"--before={date} {WEEK_CUTOFF}", "--", path).strip()
    return pd.read_csv(io.StringIO(git("show", f"{sha}:{path}")))


def espn_prior(y: int) -> pd.DataFrame:
    e = pd.read_csv(ROOT / f"data/raw/espn/projections_{tag(y)}.csv").drop_duplicates("player_id")
    e = e[e["mpg"] > 0].copy()
    e["gp_sd"], e["status"], e["positions"], e["playoff_mult"] = 10.0, "healthy", "", 1.0
    return e


def box(y: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    pg = pd.read_csv(ROOT / f"data/raw/espn_boxscores/player_games_{y}.csv.gz", low_memory=False)
    tg = pd.read_csv(ROOT / f"data/raw/espn_boxscores/team_games_{y}.csv.gz")
    return pg, tg


def played_rows(pg: pd.DataFrame, lo: str, hi: str) -> pd.DataFrame:
    d = pg[pg["regular_season"].astype(bool) & (pg["game_date"].astype(str) >= lo)
           & (pg["game_date"].astype(str) <= hi)].copy()
    for c in I.COUNT_COLS:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    return d[d["played"].astype(bool) & (d["min"] > 0)]


def errors(proj: pd.DataFrame, games: pd.DataFrame, origin: str, label: str) -> pd.DataFrame:
    """e_*: actual - projected per-game line; r_*: actual - projected per-minute rate x ACTUAL minutes (the stat
    part only, without the minutes model's error); pct: makes - projected % x actual attempts."""
    pj = proj[proj["prior_source"] == "projection"].drop_duplicates("player_id").set_index("player_id")
    d = games[games["player_id"].isin(pj.index)].copy()
    d["pmin"] = d["player_id"].map(pj["mpg"]).astype(float)
    for s in EVAL:
        p = d["player_id"].map(pj[s]).astype(float)
        d["e_" + s] = d[s] - p
        d["r_" + s] = d[s] - p / d["pmin"].where(d["pmin"] > 0) * d["min"]
    for nm, (mk, at) in PCT.items():
        pct = (pj[mk] / pj[at].where(pj[at] > 0)).fillna(0)
        d["e_" + nm] = d[mk] - d["player_id"].map(pct).astype(float) * d[at]
    d["origin"], d["arm"] = origin, label
    return d[["player_id", "origin", "arm", "pmin", *[c for c in d.columns if c[:2] in ("e_", "r_")]]].fillna(0.0)


ARMS = {  # name -> (applied stats, tau override); "old" = league_offset False
    "new": (I.LEAGUE_OFFSET_APPLIED, None),
    "all": (tuple(I.OFFSET_STATS), None),
    "sel_noshrink": (I.LEAGUE_OFFSET_APPLIED, {s: 1e9 for s in I.OFFSET_STATS}),
}


def run_origins(prior_fn, pg, tg, origins: list[tuple[str, str, str]]) -> pd.DataFrame:
    """origins: (as_of, eval_lo, eval_hi). Returns stacked per-game errors for arm old and every ARMS entry."""
    out = []
    tau0, app0 = I.LEAGUE_OFFSET_TAU, I.LEAGUE_OFFSET_APPLIED
    for as_of, lo, hi in origins:
        prior = prior_fn(lo)
        games = played_rows(pg, lo, hi)
        if games.empty:
            continue
        o_old, _ = I.update_projections(prior, pg, tg, as_of, league_offset=False)
        out.append(errors(o_old, games, as_of, "old"))
        for name, (applied, tau) in ARMS.items():
            I.LEAGUE_OFFSET_APPLIED, I.LEAGUE_OFFSET_TAU = applied, tau or tau0
            try:
                o_new, summ = I.update_projections(prior, pg, tg, as_of, league_offset=True)
            finally:
                I.LEAGUE_OFFSET_APPLIED, I.LEAGUE_OFFSET_TAU = app0, tau0
            out.append(errors(o_new, games, as_of, name))
            if name == "all":
                print(as_of, {s: (v["raw"], v["ratio"]) for s, v in summ.league_offsets.items()}, file=sys.stderr)
    return pd.concat(out, ignore_index=True)


def compare(err: pd.DataFrame, n_boot: int, rng: np.random.Generator, week_sums: bool = False,
            arm: str = "new") -> dict:
    cols = [c for c in err.columns if c[:2] in ("e_", "r_")]
    err = err[err["arm"].isin(["old", arm])]
    if week_sums:
        err = err.groupby(["arm", "player_id", "origin"], as_index=False).agg({**{c: "sum" for c in cols},
                                                                               "pmin": "first"})
    old = err[err["arm"] == "old"].reset_index(drop=True)
    new = err[err["arm"] == arm].reset_index(drop=True)
    assert (old["player_id"].to_numpy() == new["player_id"].to_numpy()).all()
    pid = old["player_id"].to_numpy()
    uniq, inv = np.unique(pid, return_inverse=True)
    res = {"n": int(len(old)), "players": int(len(uniq))}
    for c in cols:
        a, b = old[c].to_numpy(float), new[c].to_numpy(float)
        sa, sb = np.bincount(inv, a**2), np.bincount(inv, b**2)
        cnt = np.bincount(inv)
        ba, bb = np.bincount(inv, a), np.bincount(inv, b)
        rm_a, rm_b = np.sqrt(sa.sum() / cnt.sum()), np.sqrt(sb.sum() / cnt.sum())
        boot = []
        for _ in range(n_boot):
            w = rng.multinomial(len(uniq), np.full(len(uniq), 1 / len(uniq)))
            boot.append(np.sqrt((w * sb).sum() / (w * cnt).sum()) - np.sqrt((w * sa).sum() / (w * cnt).sum()))
        res[c] = {"bias_old": float(a.mean()), "bias_old_se": _bias_se(ba, cnt), "bias_new": float(b.mean()),
                      "bias_new_se": _bias_se(bb, cnt), "rmse_old": float(rm_a), "rmse_new": float(rm_b),
                      "d_rmse": float(rm_b - rm_a), "d_rmse_se": float(np.std(boot, ddof=1))}
    return res


def _bias_se(sums: np.ndarray, cnt: np.ndarray) -> float:
    """SE of the pooled mean from per-player sums (cluster-robust, CR1)."""
    g = len(sums)
    return float(np.sqrt(g / (g - 1) * ((sums - cnt * sums.sum() / cnt.sum()) ** 2).sum()) / cnt.sum())


def current_origins(through: str) -> list[tuple[str, str, str]]:
    sched = json.loads((ROOT / "data/manual/league_schedule.json").read_text())
    out = []
    for w in sched["weeks"]:
        if w["week"] < 2 or w["end"] > through:
            continue
        as_of = (pd.Timestamp(w["start"]) - pd.Timedelta(days=1)).date().isoformat()
        out.append((as_of, w["start"], w["end"]))
    return out


def past_origins(pg: pd.DataFrame, n_weeks: int = 21) -> list[tuple[str, str, str]]:
    first = pd.Timestamp(pg.loc[pg["regular_season"].astype(bool), "game_date"].astype(str).min())
    out = []
    for k in range(1, n_weeks):
        lo = first + pd.Timedelta(days=7 * k)
        out.append(((lo - pd.Timedelta(days=1)).date().isoformat(), lo.date().isoformat(),
                    (lo + pd.Timedelta(days=6)).date().isoformat()))
    return out


def summarize(err: pd.DataFrame, n_boot: int, rng: np.random.Generator) -> dict:
    top = err[err["pmin"] >= 24]
    out: dict = {}
    for arm in ARMS:  # the deployed arm in full; the alternatives at the player-week level only
        nb = n_boot if arm == "new" else min(n_boot, 100)
        out[arm] = {g: ({"per_game": compare(d, nb, rng, False, arm)} if arm == "new" else {})
                    | {"player_week": compare(d, nb, rng, True, arm)} for g, d in (("all", err), ("mpg24", top))}
    return out


def _round(x, k: int = 5):
    if isinstance(x, dict):
        return {key: _round(v, k) for key, v in x.items()}
    if isinstance(x, list):
        return [_round(v, k) for v in x]
    return round(float(x), k) if isinstance(x, float | np.floating) else x


def tier_ratios(through: str) -> dict:
    """Raw league ratios this season by projected-mpg tier (is one league-level offset enough?)."""
    pg, _ = box(2027)
    prior = prior_at(through)
    games = played_rows(pg, "2026-10-01", through)
    out = {}
    for nm, m in (("mpg>=24", prior["mpg"] >= 24), ("mpg<24", prior["mpg"] < 24), ("all", prior["mpg"] > 0)):
        off = I.league_offsets(prior[m], games, tau={s: 1e9 for s in I.OFFSET_STATS})
        out[nm] = {s: [v["raw"], v["se"]] for s, v in off.items()}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).with_name("report_league_offset.json")))
    ap.add_argument("--current-through", default="2026-12-20")
    ap.add_argument("--seasons", type=int, nargs="*", default=[2025, 2026])
    ap.add_argument("--n-boot", type=int, default=300)
    ap.add_argument("--errors-out", default="", help="optional parquet/csv of per-game errors")
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    sr = season_ratios()
    rep: dict = {"tau": fit_tau(sr), "deployed_tau": I.LEAGUE_OFFSET_TAU, "version": I.LEAGUE_OFFSET_VERSION}
    rep["tiers_current"] = tier_ratios(a.current_through)
    pg, tg = box(2027)
    err = run_origins(prior_at, pg, tg, current_origins(a.current_through))
    rep["current"] = summarize(err, a.n_boot, rng)
    rep["current"]["origins"] = sorted(err["origin"].unique().tolist())
    by_week = {}
    for o, g in err.groupby("origin"):
        v = compare(g, 2, rng, True)
        by_week[o] = {s: round(v["e_" + s]["d_rmse"], 4) for s in ("pts", "fg%", "fga", "reb", "blk")}
    rep["current"]["by_origin_player_week_d_rmse"] = by_week
    frames = [err.assign(season=2027)]
    for y in a.seasons:
        pg_y, tg_y = box(y)
        e_y = run_origins(lambda lo, y=y: espn_prior(y), pg_y, tg_y, past_origins(pg_y))
        rep[f"espn_prior_{y}"] = summarize(e_y, a.n_boot, rng)
        frames.append(e_y.assign(season=y))
    if a.errors_out:
        pd.concat(frames).to_csv(a.errors_out, index=False)
    Path(a.out).write_text(json.dumps(_round(rep), indent=1, default=float) + "\n")
    print(a.out)


if __name__ == "__main__":
    main()
