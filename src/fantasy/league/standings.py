"""Banked league standings: cumulative category W-L-T per team after each completed fantasy week.

File `data/manual/league_standings_2026-27.json` (team ids = draft slots, like the league state file):
    {"source": "...", "weeks": [{"week": 7, "observed_at": "...", "source": "muse snapshot <id>",
                                 "records": {"1": [40, 23, 0], ...}}, ...]}
The season simulator starts after the last week in this file (season-sim-0.10.0, T-018).

Source: Yahoo's standings page as posted by Meta Muse (`league_snapshots` kind "standings"). Muse's reads are UNTRUSTED and
some were wrong (2026-11-04, 11-09 12:41, 11-30 02:12 UTC: invented names or totals), so a snapshot is only accepted when
1. its team names are exactly the league's 12 teams, every team has the same number of decided categories = 9 x week,
   and league wins = league losses with an even number of ties;
2. the week it implies had ended when the page was read; and
3. every scheduled matchup of the week balances: team A's gain in (W, L, T) is team B's gain in (L, W, T).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from fantasy.data.provenance import MANUAL_DIR

if TYPE_CHECKING:
    from fantasy.sim.schedule import MatchupSchedule

STANDINGS_PATH = MANUAL_DIR / "league_standings_2026-27.json"
ET = ZoneInfo("America/New_York")
Record = tuple[int, int, int]  # category wins, losses, ties


class StandingsError(ValueError):
    pass


@dataclass
class WeekStandings:
    week: int  # last completed fantasy week included
    records: dict[int, Record]
    observed_at: str | None = None
    source: str | None = None

    def points(self, team: int) -> tuple[float, float]:
        """(category wins, losses) with a tie worth half to each side, as the simulator and Yahoo rank them."""
        w, lo, t = self.records[team]
        return w + 0.5 * t, lo + 0.5 * t

    def to_json(self) -> dict[str, Any]:
        return {"week": self.week, "observed_at": self.observed_at, "source": self.source,
                "records": {str(t): list(r) for t, r in sorted(self.records.items())}}


@dataclass
class ImportResult:
    weeks: list[WeekStandings]
    rejected: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _norm(name: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def parse_record(text: object) -> Record:
    m = re.fullmatch(r"\s*(\d+)-(\d+)(?:-(\d+))?\s*", str(text))
    if not m:
        raise StandingsError(f"not a W-L-T record: {text!r}")
    return int(m[1]), int(m[2]), int(m[3] or 0)


def check_totals(records: dict[int, Record], num_cats: int) -> int:
    """Number of weeks the records imply; StandingsError when they cannot be a complete league table."""
    played = {sum(r) for r in records.values()}
    if len(played) != 1:
        raise StandingsError(f"teams have different numbers of decided categories: {sorted(played)}")
    n = played.pop()
    if n == 0 or n % num_cats:
        raise StandingsError(f"{n} decided categories per team is not a positive multiple of {num_cats}")
    w, lo, t = (sum(r[k] for r in records.values()) for k in range(3))
    if w != lo or t % 2:
        raise StandingsError(f"league totals do not balance: {w} wins, {lo} losses, {t} ties")
    return n // num_cats


def check_week(cur: WeekStandings, prev: WeekStandings | None, schedule: MatchupSchedule) -> None:
    """Every matchup of `cur.week` balances given the standings after the week before (zeros before week 1)."""
    if (prev.week if prev else 0) != cur.week - 1:
        raise StandingsError(f"no accepted standings after week {cur.week - 1} to check week {cur.week} against")
    zero: Record = (0, 0, 0)
    gain = {t: tuple(a - b for a, b in zip(r, prev.records[t] if prev else zero, strict=True))
            for t, r in cur.records.items()}
    seen: set[int] = set()
    for a, b in schedule.weeks.get(cur.week, []):
        (wa, la, ta), (wb, lb, tb) = gain[a], gain[b]
        seen |= {a, b}
        if min(wa, la, ta) < 0 or (wa, la, ta) != (lb, wb, tb):
            raise StandingsError(f"week {cur.week} matchup {a} v {b} does not balance: {gain[a]} v {gain[b]}")
    if seen != set(cur.records):
        raise StandingsError(f"week {cur.week}: the schedule has no matchup for teams {sorted(set(cur.records) - seen)}")


def capture_snapshots(raw: dict[str, Any], existing: Iterable[WeekStandings], names: dict[int, str]) -> list[dict[str, Any]]:
    """Our own browser read -> snapshot dicts for `import_snapshots`, one per week after the last stored one.

    raw = {"captured_at": ISO, "standings": {team: "W-L-T"}, "results": {"8": [[team, wins, wins, team], ...], ...}}.
    Yahoo shows only the current cumulative records, so missed weeks are rebuilt from their final matchup scores
    (ties = 9 - wins) and the result must reproduce the page's cumulative records exactly."""
    ids = {_norm(n): t for t, n in names.items()}
    stored = sorted(existing, key=lambda w: w.week)
    total = {t: (0, 0, 0) for t in names} if not stored else dict(stored[-1].records)
    out: list[dict[str, Any]] = []
    try:
        shown = {ids[_norm(n)]: parse_record(r) for n, r in raw["standings"].items()}
        for wk in sorted(raw["results"], key=int):
            if stored and int(wk) <= stored[-1].week:
                continue
            for a, wa, wb, b in raw["results"][wk]:
                for t, w, lo in ((ids[_norm(a)], wa, wb), (ids[_norm(b)], wb, wa)):
                    old = total[t]
                    total[t] = (old[0] + w, old[1] + lo, old[2] + 9 - w - lo)
            out.append({"snapshot_id": f"capture w{wk}", "observed_at": raw["captured_at"],
                        "source": f"browser capture {raw['captured_at']}",
                        "payload": {"teams": [{"team_name": names[t], "record": "-".join(map(str, r))}
                                              for t, r in total.items()]}})
    except KeyError as e:
        raise StandingsError(f"capture: unknown team or missing field {e}") from e
    if total != shown:
        raise StandingsError(f"capture: stored weeks + results do not give the standings shown: "
                             f"{ {t: (total[t], shown.get(t)) for t in total if total[t] != shown.get(t)} }")
    return out


