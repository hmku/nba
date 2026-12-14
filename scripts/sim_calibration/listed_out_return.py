"""When does a player listed out play again? Per-game return hazards fitted on every committed morning projection file.

    python scripts/sim_calibration/listed_out_return.py [--min-mpg 15] [--split 2026-11-15] [--out report.json]

Population = deployment: for each morning D (last commit with that `inseason_as_of`) every player with status "out" who has
played this season. Time = his team's games from D on until the first one he plays; right-censored at the last box score.
Hazard = P(back at game k | not back before), by games missed in a row (cal.RETURN_STREAKS) and k (cal.RETURN_GAMES).
--split fits on mornings up to that date and scores the later ones (share of the next 5 games already back by).
SEs: bootstrap over players. Constants: cal.RETURN_HAZARD, used by the season simulator (engine `_current_absence_days`).
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from fantasy.sim import calibration as cal

REPO = Path(__file__).resolve().parents[2]
F = "data/processed/projections_2026_27.inseason.csv"


def git(*a: str) -> str:
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, check=True).stdout


def rows(min_mpg: float, until: str = "9999") -> pd.DataFrame:
    by_day: dict[str, str] = {}
    for ln in git("log", "--format=%H", "--reverse", "--", F).split():
        df = pd.read_csv(io.StringIO(git("show", f"{ln}:{F}")))
        if "missed_streak" in df and "inseason_as_of" in df:
            by_day[str(df.inseason_as_of.iloc[0])] = ln
    raw = REPO / "data/raw/espn_boxscores"
    tg = pd.read_csv(raw / "team_games_2027.csv.gz")
    pg = pd.read_csv(raw / "player_games_2027.csv.gz")
    tg = tg[tg.regular_season.astype(bool)]
    sched = {t: g.sort_values("game_date")[["game_id", "game_date"]].to_numpy() for t, g in tg.groupby("team")}
    played = set(map(tuple, pg[pg.played.astype(bool) & (pg["min"] > 0)][["player_id", "game_id"]].to_numpy()))
    out = []
    for day, sha in sorted(by_day.items()):
        df = pd.read_csv(io.StringIO(git("show", f"{sha}:{F}")))
        for r in df[(df.status == "out") & (df.games_played > 0) & (df.mpg >= min_mpg)].itertuples():
            nxt = [g for g, d in sched.get(r.team, []) if day <= d <= until]
            hit = next((k for k, g in enumerate(nxt, 1) if (r.player_id, g) in played), None)
            if nxt:
                out.append({"day": day, "player_id": r.player_id, "m": int(max(r.missed_streak, 0)),
                            "t": hit or len(nxt), "back": hit is not None, "follow": len(nxt)})
    return pd.DataFrame(out)


def fit(d: pd.DataFrame) -> np.ndarray:
    """(streak bucket, game bucket) hazards: returns / player-mornings at risk."""
    sb = np.searchsorted(cal.RETURN_STREAKS, d.m.to_numpy(), side="right") - 1
    t, back = d.t.to_numpy(), d.back.to_numpy()
    edges = [*cal.RETURN_GAMES, 10**6]
    h = np.zeros((len(cal.RETURN_STREAKS), len(cal.RETURN_GAMES)))
    for i in range(h.shape[0]):
        for k in range(h.shape[1]):
            lo, hi = edges[k], edges[k + 1]
            risk = np.clip(np.minimum(t[sb == i], hi - 1) - lo + 1, 0, None).sum()
            h[i, k] = ((sb == i) & back & (t >= lo) & (t < hi)).sum() / max(risk, 1)
    return h


def back_by(h: np.ndarray, m: np.ndarray, n: int) -> np.ndarray:
    """P(back by game 1..n) for streaks m."""
    g = np.searchsorted(cal.RETURN_GAMES, np.arange(1, n + 1), side="right") - 1
    return 1 - np.cumprod(1 - h[np.searchsorted(cal.RETURN_STREAKS, m, side="right") - 1][:, g], axis=1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-mpg", type=float, default=15.0)
    ap.add_argument("--split", default="2026-11-15")
    ap.add_argument("--boot", type=int, default=300)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    d = rows(a.min_mpg)
    rng = np.random.default_rng(0)
    groups = [g for _, g in d.groupby("player_id")]
    bs = np.array([fit(pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))])) for _ in range(a.boot)])
    rep = {"rows": len(d), "players": len(groups), "days": [d.day.min(), d.day.max()], "streaks_from": list(cal.RETURN_STREAKS),
           "games_from": list(cal.RETURN_GAMES), "hazard": fit(d).round(3).tolist(), "se": bs.std(axis=0, ddof=1).round(3).tolist()}
    # no look-ahead: training outcomes are censored at the split; test mornings only where all 5 next games are known
    tr = rows(a.min_mpg, until=a.split)
    te = d[(d.day > a.split) & (d.follow >= 5)]
    h = fit(tr)
    S = np.array([*cal_survival(), *([0.0] * 10)])
    oos = {}
    for i, lo in enumerate(cal.RETURN_STREAKS):
        hi = [*cal.RETURN_STREAKS, 10**6][i + 1]
        x = te[(te.m >= lo) & (te.m < hi)]
        if len(x) == 0:
            continue
        mm = x.m.clip(1, 24).to_numpy()
        oos[f"{lo}+"] = {"n": len(x), "players": int(x.player_id.nunique()),
                         "actual": [round(float((x.back & (x.t <= k)).mean()), 3) for k in range(1, 6)],
                         "hazard_model": back_by(h, x.m.to_numpy(), 5).mean(0).round(3).tolist(),
                         "historical_survival": [round(float(np.mean(1 - S[mm + k - 1] / S[mm])), 3) for k in range(1, 6)]}
    rep["out_of_sample"] = {"fit_through": a.split, "share back by game 1..5": oos}
    txt = json.dumps(rep, indent=1)
    print(txt)
    if a.out:
        a.out.write_text(txt + "\n")


def cal_survival() -> tuple[float, ...]:
    from fantasy.inseason.opportunity import ABSENCE_SURVIVAL

    return ABSENCE_SURVIVAL


if __name__ == "__main__":
    main()
