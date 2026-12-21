"""T-033, method 1 (supporting; adopted fit = inseason_error_weighted.py): unweighted relative error shrink in season.

    python scripts/sim_calibration/inseason_error_fit.py [--seasons 2025,2026] [--n-boot 200] \
        [--out scripts/sim_calibration/report_inseason_error.json]

For each season T (ESPN box scores data/raw/espn_boxscores/player_games_T.csv.gz, committed):
1. Prior = the production preseason method without overlays: `proj_backtest.project_core` on the seasons before T
   (data/raw/bbref_sumitrodatta/player_totals.csv), blended 50/50 per game with the ESPN preseason projection
   (data/raw/espn/projections_<T-1>_<T>.csv) where ESPN has a row (the production default blend).
2. Posterior = the PRODUCTION in-season updater `fantasy.model.inseason.update_projections` (minutes model, per-minute
   rate / percentage shrink, population prior off, league offset off) run as of rolling dates: season start + DAYS.
3. Target = his rest-of-season per-game line (games after the as-of date). Residual per factor stat s:
   r_s = actual_s / posterior_s - 1 (relative error ~ the simulator's log factors), FG%/FT%: actual - posterior.
   Sampling noise of the rest-of-season mean is removed with the production game-noise model
   (fantasy.model.noise.game_var_matrix, within-game correlations sim.calibration.NOISE_CORR); percentages: binomial.
4. The simulator's one-factor form (docs/research/sim_calibration.md section 1): per player-checkpoint moment estimates
   vol_i = mean off-diagonal of (r r' - noise cov), stat_i = mean diagonal - vol_i, fg_i = r_fg^2 - noise, ft_i likewise.
   Fitted by nonlinear least squares E[x_i] = V0 * n0 / (n0 + g_i), g_i = his games played this season at the as-of
   date (`games_played`), and with a floor E[x_i] = V0 * (f + (1 - f) * n0 / (n0 + g_i)) as a check. The simulator
   uses only the SHAPE n0 (sd(g) = preseason sd x sqrt(n0 / (n0 + g))): V0 here belongs to this backtest's prior.
   SE: player-season cluster bootstrap.
Population: posterior mpg >= 15 (the simulator's rostered range), >= 10 rest-of-season games, prior row present.
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from fantasy.data.ids import canonical_id  # noqa: E402
from fantasy.model import inseason  # noqa: E402
from fantasy.model.lines import STATS  # noqa: E402
from fantasy.model.noise import game_var_matrix  # noqa: E402
from fantasy.model.proj_backtest import project_core  # noqa: E402
from fantasy.sim import calibration as cal  # noqa: E402

FACTOR = ["fga", "fta", "fg3m", "reb", "ast", "stl", "blk", "tov"]
BLEND = ["mpg", "fgm", "fga", "ftm", "fta", "fg3m", "reb", "ast", "stl", "blk", "tov"]
DAYS = [0, 7, 14, 21, 28, 35, 42, 49, 56, 63, 77, 91, 105, 119]
SI = {s: i for i, s in enumerate(STATS)}
MIN_MPG, MIN_REST = 15.0, 10


def prior_for(T: int, pg: pd.DataFrame) -> pd.DataFrame:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ours = project_core(pd.read_csv(REPO / "data/raw/bbref_sumitrodatta/player_totals.csv"),
                            pd.read_csv(REPO / "data/raw/bbref_sumitrodatta/player_career_info.csv"), target=T)
    ours = ours.reset_index().drop_duplicates("player_id", keep=False).set_index("player_id")
    e = pd.read_csv(REPO / f"data/raw/espn/projections_{T - 1}_{T % 100:02d}.csv")
    e["player_id"] = e["name"].map(canonical_id)
    e = e.drop_duplicates("player_id").set_index("player_id").reindex(ours.index)
    out = ours[["gp", "gp_sd", *BLEND]].astype(float).copy()
    for c in BLEND:
        ev = pd.to_numeric(e[c], errors="coerce")
        out[c] = np.where(ev.notna(), 0.5 * out[c] + 0.5 * ev, out[c])
    out["pts"] = 2 * out["fgm"] + out["fg3m"] + out["ftm"]
    first = pg[pg["played"]].sort_values("game_date").drop_duplicates("player_id").set_index("player_id")["team"]
    out["team"] = first.reindex(out.index).fillna("")
    out["status"] = ""
    out["name"] = out.index
    out["positions"] = ""
    return out[out["team"] != ""].reset_index()


STAT_FLOOR = {"fga": 3.0, "fta": 1.0, "fg3m": 0.5, "reb": 2.0, "ast": 1.0, "stl": 0.4, "blk": 0.3, "tov": 0.7}


def residual_rows(post: pd.DataFrame, rest: pd.DataFrame, n_noise: np.ndarray, tag: dict,
                  min_rest: int = MIN_REST) -> list[dict]:
    """Moment estimates per player from posterior per-game lines `post` (indexed by player_id) and his games in `rest`.
    A factor stat enters only when its posterior mean is >= STAT_FLOOR (relative errors of tiny means are noise)."""
    agg = rest.groupby("player_id")[["min", "fgm", "fga", "ftm", "fta", "fg3m", "reb", "ast", "stl", "blk", "tov"]].sum()
    agg = agg.add_suffix("_r")
    agg["G"] = rest.groupby("player_id").size()
    p = post[pd.to_numeric(post["mpg"], errors="coerce") >= MIN_MPG]
    j = p.join(agg, how="inner")
    j = j[j["G"] >= min_rest]
    rows = []
    for pid, r in j.iterrows():
        m = np.array([float(r[s]) for s in STATS])
        if m[SI["fga"]] <= 0 or m[SI["fta"]] <= 0:
            continue
        G = float(r["G"])
        keep = np.array([float(r[s]) >= STAT_FLOOR[s] for s in FACTOR])
        if keep.sum() < 3:
            continue
        rel = np.array([float(r[f"{s}_r"]) / G / max(float(r[s]), 1e-6) - 1 for s in FACTOR])
        var = game_var_matrix(m[None, :])[0]  # per-game variance of each raw stat
        sd_rel = np.array([np.sqrt(max(var[SI[s]], 0.0) / G) / max(float(r[s]), 1e-6) for s in FACTOR])
        R = (np.outer(rel, rel) - n_noise * np.outer(sd_rel, sd_rel))[np.ix_(keep, keep)]
        k = int(keep.sum())
        off = (R.sum() - np.trace(R)) / (k * (k - 1))
        diag = dict(zip([s for s, kk in zip(FACTOR, keep, strict=True) if kk], np.diag(R), strict=True))
        fgp, ftp = float(r["fgm"]) / float(r["fga"]), float(r["ftm"]) / float(r["fta"])
        fga_r, fta_r = float(r["fga_r"]), float(r["fta_r"])
        rows.append({**tag, "pid": pid, "g": float(r.get("games_played", 0) or 0), "mpg": float(r["mpg"]),
                     "rel_min": float(r["min_r"]) / G / float(r["mpg"]) - 1,
                     "vol": off, "stat": float(np.trace(R) / k - off),
                     **{f"d_{s}": (float(diag[s] - off) if s in diag else np.nan) for s in FACTOR},
                     "fg": ((float(r["fgm_r"]) / fga_r - fgp) ** 2 - fgp * (1 - fgp) / fga_r) if fga_r > 0 else np.nan,
                     "ft": ((float(r["ftm_r"]) / fta_r - ftp) ** 2 - ftp * (1 - ftp) / fta_r) if fta_r >= 50 else np.nan})
    return rows


def load_games(T: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    pg = pd.read_csv(REPO / f"data/raw/espn_boxscores/player_games_{T}.csv.gz")
    tg = pd.read_csv(REPO / f"data/raw/espn_boxscores/team_games_{T}.csv.gz")
    pg = pg[pg["regular_season"].astype(bool)].copy()
    pg["played"] = pg["played"].astype(bool) & (pg["min"].fillna(0) > 0)
    pg["game_date"] = pg["game_date"].astype(str)
    return pg, tg


def checkpoint_rows(T: int, n_noise: np.ndarray, horizon: int = 0) -> pd.DataFrame:
    """horizon > 0: the target is his games in the next `horizon` days (>= 2 games) instead of the rest of the season."""
    pg, tg = load_games(T)
    prior = prior_for(T, pg)
    start = date.fromisoformat(str(pg["game_date"].min()))
    played = pg[pg["played"]]
    rows: list[dict] = []
    for d in DAYS:
        as_of = str(start + timedelta(days=d - 1))  # games on the as-of date are included; day 0 = before any game
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            post, _ = inseason.update_projections(prior, pg, tg, as_of, population_prior=False, league_offset=False)
        rest = played[played["game_date"] > as_of]
        if horizon:
            rest = rest[rest["game_date"] <= str(start + timedelta(days=d - 1 + horizon))]
        new = residual_rows(post.set_index("player_id"), rest, n_noise, {"season": T, "day": d},
                            min_rest=2 if horizon else MIN_REST)
        rows += new
        print(f"  {T} day {d}: {len(new)} players", file=sys.stderr)
    return pd.DataFrame(rows)


def this_season_rows(audit: Path, through: str, n_noise: np.ndarray) -> pd.DataFrame:
    """Same residuals for this season's week-start projection files (audit inputs/proj_wN.csv, N >= 2 = the in-season
    file), rest = his games from the week start through `through`. In-sample for the T-033 backtest weeks."""
    pg, _ = load_games(2027)
    played = pg[pg["played"] & (pg["game_date"] <= through)]
    sched = json.loads((REPO / "data/manual/league_schedule.json").read_text())
    rows: list[dict] = []
    for w in sched["weeks"]:
        f = audit / "inputs" / f"proj_w{w['week']}.csv"
        if not f.exists():
            continue
        post = pd.read_csv(f).set_index("player_id")
        if "games_played" not in post:
            post["games_played"] = 0.0
        rows += residual_rows(post, played[played["game_date"] >= w["start"]], n_noise,
                              {"season": 2027, "day": int(w["week"])})
    return pd.DataFrame(rows)


def noise_corr_factor() -> np.ndarray:
    """Within-game correlation of the 8 factor stats (cal.NOISE_CORR; attempts/counts, not makes-given-attempts)."""
    idx = [cal.NOISE_ORDER.index(s) for s in FACTOR]
    return np.array(cal.NOISE_CORR)[np.ix_(idx, idx)]


def sim_tier(mpg: float) -> tuple[float, float, float]:
    """The simulator's preseason variances (vol, FG%, FT%) for a player at `mpg` (cal.ERROR_BY_MPG, first match)."""
    t = next((t for t in cal.ERROR_BY_MPG if mpg >= t[0]), cal.ERROR_BY_MPG[-1])
    return t[1] ** 2, t[2] ** 2, t[3] ** 2


