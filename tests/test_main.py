import json
from datetime import date
from pathlib import Path

from collector.main import parse_args, run
from collector.models import FetchResult, Job, SourceError
from collector.rules import fingerprint, load_rules

T = date(2026, 12, 8)
RULES = Path(__file__).resolve().parent.parent / "config" / "rules.yml"


def job(id, **kw):
    return Job(id=id, source=id.split(":")[0], kind="job", org="o", title="t", url="u", posted_at="2026-12-01", deadline="2026-12-20", **kw)


def boom(*a):
    raise SourceError("x")


def test_run_all_fail_returns_1(tmp_path):
    code = run(tmp_path / "jobs.json", RULES, T, sources={"alio": boom, "gojobs": boom})
    assert code == 1
    assert json.loads((tmp_path / "jobs.json").read_text())["sources"]["alio"]["ok"] is False


def test_run_partial_fail_keeps_other_sources(tmp_path):
    def broken(*a):
        raise RuntimeError("파서 깨짐")

    good = lambda *a: FetchResult([job("alio:1")], 1)
    assert run(tmp_path / "jobs.json", RULES, T, sources={"alio": good, "gojobs": broken}) == 3
    data = json.loads((tmp_path / "jobs.json").read_text("utf-8"))
    assert data["sources"]["gojobs"]["error"] == "RuntimeError: 파서 깨짐"


def test_run_only_and_skip(tmp_path):
    called = []

    def mk(name):
        def f(*a):
            called.append(name)
            return FetchResult([job(f"{name}:1")], 1)
        return f

    srcs = {n: mk(n) for n in ["alio", "gojobs", "gosi_local"]}
    run(tmp_path / "j.json", RULES, T, sources=srcs, skip=["gosi_local"])
    assert called == ["alio", "gojobs"]
    called.clear()
    run(tmp_path / "j.json", RULES, T, sources=srcs, only=["gosi_local"])
    assert called == ["gosi_local"]
    data = json.loads((tmp_path / "j.json").read_text())
    assert {j["id"] for j in data["jobs"]} == {"alio:1", "gojobs:1", "gosi_local:1"}


def test_run_only_failure_counts_only_run_sources(tmp_path):
    good = lambda *a: FetchResult([job("alio:1")], 1)
    assert run(tmp_path / "j.json", RULES, T, sources={"alio": good, "gosi_local": boom}, only=["gosi_local"]) == 1


def test_parse_args():
    a = parse_args(["--skip", "gosi_local", "--skip", "gojobs"])
    assert a.skip == ["gosi_local", "gojobs"] and a.only is None


def test_run_passes_previous_cursor(tmp_path):
    seen = []

    def src(session, rules, today, prev=None):
        seen.append(prev.cursor)
        return FetchResult([], 1, cursor="77")

    p = tmp_path / "j.json"
    run(p, RULES, T, sources={"gojobs": src})
    run(p, RULES, T, sources={"gojobs": src})
    assert seen == [None, "77"]


def test_run_passes_known_and_rejected_ids(tmp_path):
    got = []

    def src(session, rules, today, prev=None):
        got.append(prev)
        return FetchResult([job("alio:1", it_fields=[])], 3, rejected=["alio:2"])

    p = tmp_path / "j.json"
    run(p, RULES, T, sources={"alio": src})
    run(p, RULES, T, sources={"alio": src})
    assert got[1].known_ids == {"alio:1"} and got[1].rejected == {"alio:2"}


def test_job_without_it_fields_is_checked_again(tmp_path):
    # IT 분야 표시 이전에 저장된 공고는 상세를 한 번 더 열어 분야를 채운다
    p = tmp_path / "j.json"
    p.write_text(json.dumps({"jobs": [job("alio:1").to_dict()], "sources": {"alio": {"ok": True, "rejected": []}}}))
    got = []

    def src(session, rules, today, prev=None):
        got.append(prev)
        return FetchResult([], 1, rejected=[])

    run(p, RULES, T, sources={"alio": src})
    assert got[0].known_ids == frozenset()


def test_known_ids_ignored_until_detail_check_has_run(tmp_path):
    # 예전 방식으로 저장된 공고(상태에 rejected 기록 없음)는 다시 확인해야 한다
    p = tmp_path / "j.json"
    p.write_text(json.dumps({"jobs": [job("alio:1").to_dict()], "sources": {"alio": {"ok": True, "last_success": "x"}}}))
    got = []

    def src(session, rules, today, prev=None):
        got.append(prev)
        return FetchResult([], 1, rejected=["alio:1"])

    run(p, RULES, T, sources={"alio": src})
    assert got[0].known_ids == frozenset()


def test_jumpit_job_with_perks_is_known(tmp_path):
    # 점핏은 상세 확인 표시가 perks(빈 목록 포함)다
    p = tmp_path / "j.json"
    jobs = [job("jumpit:1", perks=[]).to_dict(), job("jumpit:2").to_dict()]
    p.write_text(json.dumps({"jobs": jobs, "sources": {"jumpit": {"ok": True, "rejected": [], "cursor": "2026-10", "rules": fingerprint(load_rules(RULES), "jumpit")}}}))
    got = []

    def src(session, rules, today, prev=None):
        got.append(prev)
        return FetchResult([], 1, cursor="2026-10", rejected=[])

    run(p, RULES, T, sources={"jumpit": src})
    assert got[0].known_ids == {"jumpit:1"} and got[0].cursor == "2026-10"
