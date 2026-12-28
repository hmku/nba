"""`fantasy league standings`: import and check the banked category records. Registered on `sync_cli.app`.
Reads Muse's Yahoo snapshots; nothing here touches Yahoo."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from fantasy.cli_common import emit, fail
from fantasy.league.settings import load_settings
from fantasy.league.standings import (
    ET,
    STANDINGS_PATH,
    StandingsError,
    capture_snapshots,
    import_snapshots,
    load_standings,
    save_standings,
)
from fantasy.league.sync_cli import DEFAULT_STATE, JsonOpt, app


@app.command("standings")
def standings_cmd(
    write: Annotated[bool, typer.Option("--write", help="Save the accepted weeks (default: dry run)")] = False,
    use_rest: Annotated[bool, typer.Option("--rest", help="Read snapshots over HTTPS (cloud sessions)")] = False,
    state: Annotated[Path, typer.Option("--state", help="League state (team names by slot)")] = DEFAULT_STATE,
    path: Annotated[Path, typer.Option("--file", help="Standings file")] = STANDINGS_PATH,
    capture: Annotated[Path | None, typer.Option("--capture", help="Our own browser read (format: standings.capture_snapshots)")] = None,
    as_json: JsonOpt = False,
) -> None:
    """Category W-L-T after each completed week, from Muse's Yahoo standings snapshots (checked: names, totals, every
    matchup balances). `fantasy sim season` starts after the last accepted week."""
    from fantasy.ops import intel
    from fantasy.sim.schedule import LEAGUE_SCHEDULE_PATH, load_schedule_json

    settings = load_settings()
    names = {int(t): str(v["name"]) for t, v in json.loads(state.read_text())["teams"].items()}
    sched = load_schedule_json(LEAGUE_SCHEDULE_PATH)
    before = load_standings(path)
    src = intel.source(use_rest)
    try:
        snaps = src.snapshots("standings", None, 1000, True)
    finally:
        src.close()
    try:
        if capture:
            snaps = [*snaps, *capture_snapshots(json.loads(capture.read_text()), before, names)]
        res = import_snapshots(snaps, names, sched, len(settings.cats), before)
    except StandingsError as e:
        fail(str(e), as_json)
    done = [w.week for w in sched.calendar or [] if w.end < datetime.now(ET).date()]
    last = res.weeks[-1] if res.weeks else None
    if done and (last.week if last else 0) < max(done):
        res.warnings.append(f"week {max(done)} is over but not in the standings yet (Yahoo posts it ~4 AM ET Monday): "
                            "the simulator re-plays the missing week(s)")
    changed = [w.week for w in res.weeks if w.records != next((b.records for b in before if b.week == w.week), None)]
    if write and changed:
        save_standings(res.weeks, path)
    table: list[dict[str, Any]] = []
    if last:
        table = [{"team": t, "name": names[t], "record": "-".join(map(str, last.records[t])), "cat_wins": last.points(t)[0]}
                 for t in sorted(names, key=lambda t: -last.points(t)[0])]
    out = {"ok": True, "through_week": last.week if last else 0, "changed_weeks": changed, "written": bool(write and changed),
           "path": str(path), "table": table, "rejected": res.rejected, "warnings": res.warnings}
    text = [f"standings after week {out['through_week']} ({'saved' if out['written'] else 'not saved'}; changed weeks {changed})"]
    text += [f"  {i:>2}. {r['name'][:30]:<30} {r['record']}" for i, r in enumerate(table, 1)]
    text += [f"rejected {r['observed_at']}: {r['reason']}" for r in res.rejected] + [f"warning: {w}" for w in res.warnings]
    emit(out, as_json, "\n".join(text))
