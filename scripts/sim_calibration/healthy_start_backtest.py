"""T-034: week-start backtest of `SimParams.healthy_start` (option, not adopted) and refit of cal.STREAM_USAGE.

    python scripts/sim_calibration/healthy_start_backtest.py --audit data/processed/audit/2026-12-27 [--sims 10000] \
        [--jobs 5] [--out scripts/sim_calibration/report_healthy_start_2026-12-27.json]

Needs a finished `scripts/audit/weekly_audit.py` run (inputs/ + reviews/, read only). Every variant predicts week k from its
week-start rosters + projection file with the current code (banked records, same random numbers). Week 1 uses the
preseason file, so its availability cannot change. Variants: "old" = season-sim-0.11.0 (healthy_start off, stream_usage 0.22),
"old_0" = the same without streaming, "new_U" = healthy_start on, stream_usage U. The refit is the U that closes the
actual - simulated games gap (linear between the two nearest U; IN SAMPLE: same weeks as the scores; the split-half fits
show its stability). "totals_*" and "games_sq_err" are secondary scores, added after a first look at the Brier scores.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inseason_error_fit import load_games  # noqa: E402, I001
from error_shrink_backtest import CATS, build_context, cluster_boot, fit_slope, lc, predict, scores  # noqa: E402

from fantasy.league.settings import load_settings  # noqa: E402
from fantasy.league.standings import load_standings  # noqa: E402
from fantasy.model.lines import load_projections  # noqa: E402
from fantasy.sim.context import build_context as sim_context  # noqa: E402
from fantasy.sim.engine import SimParams  # noqa: E402
from fantasy.sim.league import from_json  # noqa: E402
from fantasy.sim.schedule import LEAGUE_SCHEDULE_PATH  # noqa: E402

OLD = {"healthy_start": False, "stream_usage": 0.22}


def job(a: tuple) -> tuple[str, int, dict]:
    name, inp, week, sims, over = a
    return name, week.week, predict(inp, week, sims, over)


def total_scores(ms: list[dict], preds: dict, k: str, base: str) -> dict[str, np.ndarray]:
    """Per matchup, secondary scores on the weekly team totals (mean over 2 teams x 9 categories): Gaussian negative log
    likelihood with the variant's own mean and sd; squared error in units of the BASE variant's sd (mean only); squared
    error of games per team-week."""
    nll, se, gm = [], [], []
    for m in ms:
        a, b, g = [], [], []
        for t in (m["a"], m["b"]):
            pr, p0 = (preds[x][str(m["week"])]["teams"][str(t)] for x in (k, base))
            g.append((m["games"][t] - pr["games"]) ** 2)
            for c in CATS:
                y = lc.catval(m["tot"][t], c)
                a.append(0.5 * ((y - pr[c]["mean"]) / pr[c]["sd"]) ** 2 + np.log(pr[c]["sd"] / p0[c]["sd"]))
                b.append(((y - pr[c]["mean"]) / p0[c]["sd"]) ** 2)
        nll.append(np.mean(a))
        se.append(np.mean(b))
        gm.append(np.mean(g))
    return {"totals_nll": np.array(nll), "totals_sq_err": np.array(se), "games_sq_err": np.array(gm)}


def player_rows(a: tuple) -> list[dict]:
    """Rostered players of one week (in-season file): simulated vs actual games played that week, per variant."""
    inp, week, sims = a
    league = from_json(inp / f"rosters_w{week.week}.json")
    settings = load_settings().model_copy(update={"num_teams": len(league.rosters)})
    sc = sim_context(load_projections(inp / f"proj_w{week.week}.csv"), settings, league.team_ids, schedule_file=LEAGUE_SCHEDULE_PATH,
                     team_names=league.names, standings=load_standings(), as_of=week.start)
    df = sc.proj.df
    if "games_played" not in df:
        return []
    pids = [p for t in league.team_ids for p in league.rosters[t] if p in df.index]
    pg, _ = load_games(2027)
    pg = pg[pg["played"] & (pg["game_date"] >= str(week.start)) & (pg["game_date"] <= str(week.end))]
    act = pg.groupby("player_id").size()
    res = {}
    for k, on in (("old", False), ("new", True)):
        sim = sc.simulator(SimParams(n_sims=sims, seed=0, healthy_start=on))
        sim._out_now = set(league.out_now)
        d0, d1 = sim.week_slices[0]
        h = sim._player_arrays(pids)
        res[k] = h["health"][:, : len(pids), d0:d1].sum(2).mean(0)
        n = np.array([sim.plays[sim.team_row.get(str(df.loc[p, "team"]), len(sim.team_row))][d0:d1].sum() for p in pids])
    rows = []
    for i, p in enumerate(pids):
        r = df.loc[p]
        out = r["status"] in ("out", "out_for_season") or p in league.out_now
        grp = ("out, 0 games played" if not r["games_played"] else "out") if out else "gtd" if r["status"] == "gtd" else \
            "0 games played" if not r["games_played"] else "healthy, played last game" if r["missed_streak"] == 0 else "healthy, missed last game(s)"
        rows.append({"week": week.week, "pid": p, "group": grp, "n": int(n[i]), "actual": int(act.get(p, 0)),
                     "old": float(res["old"][i]), "new": float(res["new"][i])})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--audit", type=Path, required=True)
    ap.add_argument("--sims", type=int, default=10000)
    ap.add_argument("--usages", default="0,0.06,0.1,0.22")
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    ctx = build_context(None, date.fromisoformat(a.audit.resolve().name), a.audit, a.sims)
    rev = {(w.week, y): json.loads((a.audit / f"reviews/w{w.week}_t{y}.json").read_text())["review"]
           for w in ctx.weeks for y in ctx.slot2yahoo.values()}
    ms, _ = lc.outcomes(ctx, rev)
    variants: dict[str, dict] = {"old": OLD, "old_0": {**OLD, "stream_usage": 0.0},
                                 **{f"new_{u}": {"healthy_start": True, "stream_usage": float(u)} for u in a.usages.split(",")}}
    preds: dict = {v: {} for v in variants}
    with ProcessPoolExecutor(a.jobs) as ex:
        for n, w, p in ex.map(job, [(n, a.audit / "inputs", w, a.sims, o) for n, o in variants.items() for w in ctx.weeks]):
            preds[n][str(w)] = p
        pl = pd.DataFrame([r for rs in ex.map(player_rows, [(a.audit / "inputs", w, 2000) for w in ctx.weeks]) for r in rs])
    weeks = np.array([m["week"] for m in ms for _ in "ab"])
    cl = np.array([f"{m['week']}:{min(m['a'], m['b'])}" for m in ms])
    rng = np.random.default_rng(0)
    out: dict = {"audit": a.audit.name, "sims": a.sims, "n_matchups": len(ms), "variants": {}}
    sc, gap = {}, {}
    for k in variants:
        s = sc[k] = {**scores(ms, preds, k), **total_scores(ms, preds, k, "old")}
        z = lc.zsummary(ms, preds, k)
        gap[k] = np.array([m["games"][t] - preds[k][str(m["week"])]["teams"][str(t)]["games"] for m in ms for t in (m["a"], m["b"])])
        pc, yc, g9 = s["pc"].ravel(), s["yc"].ravel(), np.repeat(cl, len(CATS))
        slope_se, _ = cluster_boot(lambda i, pc=pc, yc=yc: fit_slope(pc[i], yc[i]), g9, 300, rng)
        out["variants"][k] = {
            **variants[k], "match_brier": round(float(s["match_brier"].mean()), 4), "cat_brier": round(float(s["cat_brier"].mean()), 4),
            "cats_mse": round(float(s["cats_sq_err"].mean()), 3), "match_slope": round(fit_slope(s["p"], s["y"]), 2),
            "cat_slope": round(fit_slope(pc, yc), 3), "cat_slope_se": round(slope_se, 3),
            "games_actual_minus_sim": round(float(gap[k].mean()), 2), "games_gap_se": round(float(gap[k].std(ddof=1) / np.sqrt(len(gap[k]))), 2),
            "games_gap_by_week": {int(w): round(float(gap[k][weeks == w].mean()), 2) for w in np.unique(weeks)},
            "mean_z": {c: round(v["mean_z"], 2) for c, v in z.items()}, "mean_z_se": {c: round(v["mean_z_se"], 2) for c, v in z.items()},
            "var_z": {c: round(v["var_z"], 2) for c, v in z.items()}, "var_z_se": {c: round(v["var_z_se"], 2) for c, v in z.items()}}
    out["paired vs old (mean, SE clustered by matchup; negative = better)"] = {}
    for k in variants:
        r = {}
        for lab, mask in (("all", np.ones(len(ms), bool)), ("weeks 2+", np.array([m["week"] >= 2 for m in ms]))):
            for key in ("match_brier", "cat_brier", "cats_sq_err", "totals_nll", "totals_sq_err", "games_sq_err"):
                d = (sc[k][key] - sc["old"][key])[mask]
                r[f"{key}, {lab}"] = [round(float(d.mean()), 5), round(float(d.std(ddof=1) / np.sqrt(len(d))), 5)]
        out["paired vs old (mean, SE clustered by matchup; negative = better)"][k] = r
    def share(g: pd.DataFrame) -> dict:
        n = g["n"].sum()
        e = {k: float((g["actual"] - g[k]).sum() / n) for k in ("old", "new")}
        bp = g.assign(e=g["actual"] - g["new"]).groupby("pid")[["e", "n"]].sum()
        se = float(np.sqrt(((bp["e"] - e["new"] * bp["n"]) ** 2).sum()) / n)
        return {"player_weeks": len(g), "team_games": int(n), "actual": round(float(g["actual"].sum() / n), 3),
                "old": round(float(g["old"].sum() / n), 3), "new": round(float(g["new"].sum() / n), 3), "se": round(se, 3)}
    out["share of team games played in the week, rostered players, weeks 2+ (SE of actual - new by player)"] = {
        **{str(k): share(g) for k, g in pl.groupby("group")}, "all": share(pl)}
    # usage closing the games gap, weeks 2+ (week 1 = preseason file: timing unchanged) and all weeks
    us = [float(u) for u in a.usages.split(",")]
    G = np.stack([gap[f"new_{u}"] for u in a.usages.split(",")])

    def solve(mask: np.ndarray) -> float:
        y = G[:, mask].mean(1)  # decreasing in u
        return float(np.interp(0.0, y[::-1], us[::-1])) if y[0] > 0 > y[-1] else (0.0 if y[0] <= 0 else float("nan"))

    wk = np.unique(weeks)
    boot = [solve(np.concatenate([np.flatnonzero(weeks == w) for w in rng.choice(wk, len(wk))])) for _ in range(1000)]
    out["usage_fit"] = {"all": round(solve(np.ones(len(weeks), bool)), 3), "se_by_week": round(float(np.nanstd(boot, ddof=1)), 3),
                        "weeks 2+": round(solve(weeks >= 2), 3), "weeks 1-4": round(solve(weeks <= 4), 3),
                        "weeks 5+": round(solve(weeks >= 5), 3)}
    txt = json.dumps(out, indent=1)
    print(txt)
    if a.out:
        a.out.write_text(txt + "\n")


if __name__ == "__main__":
    main()
