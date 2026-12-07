import copy
import json

from collector.changed import main as changed_main
from collector.changed import meaningful_change

BASE = {
    "updated_at": "2026-12-08T07:00:00+09:00",
    "sources": {"alio": {"ok": True, "raw_count": 40, "count": 40, "error": None,
                         "last_success": "2026-12-08T07:00:00+09:00", "cursor": None}},
    "jobs": [{"id": "alio:1", "title": "t", "first_seen": "2026-12-08"}],
}


def with_time(d, iso):
    d = copy.deepcopy(d)
    d["updated_at"] = iso
    for s in d["sources"].values():
        s["last_success"] = iso
    return d


def test_only_timestamps_changed_is_not_meaningful():
    assert not meaningful_change(BASE, with_time(BASE, "2026-12-09T07:00:00+09:00"))


def test_new_job_is_meaningful():
    new = with_time(BASE, "2026-12-09T07:00:00+09:00")
    new["jobs"].append({"id": "alio:2", "title": "u", "first_seen": "2026-12-09"})
    assert meaningful_change(BASE, new)


def test_status_change_is_meaningful():
    new = copy.deepcopy(BASE)
    new["sources"]["alio"].update(ok=False, error="timeout")
    assert meaningful_change(BASE, new)


def test_cursor_or_raw_count_change_alone_is_not_meaningful():
    new = copy.deepcopy(BASE)
    new["sources"]["alio"].update(cursor="9", raw_count=41)
    assert not meaningful_change(BASE, new)


def test_heartbeat_after_46_hours():
    assert not meaningful_change(BASE, with_time(BASE, "2026-12-10T04:59:00+09:00"))
    assert meaningful_change(BASE, with_time(BASE, "2026-12-10T05:00:00+09:00"))


def test_no_previous_file_is_meaningful():
    assert meaningful_change(None, BASE)


def test_cli_exit_codes(tmp_path):
    old, new = tmp_path / "old.json", tmp_path / "new.json"
    old.write_text(json.dumps(BASE))
    new.write_text(json.dumps(with_time(BASE, "2026-12-09T07:00:00+09:00")))
    assert changed_main([str(old), str(new)]) == 1  # 변화 없음
    new.write_text(json.dumps({**BASE, "jobs": []}))
    assert changed_main([str(old), str(new)]) == 0  # 변화 있음
    assert changed_main([str(tmp_path / "missing.json"), str(new)]) == 0
