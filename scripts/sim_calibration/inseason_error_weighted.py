"""T-033, method 2 (adopted): the simulator's projection-error VARIANCE MULTIPLIER in season, volume-weighted.

    python scripts/sim_calibration/inseason_error_weighted.py [--seasons 2025,2026] [--horizon 250] [--n-boot 200] \
        [--this-season data/processed/audit/2026-12-20] [--out scripts/sim_calibration/report_inseason_error.json]

Why a second method: team weekly totals are sums of games x per-game means, so what the week sim needs is the error of
(games x mean) for the players who carry the volume. inseason_error_fit.py (method 1) averages RELATIVE errors over
players (role players with big relative errors dominate). Adopted: horizon 250 days = rest of season (the simulator draws
the error once per season, so it must hold for season sims; it is precise for FG%/FT%); --horizon 7 (next week, what week
sims score) is the check: counting stats agree (k 0.27 vs 0.33 at >= 5 games).

Data (out of sample): 2024-25 and 2025-26 ESPN box scores; prior = project_core + ESPN 50/50 (inseason_error_fit.prior_for);
posterior = production `inseason.update_projections` (population prior and league offset off) as of weekly dates;
target = his games in the next `horizon` days (>= 2 games; 250 = the rest of the season). Per player-checkpoint and stat s (posterior mean >= 0.3):
  excess = (actual week total - G m)^2 - G var_game(m)     (production game-noise model; G = his games that week)
  scale  = (G m)^2 x sim preseason variance of s           (cal.ERROR_BY_MPG tier vol^2 + cal.STAT_SD[s]^2, by posterior mpg)
FG% / FT%: excess = (makes - p A)^2 - A p (1 - p), scale = A^2 x tier sd^2 (A = his attempts that week).
Common volume factor ("vol"): cross products (dev_s x dev_t) - G x within-game noise cov over stat pairs, scale =
(G m_s)(G m_t) tier vol^2. Per-stat k = that stat's total variance; the engine gives the stat-specific factor the rest:
stat sd^2 -> max(0, k_s (vol^2 + sd_s^2) - k_vol vol^2).
Multiplier by bin of games played g: k(g) = sum(excess) / sum(scale) (ratio estimator; 1 = the sim's preseason error is the
right size). Fitted curve k(g) = c (f + (1 - f) n0 / (n0 + g)) by WLS on the bin estimates; the simulator uses
sd x sqrt(k(g)) capped at 1. SEs: player-season cluster bootstrap (whole pipeline after the posterior).
--this-season: the same statistic on this season's week-start projection files (in-sample for the T-033 backtest).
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
sys.path.insert(0, str(Path(__file__).parent))

from inseason_error_fit import load_games, prior_for, sim_tier  # noqa: E402

from fantasy.model import inseason  # noqa: E402
from fantasy.model.lines import STATS  # noqa: E402
from fantasy.model.noise import game_var_matrix  # noqa: E402
from fantasy.sim import calibration as cal  # noqa: E402

FACTOR = ["fga", "fta", "fg3m", "reb", "ast", "stl", "blk", "tov"]
# count = the 8 factor stats pooled (total variance); vol = the common factor (cross-stat products); one entry per factor
# stat (its total variance: vol + stat-specific); FG% / FT%
COMPONENTS = ["count", "vol", *FACTOR, "fg_pct", "ft_pct"]
NOISE_IDX = {s: cal.NOISE_ORDER.index(s) for s in FACTOR}


def sel(d: pd.DataFrame, comp: str) -> pd.DataFrame:
    if comp == "count":
        return d[d["comp"] == "count"]
    if comp == "vol":
        return d[d["comp"] == "cross"]
    if comp in FACTOR:
        return d[(d["comp"] == "count") & (d["stat"] == comp)]
    return d[d["comp"] == comp]
GBINS = [0, 1, 5, 10, 20, 30, 45, 90]
DAYS = list(range(0, 140, 7))
MIN_MPG = 15.0


def rows_for(post: pd.DataFrame, week: pd.DataFrame, tag: dict) -> list[dict]:
    agg = week.groupby("player_id")[["fgm", "fga", "ftm", "fta", *[s for s in FACTOR if s not in ("fga", "fta")]]].sum()
    agg = agg.add_suffix("_a")
    agg["G"] = week.groupby("player_id").size()
    p = post[pd.to_numeric(post["mpg"], errors="coerce") >= MIN_MPG]
    j = p.join(agg, how="inner")
    j = j[j["G"] >= 2]
    out = []
    for pid, r in j.iterrows():
        m = np.array([float(r[s]) for s in STATS])
        if m[STATS.index("fga")] <= 0 or m[STATS.index("fta")] <= 0:
            continue
        var = game_var_matrix(m[None, :])[0]
        G = float(r["G"])
        vol2, fg2, ft2 = sim_tier(float(r["mpg"]))
        g = float(r.get("games_played", 0) or 0)
        base = {**tag, "pid": pid, "g": g}
        kept = []
        for s in FACTOR:
            mu = float(r[s])
            if mu < 0.3:
                continue
            kept.append(s)
            ex = (float(r[f"{s}_a"]) - G * mu) ** 2 - G * max(float(var[STATS.index(s)]), 0.0)
            out.append({**base, "comp": "count", "stat": s, "ex": ex, "scale": (G * mu) ** 2 * (vol2 + cal.STAT_SD[s] ** 2)})
        # common (volume) factor: cross products of two stats' deviations minus their within-game noise covariance;
        # in the sim's one-factor model E = (G m_s)(G m_t) vol^2
        for i_, s in enumerate(kept):
            for t in kept[i_ + 1:]:
                ms, mt = float(r[s]), float(r[t])
                rho = cal.NOISE_CORR[NOISE_IDX[s]][NOISE_IDX[t]]
                cov = G * rho * np.sqrt(max(float(var[STATS.index(s)]), 0.0) * max(float(var[STATS.index(t)]), 0.0))
                ex = (float(r[f"{s}_a"]) - G * ms) * (float(r[f"{t}_a"]) - G * mt) - cov
                out.append({**base, "comp": "cross", "stat": f"{s}*{t}", "ex": ex, "scale": G * ms * G * mt * vol2})
        for comp, mk, at, sd2 in (("fg_pct", "fgm", "fga", fg2), ("ft_pct", "ftm", "fta", ft2)):
            A = float(r[f"{at}_a"])
            if A <= 0:
                continue
            pp = float(r[mk]) / float(r[at])
            ex = (float(r[f"{mk}_a"]) - pp * A) ** 2 - A * pp * (1 - pp)
            out.append({**base, "comp": comp, "stat": comp, "ex": ex, "scale": A**2 * sd2})
    return out


def oos_rows(T: int, horizon: int) -> pd.DataFrame:
    pg, tg = load_games(T)
    prior = prior_for(T, pg)
    start = date.fromisoformat(str(pg["game_date"].min()))
    played = pg[pg["played"]]
    rows: list[dict] = []
    for d in DAYS:
        as_of = str(start + timedelta(days=d - 1))
        nxt = str(start + timedelta(days=d - 1 + horizon))
        wk = played[(played["game_date"] > as_of) & (played["game_date"] <= nxt)]
        if wk.empty:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            post, _ = inseason.update_projections(prior, pg, tg, as_of, population_prior=False, league_offset=False)
        new = rows_for(post.set_index("player_id"), wk, {"season": T, "day": d})
        rows += new
        print(f"  {T} day {d}: {len(new)} rows", file=sys.stderr)
    return pd.DataFrame(rows)


def this_season(audit: Path) -> pd.DataFrame:
    pg, _ = load_games(2027)
    played = pg[pg["played"]]
    sched = json.loads((REPO / "data/manual/league_schedule.json").read_text())
    rows: list[dict] = []
    for w in sched["weeks"]:
        f = audit / "inputs" / f"proj_w{w['week']}.csv"
        if not f.exists() or w["end"] > audit.resolve().name:
            continue
        post = pd.read_csv(f).set_index("player_id")
        if "games_played" not in post:
            post["games_played"] = 0.0
        wk = played[(played["game_date"] >= w["start"]) & (played["game_date"] <= w["end"])]
        rows += rows_for(post, wk, {"season": 2027, "day": int(w["week"])})
    return pd.DataFrame(rows)


def curve(g: np.ndarray, th: np.ndarray) -> np.ndarray:
    c, n0, f = th
    return c * (f + (1 - f) * n0 / (n0 + g))


def bins(d: pd.DataFrame) -> pd.DataFrame:
    d = d.assign(gb=pd.cut(d["g"], GBINS, right=False))
    b = d.groupby("gb", observed=True).agg(ex=("ex", "sum"), scale=("scale", "sum"), g=("g", "mean"), n=("ex", "size"))
    b["k"] = b["ex"] / b["scale"]
    return b


def fit_curve(b: pd.DataFrame, w: np.ndarray) -> np.ndarray:
    g, k = b["g"].to_numpy(), b["k"].to_numpy()

    def res(t: np.ndarray) -> np.ndarray:
        th = np.array([np.exp(t[0]), np.exp(t[1]), 1 / (1 + np.exp(-t[2]))])
        return np.sqrt(w) * (curve(g, th) - k)
    t = least_squares(res, np.array([0.0, np.log(5.0), -1.0])).x
    return np.array([np.exp(t[0]), np.exp(t[1]), 1 / (1 + np.exp(-t[2]))])


def analyse(d: pd.DataFrame, n_boot: int, rng: np.random.Generator, fit_it: bool = True) -> dict:
    d = d.assign(cluster=pd.factorize(d["season"].astype(str) + "|" + d["pid"].astype(str))[0])
    ncl = int(d["cluster"].max()) + 1
    by = d.groupby("cluster").indices
    out: dict = {"n_rows": len(d), "n_player_seasons": ncl}
    for comp in COMPONENTS:
        x = sel(d, comp)
        b = bins(x)
        boots_k, boots_th = [], []
        for _ in range(n_boot):
            idx = np.concatenate([by[c] for c in rng.integers(0, ncl, ncl)])
            xb = d.iloc[idx]
            bb = bins(sel(xb, comp)).reindex(b.index)
            boots_k.append(bb["k"].to_numpy())
            if fit_it:
                boots_th.append(fit_curve(bb.fillna(bb.mean()), b["n"].to_numpy()))
        K = np.array(boots_k)
        se = np.nanstd(K, axis=0, ddof=1)
        r: dict = {"bins": {str(i): {"n": int(v.n), "g_mean": round(float(v.g), 1), "k": round(float(v.k), 3),
                                     "k_se": round(float(s), 3)} for (i, v), s in zip(b.iterrows(), se, strict=True)},
                   "pooled_g_ge_5": None}
        m5 = x["g"] >= 5
        if m5.any():
            kk = float(x.loc[m5, "ex"].sum() / x.loc[m5, "scale"].sum())
            ks = []
            for _ in range(n_boot):
                idx = np.concatenate([by[c] for c in rng.integers(0, ncl, ncl)])
                xb = d.iloc[idx]
                xb = sel(xb, comp)
                xb = xb[xb["g"] >= 5]
                ks.append(float(xb["ex"].sum() / xb["scale"].sum()))
            r["pooled_g_ge_5"] = {"k": round(kk, 3), "k_se": round(float(np.std(ks, ddof=1)), 3)}
        if fit_it:
            w = 1 / np.maximum(se, 1e-3) ** 2
            th = fit_curve(b, w)
            TH = np.array(boots_th)
            sdr = {gg: (round(float(np.sqrt(min(curve(np.array([gg]), th)[0], 1.0))), 3),
                        round(float(np.std([np.sqrt(min(curve(np.array([gg]), t)[0], 1.0)) for t in TH], ddof=1)), 3))
                   for gg in (0, 5, 10, 20, 30, 50)}
            r["fit"] = {"c": round(float(th[0]), 4), "n0": round(float(th[1]), 3), "floor": round(float(th[2]), 4),
                        "se": {"c": round(float(np.std(TH[:, 0], ddof=1)), 4), "n0": round(float(np.std(TH[:, 1], ddof=1)), 3),
                               "floor": round(float(np.std(TH[:, 2], ddof=1)), 4)},
                        "sd_ratio_at_g (ratio, SE)": sdr}
        out[comp] = r
        print(comp, json.dumps({k: v for k, v in r.items() if k != "bins"}), file=sys.stderr)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seasons", default="2025,2026")
    ap.add_argument("--horizon", type=int, default=250, help="days ahead (250 = rest of season, adopted; 7 = next week)")
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--this-season", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    if a.cache and a.cache.exists():
        d = pd.read_pickle(a.cache)
    else:
        d = pd.concat([oos_rows(int(T), a.horizon) for T in a.seasons.split(",")], ignore_index=True)
        if a.cache:
            d.to_pickle(a.cache)
    out = {"method": "inseason_error_weighted.py (see docstring)",
           "updater": "fantasy.model.inseason.update_projections, ros-proj-0.5.0 (population_prior=False, "
                      "league_offset=False)", "seasons": a.seasons, "horizon_days": a.horizon,
           "checkpoint_days": DAYS, "population": f"posterior mpg >= {MIN_MPG}, >= 2 games in the horizon",
           "oos": analyse(d, a.n_boot, rng)}
    if a.this_season:
        out["this_season_in_sample"] = analyse(this_season(a.this_season), a.n_boot, rng, fit_it=False)
    txt = json.dumps(out, indent=1, default=str)
    print(txt)
    if a.out:
        a.out.write_text(txt + "\n")


if __name__ == "__main__":
    main()
