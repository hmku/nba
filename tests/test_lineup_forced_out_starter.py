"""An Out player may fill a starting slot when the roster leaves no legal alternative (2026-12-21, Yeet)."""

from __future__ import annotations

import numpy as np

from fantasy.lineup.optimize import DaySlots, solve_day

SLOTS = DaySlots(starting=("PG", "SG", "G", "SF", "PF", "F", "C", "C", "Util", "Util"))


def _roster():
    # 13 active players (one healthy C, two Out C) + 3 Out players in IL = 16 = every column filled
    pos = [["PG"], ["PG", "SG"], ["PG"], ["SF", "PF"], ["SF", "PF"], ["PF", "C"], ["C"], ["PF", "C"],
           ["PG", "SG"], ["PG", "SG", "SF"], ["PG", "SG"], ["SF", "PF"], ["PG"], ["PF", "C"], ["C"], ["PF", "C"]]
    startable = [True] * 16
    startable[5] = startable[6] = False  # Jalen Smith O, Sharpe O
    for i in (13, 14, 15):
        startable[i] = False
    il_ok = [False] * 13 + [True] * 3
    il_ok[5] = il_ok[6] = True
    values = np.array([5.0] * 16)
    return pos, values, startable, il_ok


def test_out_player_fills_a_slot_nobody_else_can():
    pos, values, startable, il_ok = _roster()
    lab = solve_day(pos, values, startable, il_ok, SLOTS)
    assert sorted(lab) == sorted(SLOTS.columns)
    # exactly one Out player occupies a starting slot (a C slot), and every healthy player starts or is benched
    # only because the 10 starting slots are full
    started_out = [i for i in (5, 6, 13, 14, 15) if lab[i] not in ("BN", "IL")]
    assert len(started_out) == 1 and lab[started_out[0]] == "C"


def test_out_player_prefers_bench_when_possible():
    pos, values, startable, il_ok = _roster()
    pos[0] = ["C"]  # a second healthy C: now nobody Out needs a starting slot
    lab = solve_day(pos, values, startable, il_ok, SLOTS)
    assert all(lab[i] in ("BN", "IL") for i in (5, 6, 13, 14, 15))
