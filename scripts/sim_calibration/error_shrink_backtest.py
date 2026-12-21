"""T-033: where is the simulator's excess weekly variance, and does shrinking the in-season projection error fix it?

    python scripts/sim_calibration/error_shrink_backtest.py --audit data/processed/audit/2026-12-20 [--sims 5000] \
        [--out scripts/sim_calibration/report_error_shrink_2026-12-20.json]

Needs a finished `scripts/audit/weekly_audit.py` run (its `inputs/`: rosters + projection file at each week start, from
git; `reviews/`: outcomes). Every variant predicts week k from the information at its start, with the CURRENT code
(banked records, streaming on, the audit's SimParams) and these overrides:
  preseason_err  season-sim-0.10.0 behaviour: season-level projection error at its preseason size (error_shrink off)
  no_proj_err    vol/stat/FG%/FT% error sds = 0: weekly variance from game noise + availability only
  shrink         season-sim-0.11.0 default: error variances x k(games played) (cal.INSEASON_ERROR_SHRINK), mean-neutral
  shrink_median  the same shrink with median-neutral log factors (exp(N(0, s)), as in 0.10.0)
1. Decomposition (per category, 96 team-weeks): squared residual r^2 = (actual - sim mean)^2 regressed on
   [V_err, V_rest] (no intercept), V_rest = sim variance without projection error, V_err = preseason_err variance - V_rest.
   Coefficient 1 = that component is the right size; < 1 = too big. SE: OLS with HC1 (team-weeks; matchups are not
   independent, so treat as rough).
2. Calibration per variant: matchup Brier, category Brier, logistic slope, var(z) per stat; paired Brier differences
   with SEs clustered by matchup.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/audit"))
import league_calibration as lc  # noqa: E402
from common import CATS, build_context, cluster_boot, fit_slope  # noqa: E402

from fantasy.league.settings import load_settings  # noqa: E402
from fantasy.league.standings import load_standings  # noqa: E402
from fantasy.model.lines import load_projections  # noqa: E402
from fantasy.sim.context import build_context as sim_context  # noqa: E402
from fantasy.sim.engine import SimParams  # noqa: E402
from fantasy.sim.league import from_json  # noqa: E402
from fantasy.sim.schedule import LEAGUE_SCHEDULE_PATH  # noqa: E402

VARIANTS: dict[str, dict] = {
    "preseason_err": {"error_shrink": False},
    "no_proj_err": {"error_shrink": False, "vol_sd": 0.0, "stat_sd": 0.0, "fg_pct_sd": 0.0, "ft_pct_sd": 0.0},
    "shrink": {"error_shrink": True},
    "shrink_median": {"error_shrink": True, "mean_neutral": False},
}


def predict(inp: Path, week, sims: int, over: dict) -> dict:  # noqa: ANN001
    league = from_json(inp / f"rosters_w{week.week}.json")
    settings = load_settings().model_copy(update={"num_teams": len(league.rosters)})
    ctx = sim_context(load_projections(inp / f"proj_w{week.week}.csv"), settings, league.team_ids,
                      schedule_file=LEAGUE_SCHEDULE_PATH, team_names=league.names, standings=load_standings(),
                      as_of=week.start)
    p = SimParams(n_sims=sims, seed=0, streaming=True, il_replacement=True, il_min_spell_days=7.0, roster_cap=True,
                  **over)
    res = ctx.simulator(p).run(league)
    return json.loads(json.dumps(lc.week_preds(res, week.week, week.matchups), default=float))


def team_rows(ms: list[dict], preds: dict, mode: str) -> list[dict]:
    rows = []
    for m in ms:
        wk = preds[mode][str(m["week"])]
        for t in (m["a"], m["b"]):
            pr = wk["teams"][str(t)]
            rows.append({"week": m["week"], "team": t, "matchup": f"{m['week']}:{min(m['a'], m['b'])}",
                         **{c: (lc.catval(m["tot"][t], c), pr[c]["mean"], pr[c]["sd"]) for c in CATS}})
    return rows


def decompose(rows_pre: list[dict], rows_no: list[dict]) -> dict:
    out = {}
    for c in CATS:
        act = np.array([r[c][0] for r in rows_pre])
        mu = np.array([r[c][1] for r in rows_pre])
        v_full = np.array([r[c][2] ** 2 for r in rows_pre])
        v_rest = np.array([r[c][2] ** 2 for r in rows_no])
        v_err = np.maximum(v_full - v_rest, 0.0)
        r2 = (act - mu) ** 2
        res = {"share_err": float(v_err.sum() / v_full.sum()), "var_z_full": float(np.mean(r2 / v_full)),
               "var_z_no_err": float(np.mean(r2 / v_rest))}
        # r^2 / v_full = a * v_err / v_full + b * v_rest / v_full (weighted LS: scale-free across teams)
        X = np.column_stack([v_err, v_rest]) / v_full[:, None]
        y = r2 / v_full
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        e = y - X @ beta
        n, k = X.shape
        xtx = np.linalg.inv(X.T @ X)
        cov = xtx @ (X.T * e**2) @ X @ xtx * n / (n - k)
        res.update({"coef_err": float(beta[0]), "coef_err_se": float(np.sqrt(cov[0, 0])),
                    "coef_rest": float(beta[1]), "coef_rest_se": float(np.sqrt(cov[1, 1]))})
        # implied scale on the projection-error variance if the rest is right (coef_rest fixed at 1)
        a1 = float(np.sum((y - X[:, 1]) * X[:, 0]) / np.sum(X[:, 0] ** 2))
        res["coef_err_given_rest_1"] = a1
        out[c] = {k_: round(v, 3) for k_, v in res.items()}
    return out


def scores(ms: list[dict], preds: dict, mode: str) -> dict[str, np.ndarray]:
    M = lc.attach_preds(ms, preds, mode)
    p = np.array([m["p_win_a"] + 0.5 * m["p_tie"] for m in M])
    y = np.array([0.5 + 0.5 * np.sign(m["score"][0] - m["score"][1]) for m in M])
    pc = np.array([[m["p_cat_a"][c] + 0.5 * m["p_cat_tie"][c] for c in CATS] for m in M])
    yc = np.array([[0.5 + 0.5 * m["cat_res"][c] for c in CATS] for m in M])
    ex = np.array([m["exp_cats_a"] - (m["score"][0] + 0.5 * (9 - sum(m["score"]))) for m in M])
    return {"p": p, "y": y, "pc": pc, "yc": yc, "match_brier": (p - y) ** 2, "cat_brier": ((pc - yc) ** 2).mean(1),
            "cats_sq_err": ex**2}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--audit", type=Path, required=True)
    ap.add_argument("--sims", type=int, default=5000)
    ap.add_argument("--variants", default=",".join(VARIANTS))
    ap.add_argument("--extra", default="", help='JSON {name: SimParams overrides} added to the variants')
    ap.add_argument("--out", type=Path)
    ap.add_argument("--dump", type=Path, help="write the per-variant week predictions here (for further analysis)")
    a = ap.parse_args()
    actx = build_context(None, date.fromisoformat(a.audit.resolve().name), a.audit, a.sims)
    rev = {(w.week, y): json.loads((a.audit / f"reviews/w{w.week}_t{y}.json").read_text())["review"]
           for w in actx.weeks for y in actx.slot2yahoo.values()}
    ms, _ = lc.outcomes(actx, rev)
    variants = {k: VARIANTS[k] for k in a.variants.split(",") if k}
    variants.update(json.loads(a.extra) if a.extra else {})
    preds: dict = {}
    for name, over in variants.items():
        preds[name] = {str(w.week): predict(a.audit / "inputs", w, a.sims, over) for w in actx.weeks}
        print(f"  {name} done", file=sys.stderr)
    if a.dump:
        a.dump.write_text(json.dumps(preds))
    out: dict = {"audit": str(a.audit), "sims": a.sims, "n_matchups": len(ms), "variants": variants}
    if {"preseason_err", "no_proj_err"} <= set(preds):
        out["decomposition"] = decompose(team_rows(ms, preds, "preseason_err"), team_rows(ms, preds, "no_proj_err"))
    rng = np.random.default_rng(0)
    groups = np.array([f"{m['week']}:{min(m['a'], m['b'])}" for m in ms])
    sc = {k: scores(ms, preds, k) for k in preds}
    out["calibration"] = {}
    for k, s in sc.items():
        z = lc.zsummary(ms, preds, k)
        gc = np.repeat(groups, len(CATS))
        pcf, ycf = s["pc"].ravel(), s["yc"].ravel()
        slope_se, _ = cluster_boot(lambda i, pcf=pcf, ycf=ycf: fit_slope(pcf[i], ycf[i]), gc, 300, rng)
        out["calibration"][k] = {
            "match_brier": round(float(s["match_brier"].mean()), 4), "match_slope": round(fit_slope(s["p"], s["y"]), 3),
            "match_fav_pred": round(float(np.where(s["p"] >= .5, s["p"], 1 - s["p"]).mean()), 3),
            "match_fav_won": round(float(np.where(s["p"] >= .5, s["y"], 1 - s["y"]).mean()), 3),
            "cat_brier": round(float(s["cat_brier"].mean()), 4), "cat_slope": round(fit_slope(pcf, ycf), 3),
            "cat_slope_se": round(slope_se, 3), "exp_cats_rmse": round(float(np.sqrt(s["cats_sq_err"].mean())), 3),
            "mean_z": {c: round(v["mean_z"], 2) for c, v in z.items()},
            "var_z": {c: round(v["var_z"], 2) for c, v in z.items()},
            "var_z_se": {c: round(v["var_z_se"], 2) for c, v in z.items()}}
        print(k, json.dumps(out["calibration"][k]), file=sys.stderr)
    base = "preseason_err" if "preseason_err" in sc else next(iter(sc))
    out["paired"] = {}
    for k in sc:
        if k == base:
            continue
        r = {}
        for key in ("match_brier", "cat_brier", "cats_sq_err"):
            d = sc[k][key] - sc[base][key]
            se, _ = cluster_boot(lambda i, d=d: float(d[i].mean()), groups, 2000, rng)
            r[key] = [round(float(d.mean()), 5), round(se, 5)]
        out["paired"][f"{k} - {base} (mean, SE clustered by matchup; negative = {k} better)"] = r
    txt = json.dumps(out, indent=1)
    print(txt)
    if a.out:
        a.out.write_text(txt + "\n")


if __name__ == "__main__":
    main()