def fit(g: np.ndarray, x: np.ndarray, floor: bool = False) -> np.ndarray:
    """[c, n0] (or [c, n0, f]) by least squares of E[x] = c * (f + (1 - f) * n0 / (n0 + g))."""
    def res(th: np.ndarray) -> np.ndarray:
        c, n0 = np.exp(th[0]), np.exp(th[1])
        f = 1 / (1 + np.exp(-th[2])) if floor else 0.0
        return c * (f + (1 - f) * n0 / (n0 + g)) - x
    th0 = np.array([np.log(max(float(np.nanmean(x)), 1e-4)), np.log(10.0)] + ([-1.0] if floor else []))
    th = least_squares(res, th0).x
    out = [float(np.exp(th[0])), float(np.exp(th[1]))]
    if floor:
        out.append(float(1 / (1 + np.exp(-th[2]))))
    return np.array(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seasons", default="2025,2026")
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--cache", type=Path, help="parquet/pickle cache of the checkpoint rows")
    ap.add_argument("--this-season", type=Path, help="audit dir (e.g. data/processed/audit/2026-12-20): fit on this "
                    "season's week-start files instead (in-sample for the T-033 backtest)")
    ap.add_argument("--horizon", type=int, default=0, help="target = his games in the next H days (0 = rest of season)")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    nc = noise_corr_factor()
    if a.this_season:
        d = this_season_rows(a.this_season, a.this_season.resolve().name, nc)
    elif a.cache and a.cache.exists():
        d = pd.read_pickle(a.cache)
    else:
        d = pd.concat([checkpoint_rows(int(T), nc, a.horizon) for T in a.seasons.split(",")], ignore_index=True)
        if a.cache:
            d.to_pickle(a.cache)
    d["cluster"] = pd.factorize(d["season"].astype(str) + "|" + d["pid"])[0]
    rng = np.random.default_rng(0)
    ncl = int(d["cluster"].max()) + 1
    cl = d["cluster"].to_numpy()
    by = [np.flatnonzero(cl == c) for c in range(ncl)]
    out: dict = {"seasons": a.seasons, "days": DAYS, "horizon_days": a.horizon, "n_rows": len(d), "n_player_seasons": ncl,
                 "population": f"posterior mpg >= {MIN_MPG}, >= {MIN_REST} rest-of-season games", "components": {}}
    # raw moments by checkpoint (sd scale), for the table
    out["by_day"] = {f"{s_}:{k}": {"n": int(len(v)), "g_median": float(v["g"].median()),
                              "rel_min_mad": float(v["rel_min"].abs().median()),
                              **{c: float(np.sqrt(max(v[c].mean(), 0))) for c in ("vol", "stat", "fg", "ft")}}
                     for (s_, k), v in d.groupby(["season", "day"])}
    gbins = [0, 1, 5, 10, 20, 30, 45, 60, 90]
    d["gbin"] = pd.cut(d["g"], gbins, right=False)
    out["by_games"] = {str(k): {"n": int(len(v)), **{c: float(np.sqrt(max(v[c].mean(), 0))) for c in ("vol", "stat", "fg", "ft")}}
                       for k, v in d.groupby("gbin", observed=True)}
    # normalise by the simulator's own preseason variance (tier by his posterior mpg, as the engine does): the fit's
    # level c says how this backtest's prior compares with the sim's anchor; (n0, floor) is the shape the sim uses
    d["anchor_vol"], d["anchor_fg"], d["anchor_ft"] = zip(*[sim_tier(m) for m in d["mpg"]], strict=True)
    d["anchor_stat"] = float(np.mean(np.square(list(cal.STAT_SD.values()))))
    for comp in ("vol", "stat", "fg", "ft"):
        k = d[comp].notna().to_numpy()
        if k.sum() < 50:
            continue
        g = d["g"].to_numpy()[k]
        y = (d[comp] / d[f"anchor_{comp}"]).to_numpy()[k]
        est = fit(g, y, floor=True)
        est0 = fit(g, y)
        boot, boot0 = [], []
        for _ in range(a.n_boot):
            idx = np.concatenate([by[c] for c in rng.integers(0, ncl, ncl)])
            idx = idx[k[idx]]
            gi, yi = d["g"].to_numpy()[idx], (d[comp] / d[f"anchor_{comp}"]).to_numpy()[idx]
            boot.append(fit(gi, yi, floor=True))
            boot0.append(fit(gi, yi))
        B, B0 = np.array(boot), np.array(boot0)
        n0, f = float(est[1]), float(est[2])
        r = {"level_c": float(est[0]), "level_c_se": float(np.std(B[:, 0], ddof=1)),
             "n0": n0, "n0_se": float(np.std(B[:, 1], ddof=1)), "floor": f, "floor_se": float(np.std(B[:, 2], ddof=1)),
             "sd_ratio_at_g": {gg: round(float(np.sqrt(f + (1 - f) * n0 / (n0 + gg))), 3) for gg in (5, 10, 20, 30, 50)},
             "sd_ratio_se_at_g": {gg: round(float(np.std(np.sqrt(B[:, 2] + (1 - B[:, 2]) * B[:, 1] / (B[:, 1] + gg)),
                                                       ddof=1)), 3) for gg in (5, 10, 20, 30, 50)},
             "no_floor": {"level_c": float(est0[0]), "n0": float(est0[1]), "n0_se": float(np.std(B0[:, 1], ddof=1)),
                          "sse_ratio_vs_floor": float(np.sum((est0[0] * est0[1] / (est0[1] + g) - y) ** 2)
                                                      / np.sum((est[0] * (f + (1 - f) * n0 / (n0 + g)) - y) ** 2))}}
        out["components"][comp] = r
        print(comp, json.dumps(r), file=sys.stderr)
    txt = json.dumps(out, indent=1, default=str)
    print(txt)
    if a.out:
        a.out.write_text(txt + "\n")


if __name__ == "__main__":
    main()
