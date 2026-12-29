"""The newest roster capture is chosen by captured_at (the UTC night file sorts after the morning file by name)."""

import json

from fantasy.lineup.cli import newest_capture


def _write(d, name, captured_at):
    (d / f"league_rosters_{name}.json").write_text(json.dumps({"captured_at": captured_at}))


def test_morning_capture_beats_last_nights_utc_file(tmp_path):
    assert newest_capture(tmp_path) is None
    _write(tmp_path, "2026-12-28", "2026-12-28T12:12:00Z")
    _write(tmp_path, "2026-12-29T0156Z", "2026-12-29T01:56:00Z")
    _write(tmp_path, "2026-12-29", "2026-12-29T12:13:00Z")
    assert newest_capture(tmp_path).name == "league_rosters_2026-12-29.json"
    _write(tmp_path, "2026-12-29T2331Z", "2026-12-29T23:31:00Z")
    assert newest_capture(tmp_path).name == "league_rosters_2026-12-29T2331Z.json"
