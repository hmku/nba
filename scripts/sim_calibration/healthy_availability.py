"""T-034: how available is a player who is healthy today, k team games from now? Measured vs the simulator's flat gp/82.

    python scripts/sim_calibration/healthy_availability.py [--cache rows.pkl] [--boot 300] [--out report.json]

Rows = (player, as-of date), one per week, population = the engine's "healthy now" players: >= 1 game played this season, not
listed out, rest-of-season projected mpg >= 15.
  2024-25, 2025-26  production in-season updater run weekly on the project_core + ESPN prior (inseason_error_fit.prior_for);
                    no historical injury feed: "healthy" = he played his team's last game (missed_streak 0)
  2026-27           the committed morning files (one per week, Mondays or the next one), real `status`; both the
                    streak-0 subset (comparable with history) and every not-out player (= deployment) are reported
Outcome: played (minutes > 0) in his timeline's k-th next team game (production timeline rules, trades followed), up to
the fantasy-season end (NBA last day - 21 days). s = projected share (ros_share = gp / 82 = the simulator's P(play) at every k).
SEs: bootstrap over players (all seasons of a player together).
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
import warnings
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inseason_error_fit import load_games, prior_for  # noqa: E402

from fantasy.model import inseason  # noqa: E402
from fantasy.sim.engine import SimParams, _beta_params  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
F = "data/processed/projections_2026_27.inseason.csv"
KMAX = 60
MIN_MPG = 15.0
BINS = [(1, 1), (2, 3), (4, 6), (7, 10), (11, 15), (16, 20), (21, 30), (31, 40), (41, 60)]


def git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, check=True).stdout


def future(post: pd.DataFrame, as_of: str, last: str, pg: pd.DataFrame, sched: dict, season: int) -> list[dict]:
    """as_of = last completed day. Outcomes from the full-season timelines."""
    by = dict(tuple(pg.groupby("player_id")))
    rows = []
    for r in post.itertuples(index=False):
        mine = by.get(r.player_id)
        if mine is None or r.games_played < 1 or r.mpg < MIN_MPG:
            continue
        tl = inseason.player_timeline(mine, sched, str(r.team))
        d = tl["game_date"].astype(str)
        y = tl.loc[(d > as_of) & (d <= last), "played"].to_numpy(float)
        if len(y) < 1:
            continue
        rows.append({"season": season, "as_of": as_of, "pid": r.player_id, "s": float(r.gp) / 82, "sd": float(r.gp_sd) / 82,
                     "mpg": float(r.mpg), "g": int(r.games_played), "streak": int(r.missed_streak), "status": str(r.status),
                     "rem": int(r.ros_team_games), "y": np.r_[y[:KMAX], np.full(max(KMAX - len(y), 0), np.nan)],
                     "n": len(y), "mean": float(y.mean())})
    return rows


def schedules(tg: pd.DataFrame) -> dict[str, pd.DataFrame]:
    tg = tg[tg["regular_season"].astype(bool)].astype({"game_id": str, "game_date": str})
    return {t: g.sort_values(["game_date", "game_id"])[["game_id", "game_date"]].reset_index(drop=True) for t, g in tg.groupby("team")}


def history(T: int) -> list[dict]:
    pg, tg = load_games(T)
    pg["game_id"] = pg["game_id"].astype(str)
    prior, sched = prior_for(T, pg), schedules(tg)
    start = date.fromisoformat(pg["game_date"].min())
    last = str(date.fromisoformat(pg["game_date"].max()) - timedelta(days=21))
    rows = []
    for d in range(7, 141, 7):
        as_of = str(start + timedelta(days=d - 1))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fg = {t: int((s["game_date"] <= last).sum()) for t, s in sched.items()}
            post, _ = inseason.update_projections(prior, pg, tg, as_of, population_prior=False, league_offset=False,
                                                  fantasy_games=fg)
        rows += future(post[post["missed_streak"] == 0], as_of, last, pg, sched, T)
    return rows


def this_season() -> list[dict]:
    pg, tg = load_games(2027)
    pg["game_id"] = pg["game_id"].astype(str)
    sched = schedules(tg)
    by_day = {}
    for sha in git("log", "--format=%H", "--reverse", "--", F).split():
        df = pd.read_csv(io.StringIO(git("show", f"{sha}:{F}")))
        if "missed_streak" in df and "ros_team_games" in df:
            by_day[str(df["inseason_as_of"].iloc[0])] = df
    rows, nxt = [], ""
    for day, df in sorted(by_day.items()):
        if day < nxt:
            continue
        nxt = str(date.fromisoformat(day) + timedelta(days=7))
        # the as-of day itself may hold completed games or not: use the newest completed day the file has seen
        as_of = str(date.fromisoformat(day) - timedelta(days=1))
        rows += future(df[~df["status"].isin(["out", "out_for_season"])], as_of, "9999", pg, sched, 2027)
    return rows


def curve(d: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per k bin: games, actual share, mean projected share over the same games."""
    Y = np.stack(d["y"].to_list())
    s = d["s"].to_numpy()[:, None]
    n, a, p = [], [], []
    for lo, hi in BINS:
        y = Y[:, lo - 1:hi]
        ok = ~np.isnan(y)
        n.append(ok.sum())
        a.append(np.nansum(y) / max(ok.sum(), 1))
        p.append((ok * s).sum() / max(ok.sum(), 1))
    return np.array(n), np.array(a), np.array(p)


