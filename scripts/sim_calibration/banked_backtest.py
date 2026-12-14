"""Week-start backtest of season-sim changes (T-018 banked results, T-024 streaming volume) on this season's weeks.

    python scripts/sim_calibration/banked_backtest.py --audit data/processed/audit/2026-12-13 [--sims 10000] [--out report.json]

Needs a finished `scripts/audit/weekly_audit.py` run: its `inputs/` (rosters + projections at each week start, from git)
and `reviews/` (outcomes). Every variant predicts week k from information available at its start. Variants:
  full_0.5     whole season re-simulated (0.9.0, except that the stream cap now scales with the days of the week)
  banked_X     starts at week k with the real records banked, stream_usage X
Reports games per team-week vs actual (by week) and paired Brier differences (SE clustered by matchup).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/audit"))
import league_calibration as lc  # noqa: E402
from common import CATS, build_context  # noqa: E402

from fantasy.league.settings import load_settings  # noqa: E402
from fantasy.league.standings import load_standings  # noqa: E402
from fantasy.model.lines import load_projections  # noqa: E402
from fantasy.sim.context import build_context as sim_context  # noqa: E402
from fantasy.sim.engine import SimParams  # noqa: E402
from fantasy.sim.league import from_json  # noqa: E402
from fantasy.sim.schedule import LEAGUE_SCHEDULE_PATH  # noqa: E402


def predict(inp: Path, week, banked: bool, usage: float, sims: int) -> dict:  # noqa: ANN001
    league = from_json(inp / f"rosters_w{week.week}.json")
    settings = load_settings().model_copy(update={"num_teams": len(league.rosters)})
    ctx = sim_context(load_projections(inp / f"proj_w{week.week}.csv"), settings, league.team_ids,
                      schedule_file=LEAGUE_SCHEDULE_PATH, team_names=league.names,
                      standings=load_standings() if banked else None, as_of=week.start)
    res = ctx.simulator(SimParams(n_sims=sims, seed=0, stream_usage=usage)).run(league)
    return json.loads(json.dumps(lc.week_preds(res, week.week, week.matchups), default=float))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audit", type=Path, required=True)
    ap.add_argument("--sims", type=int, default=10000)
    ap.add_argument("--usages", default="0.5,0.22,0.0")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    from datetime import date

    actx = build_context(None, date.fromisoformat(a.audit.resolve().name), a.audit, a.sims)
    rev = {(w.week, y): json.loads((a.audit / f"reviews/w{w.week}_t{y}.json").read_text())["review"]
           for w in actx.weeks for y in actx.slot2yahoo.values()}
    ms, _ = lc.outcomes(actx, rev)
    us = [float(u) for u in a.usages.split(",")]
    variants = {"full_0.5": (False, 0.5), **{f"banked_{u:g}": (True, u) for u in us}}
    out: dict = {"audit": str(a.audit), "sims": a.sims, "n_matchups": len(ms), "variants": {}}
    score: dict[str, dict[str, np.ndarray]] = {}
    for name, (banked, usage) in variants.items():
        preds = {name: {str(w.week): predict(a.audit / "inputs", w, banked, usage, a.sims) for w in actx.weeks}}
        M = lc.attach_preds(ms, preds, name)
        p = np.array([m["p_win_a"] + 0.5 * m["p_tie"] for m in M])
        y = np.array([0.5 + 0.5 * np.sign(m["score"][0] - m["score"][1]) for m in M])
        pc = np.array([[m["p_cat_a"][c] + 0.5 * m["p_cat_tie"][c] for c in CATS] for m in M])
        yc = np.array([[0.5 + 0.5 * m["cat_res"][c] for c in CATS] for m in M])
        ex = np.array([m["exp_cats_a"] - (m["score"][0] + 0.5 * (9 - sum(m["score"]))) for m in M])
        score[name] = {"match_brier": (p - y) ** 2, "cat_brier": ((pc - yc) ** 2).mean(1), "cats_se2": ex**2}
        gap = {w.week: [m["games"][t] - preds[name][str(w.week)]["teams"][str(t)]["games"]
                        for m in ms if m["week"] == w.week for t in (m["a"], m["b"])] for w in actx.weeks}
        z = lc.zsummary(ms, preds, name)
        allg = np.concatenate([np.array(v) for v in gap.values()])
        out["variants"][name] = {
            **{k: float(v.mean()) for k, v in score[name].items()},
            "games_gap_by_week": {k: round(float(np.mean(v)), 2) for k, v in gap.items()},
            "games_gap": float(allg.mean()), "games_gap_se": float(allg.std(ddof=1) / np.sqrt(len(allg))),
            "mean_z": {c: round(s["mean_z"], 2) for c, s in z.items()}, "var_z": {c: round(s["var_z"], 2) for c, s in z.items()}}
        print(name, json.dumps(out["variants"][name]), file=sys.stderr)
    wk = np.array([m["week"] for m in ms])

    def pair(a_: str, b_: str, mask: np.ndarray) -> dict:
        r = {}
        for k in score[a_]:
            d = (score[a_][k] - score[b_][k])[mask]
            r[k] = [round(float(d.mean()), 5), round(float(d.std(ddof=1) / np.sqrt(len(d))), 5)]
        return r

    out["paired (a - b: mean, SE over matchups; negative = a better)"] = {
        "banked_0.5 - full_0.5, weeks 2+": pair("banked_0.5", "full_0.5", wk >= 2),
        **{f"banked_{u:g} - banked_0.5, weeks 4+": pair(f"banked_{u:g}", "banked_0.5", wk >= 4) for u in us if u != 0.5}}
    # usage that closes the games gap, linear between the variants 0 and 0.5; fitted on weeks 1-3, checked on 4+
    if {"banked_0", "banked_0.5"} <= set(variants):
        g0, g5 = (out["variants"][k]["games_gap_by_week"] for k in ("banked_0", "banked_0.5"))
        for lab, ws in (("weeks 1-3", [1, 2, 3]), ("weeks 4+", [w for w in g0 if w >= 4]), ("all", list(g0))):
            off, on = np.mean([g0[w] for w in ws]), np.mean([g5[w] for w in ws])
            out.setdefault("usage_fit", {})[lab] = round(float(0.5 * off / (off - on)), 3)
    txt = json.dumps(out, indent=1)
    print(txt)
    if a.out:
        a.out.write_text(txt + "\n")


if __name__ == "__main__":
    main()
