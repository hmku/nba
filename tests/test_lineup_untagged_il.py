"""An untagged player in IL whom the projections list as out is planned as O (G League rehab, 2026-12-14)."""

from __future__ import annotations

import pandas as pd

from fantasy.lineup.players import roster_from_records


def _status(slot: str, tag: str | None, proj_status: str):
    proj = pd.DataFrame([{"player_id": "p", "name": "P", "positions": ["SF"], "team": "TOR", "status": proj_status,
                          "gp": 20.0}]).set_index("player_id", drop=False)
    rec = {"player_id": "p", "name": "P", "positions": "SF", "team": "TOR", "slot": slot, "status": tag}
    players, warnings = roster_from_records([rec], proj)
    return players[0], warnings


def test_untagged_il_player_listed_out_stays_out():
    p, w = _status("IL", None, "out")
    assert p.status == "O" and p.il_eligible and any("no Yahoo tag" in x for x in w)


def test_other_cases_keep_the_yahoo_tag():
    assert _status("IL", None, "healthy")[0].status is None  # cleared: he needs an active spot
    assert _status("BN", None, "out")[0].status is None  # only IL players
    assert _status("IL", "Q", "out")[0].status == "Q"