def table(d: pd.DataFrame, boot: int, rng: np.random.Generator) -> dict:
    n, a, p = curve(d)
    groups = [g for _, g in d.groupby("pid")]
    B = []
    for _ in range(boot):
        _, ba, bp = curve(pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))]))
        B.append(np.r_[ba, ba - bp])
    se = np.std(B, axis=0, ddof=1)
    m = len(BINS)
    return {"rows": len(d), "players": len(groups), "by_k": {
        f"{lo}-{hi}": {"n": int(n[i]), "actual": round(a[i], 3), "se": round(se[i], 3), "sim_flat": round(p[i], 3),
                       "gap": round(a[i] - p[i], 3), "gap_se": round(se[m + i], 3)}
        for i, (lo, hi) in enumerate(BINS) if n[i] >= 100}}


def predicted(d: pd.DataFrame, kappa: float | None, N: int = 200, seed: int = 0) -> np.ndarray:
    """(rows, KMAX) P(play k-th game) under the engine's spell model (SimParams rest_share, two_spell_prob; Beta(gp, gp_sd)):
    kappa None = circle (0.11.0); otherwise spell starts uniform on [0, G + kappa L] in healthy time, capped at G (0 = the circle
    conditioned on being healthy today; 1 = the engine's `healthy_start`, `SeasonSimulator._spells_after`)."""
    p, rng = SimParams(), np.random.default_rng(seed)
    out = np.full((len(d), KMAX), np.nan)
    for i, r in enumerate(d.itertuples()):
        T = float(max(r.rem, r.n))  # in team games
        t = np.arange(min(r.n, KMAX)) + 0.5
        a, b = _beta_params(np.array([r.s]), np.array([r.sd]))
        q = 1 - rng.beta(a[0], b[0], N)
        L, h = (1 - p.rest_share) * q * T, 1 - (1 - p.rest_share) * q
        rest = np.clip(1 - (1 - q) / np.maximum(h, 1e-9), 0, 1)
        two = rng.random(N) < p.two_spell_prob
        u = np.where(two, rng.uniform(0.2, 0.8, N), 1.0)
        L1, L2, G, u1, u2 = L * u, L * (1 - u), T - L, rng.random(N), rng.random(N)
        if kappa is None:
            a1, a2 = u1 * T, u1 * T + L1 + u2 * G
        else:
            x1 = np.minimum(u1 * (G + kappa * L), G)
            x2 = np.where(two, np.minimum(u2 * (G + kappa * L), G), G)
            a1, a2 = x1 + np.where(x1 <= x2, 0, L2), x2 + np.where(x1 <= x2, L1, 0)
        spell = (np.mod(t - a1[:, None], T) < L1[:, None]) | (np.mod(t - a2[:, None], T) < L2[:, None])
        out[i, : len(t)] = (~spell * (1 - rest[:, None])).mean(0)
    return out