def from_snapshot(snap: dict[str, Any], names: dict[int, str], num_cats: int) -> WeekStandings:
    """A Muse `standings` snapshot -> WeekStandings (checks 1 of the module docstring)."""
    ids = {_norm(n): t for t, n in names.items()}
    records: dict[int, Record] = {}
    for row in (snap.get("payload") or {}).get("teams") or []:
        t = ids.get(_norm(row.get("team_name")))
        if t is None:
            raise StandingsError(f"unknown team {row.get('team_name')!r}")
        if t in records:
            raise StandingsError(f"team {row.get('team_name')!r} listed twice")
        records[t] = parse_record(row.get("record"))
    if set(records) != set(names):
        raise StandingsError(f"missing teams {sorted(set(names) - set(records))}")
    return WeekStandings(week=check_totals(records, num_cats), records=records, observed_at=str(snap.get("observed_at")),
                         source=str(snap.get("source") or f"muse snapshot {snap.get('snapshot_id')}"))


def import_snapshots(snaps: Iterable[dict[str, Any]], names: dict[int, str], schedule: MatchupSchedule, num_cats: int,
                     existing: Iterable[WeekStandings] = ()) -> ImportResult:
    """Accept, per completed week in order, the newest snapshot that passes every check. An accepted week replaces the
    stored one (Yahoo stat corrections); stored weeks without a better snapshot are kept."""
    ends = {w.week: w.end for w in schedule.calendar or []}
    res = ImportResult(weeks=[])
    by_week: dict[int, list[WeekStandings]] = {w.week: [w] for w in existing}
    for s in sorted(snaps, key=lambda s: str(s.get("observed_at"))):
        try:
            ws = from_snapshot(s, names, num_cats)
            seen = datetime.fromisoformat(str(s["observed_at"]).replace("Z", "+00:00"))
            if ws.week not in ends:
                raise StandingsError(f"implies week {ws.week}, which is not in the schedule")
            if seen.astimezone(ET).date() <= ends[ws.week]:
                raise StandingsError(f"implies week {ws.week} is complete, but it ends {ends[ws.week]}")
            by_week.setdefault(ws.week, []).append(ws)
        except (StandingsError, KeyError, ValueError) as e:
            res.rejected.append({"snapshot_id": s.get("snapshot_id"), "observed_at": s.get("observed_at"), "reason": str(e)})
    prev: WeekStandings | None = None
    for k in range(1, max(by_week, default=0) + 1):
        ok = None
        for ws in reversed(by_week.get(k, [])):  # newest first; the stored week last
            try:
                check_week(ws, prev, schedule)
                ok = ws
                break
            except StandingsError as e:
                res.rejected.append({"snapshot_id": ws.source, "observed_at": ws.observed_at, "reason": str(e)})
        if ok is None:
            res.warnings.append(f"no valid standings after week {k}; later weeks cannot be checked and are not used")
            break
        res.weeks.append(ok)
        prev = ok
    return res


def load_standings(path: Path | None = None) -> list[WeekStandings]:
    """Stored weeks in order ([] without a file)."""
    path = path or STANDINGS_PATH
    if not path.exists():
        return []
    raw = json.loads(path.read_text())
    out = [WeekStandings(week=int(w["week"]), records={int(t): (int(r[0]), int(r[1]), int(r[2]))
                                                       for t, r in w["records"].items()},
                         observed_at=w.get("observed_at"), source=w.get("source")) for w in raw["weeks"]]
    return sorted(out, key=lambda w: w.week)


def save_standings(weeks: list[WeekStandings], path: Path | None = None) -> Path:
    path = path or STANDINGS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"source": "Yahoo standings page (Muse snapshots or our browser capture); checked by fantasy.league.standings",
                                "weeks": [w.to_json() for w in weeks]}, indent=1) + "\n")
    return path