def shape_fit(h: pd.DataFrame, t: pd.DataFrame, boot: int, rng: np.random.Generator) -> dict:
    """Error of the availability curve by k bin (RMS over bins; `shape` = after removing the mean gap, which belongs to the projection's
    gp, not to the timing), per timing rule; kappa chosen on 2024-26, checked on 2026-27."""
    rules: dict[str, float | None] = {"circle (0.11.0)": None, **{f"kappa {k:g}": k for k in (0.0, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0)}}
    out: dict = {}
    for lab, d in (("fit 2024-26", h), ("check 2026-27", t)):
        pid = pd.factorize(d["pid"])[0]
        Y = np.stack(d["y"].to_list())
        ok = ~np.isnan(Y)
        P = {k: predicted(d, v) for k, v in rules.items()}
        # per-player sums by bin so the bootstrap only reweights players
        def bins(M: np.ndarray, ok: np.ndarray = ok, pid: np.ndarray = pid) -> np.ndarray:
            c = np.stack([np.where(ok, M, 0)[:, lo - 1:hi].sum(1) for lo, hi in BINS], 1)
            return np.stack([np.bincount(pid, c[:, j], pid.max() + 1) for j in range(len(BINS))], 1)
        n, y, pr = bins(ok.astype(float)), bins(Y), {k: bins(v) for k, v in P.items()}
        use = n.sum(0) >= 100
        def gaps(w: np.ndarray, n=n, y=y, pr=pr, use=use) -> dict:  # noqa: ANN001
            return {k: ((w @ y - w @ v) / np.maximum(w @ n, 1))[use] for k, v in pr.items()}
        def rms(g: np.ndarray) -> tuple[float, float]:
            return float(np.sqrt((g**2).mean())), float(np.sqrt(((g - g.mean()) ** 2).mean()))
        g0 = gaps(np.ones(len(n)))
        labs = [f"{lo}-{hi}" for (lo, hi), u in zip(BINS, use, strict=True) if u]
        B = [gaps(np.bincount(rng.integers(0, len(n), len(n)), minlength=len(n)).astype(float)) for _ in range(boot)]
        best = lambda g, i: min((k for k in rules if rules[k] is not None), key=lambda k: rms(g[k])[i])  # noqa: E731
        out[lab] = {"rules": {k: {"rms": round(rms(v)[0], 4), "rms_shape": round(rms(v)[1], 4),
                                  "gap_by_k": dict(zip(labs, v.round(3).tolist(), strict=True)),
                                  "gap_se": np.std([b[k] for b in B], axis=0, ddof=1).round(3).tolist()} for k, v in g0.items()},
                    "best": {"rms": best(g0, 0), "rms_shape": best(g0, 1)},
                    "bootstrap share best (rms / shape)": {k: [round(float(np.mean([best(b, i) == k for b in B])), 2) for i in (0, 1)]
                                                           for k in rules if rules[k] is not None}}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--boot", type=int, default=300)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.cache and a.cache.exists():
        d = pd.read_pickle(a.cache)
    else:
        d = pd.DataFrame(history(2025) + history(2026) + this_season())
        if a.cache:
            d.to_pickle(a.cache)
    rng = np.random.default_rng(0)
    h = d[d["season"] < 2027]
    t = d[d["season"] == 2027]
    rep = {"population": __doc__.split("\n\n")[2],
           "2024-26, played last game": table(h, a.boot, rng),
           **{f"2024-26, played last game, s in [{lo},{hi})": table(h[(h.s >= lo) & (h.s < hi)], a.boot, rng)
              for lo, hi in ((0, .65), (.65, .75), (.75, .82), (.82, 1.01))},
           **{f"{y - 1}-{y % 100}, played last game": table(h[h.season == y], a.boot, rng) for y in (2025, 2026)},
           "2024-26, >= 24 mpg": table(h[h.mpg >= 24], a.boot, rng),
           "2026-27, played last game": table(t[t.streak == 0], a.boot, rng),
           "2026-27, not listed out (deployment)": table(t, a.boot, rng),
           "2026-27, not listed out, missed last game(s)": table(t[t.streak > 0], a.boot, rng),
           "2026-27, not listed out, >= 24 mpg": table(t[t.mpg >= 24], a.boot, rng)}
    rep["status x played last game, 2026-27"] = json.loads(
        t.assign(first=[v[0] for v in t["y"]], last_game=t["streak"] == 0).groupby(["status", "last_game"])
        .agg(rows=("s", "size"), played_next=("first", "mean"), s=("s", "mean"), played_all=("mean", "mean"))
        .round(3).reset_index().to_json(orient="records"))
    rep["timing"] = shape_fit(h, t[(t.streak == 0) & t.status.isin(["", "healthy"])], a.boot, rng)
    txt = json.dumps(rep, indent=1)
    if a.out:
        a.out.write_text(txt + "\n")
    for k, v in rep.items():
        if isinstance(v, dict) and "by_k" in v:
            print(f"\n{k}: rows {v['rows']}, players {v['players']}")
            for b, r in v["by_k"].items():
                print(f"  k {b:>6} n={r['n']:<6} actual {r['actual']:.3f} ({r['se']:.3f})  s {r['sim_flat']:.3f}  gap {r['gap']:+.3f} ({r['gap_se']:.3f})")
    print(json.dumps({k: rep[k] for k in rep if "status x" in k or k == "timing"}, indent=None))


if __name__ == "__main__":
    main()
