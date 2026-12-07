from datetime import date

from collector.models import FetchResult, Job, SourceError
from collector.store import merge, prune

T = date(2026, 12, 8)
NOW = "2026-12-08T07:00:00+09:00"


def job(id, src="alio", **kw):
    base = dict(id=id, source=src, kind="job", org="o", title="t", url="u", posted_at="2026-12-01", deadline="2026-12-20")
    base.update(kw)
    return Job(**base)


def test_new_job_gets_first_seen_today():
    out = merge(None, {"alio": FetchResult([job("alio:1")], 1)}, T, NOW)
    assert out["jobs"][0]["first_seen"] == "2026-12-08"
    assert out["updated_at"] == NOW


def test_existing_job_keeps_first_seen():
    old = {"jobs": [job("alio:1", first_seen="2026-12-01").to_dict()]}
    out = merge(old, {"alio": FetchResult([job("alio:1", title="new")], 1)}, T, NOW)
    assert out["jobs"][0]["first_seen"] == "2026-12-01"
    assert out["jobs"][0]["title"] == "new"


def test_it_fields_kept_when_relisted_without_detail():
    old = {"jobs": [job("alio:1", first_seen="2026-12-01", it_fields=["정보기술"]).to_dict()]}
    out = merge(old, {"alio": FetchResult([job("alio:1")], 1)}, T, NOW)
    assert out["jobs"][0]["it_fields"] == ["정보기술"]
    out = merge(old, {"alio": FetchResult([job("alio:1", it_fields=["정보보안"])], 1)}, T, NOW)
    assert out["jobs"][0]["it_fields"] == ["정보보안"]


def test_perks_and_posted_at_carried_over():
    old = {"jobs": [job("jumpit:1", src="jumpit", first_seen="2026-12-01", posted_at="2026-11-30",
                        perks=["4.5일제"], company_tags=["대기업"]).to_dict()]}
    out = merge(old, {"jumpit": FetchResult([job("jumpit:1", src="jumpit", posted_at=None, employees=500)], 1)}, T, NOW)
    j = out["jobs"][0]
    assert (j["perks"], j["company_tags"], j["posted_at"], j["employees"]) == (["4.5일제"], ["대기업"], "2026-11-30", 500)


def test_unseen_old_job_kept():
    old = {"jobs": [job("gojobs:9", src="gojobs", first_seen="2026-12-01").to_dict()]}
    out = merge(old, {"gojobs": FetchResult([], 10)}, T, NOW)
    assert [j["id"] for j in out["jobs"]] == ["gojobs:9"]


def test_failed_source_keeps_old():
    old = {"jobs": [job("alio:1", first_seen="2026-11-30").to_dict()]}
    out = merge(old, {"alio": SourceError("timeout")}, T, NOW)
    assert out["jobs"][0]["first_seen"] == "2026-11-30"
    s = out["sources"]["alio"]
    assert (s["ok"], s["raw_count"], s["count"], s["error"]) == (False, 0, 1, "timeout")


def test_exam_source_all_filtered_is_ok():
    out = merge(None, {"gosi_local": FetchResult([], 10)}, T, NOW)
    s = out["sources"]["gosi_local"]
    assert (s["ok"], s["raw_count"], s["count"], s["error"], s["last_success"]) == (True, 10, 0, None, NOW)


def test_skipped_source_keeps_old_status():
    old_status = {"ok": True, "raw_count": 10, "count": 4, "error": None, "last_success": "2026-12-07T07:30:00+09:00"}
    old = {"jobs": [job("gosi_local:1", src="gosi_local", kind="exam", deadline=None, first_seen="2026-12-07").to_dict()],
           "sources": {"gosi_local": old_status}}
    out = merge(old, {"alio": FetchResult([job("alio:1")], 1)}, T, NOW)
    assert out["sources"]["gosi_local"] == {**old_status, "count": 1}  # 상태는 유지, 건수는 저장 건수
    assert old["sources"]["gosi_local"]["count"] == 4  # 입력을 변경하지 않음
    assert {j["id"] for j in out["jobs"]} == {"gosi_local:1", "alio:1"}


def test_last_success_kept_on_failure():
    old = {"jobs": [], "sources": {"alio": {"ok": True, "raw_count": 5, "count": 5, "error": None, "last_success": "2026-12-07T07:00:00+09:00"}}}
    out = merge(old, {"alio": SourceError("x")}, T, NOW)
    assert out["sources"]["alio"]["last_success"] == "2026-12-07T07:00:00+09:00"


def test_sorted_by_deadline_then_posted():
    out = merge(None, {"alio": FetchResult([job("a", deadline="2026-12-30"), job("b", deadline="2026-12-10"), job("c", deadline=None, posted_at="2026-12-05")], 3)}, T, NOW)
    assert [j["id"] for j in out["jobs"]] == ["c", "b", "a"]


def test_prune_deadline():
    keep = job("a", deadline="2026-11-08")
    drop = job("b", deadline="2026-11-07")
    assert [j.id for j in prune([keep, drop], T)] == ["a"]


def test_prune_null_deadline():
    keep = job("a", deadline=None, posted_at="2026-10-09")
    drop = job("b", deadline=None, posted_at="2026-10-08")
    assert [j.id for j in prune([keep, drop], T)] == ["a"]


def test_prune_null_deadline_and_posted_uses_first_seen():
    keep = job("a", deadline=None, posted_at=None, first_seen="2026-10-09")
    drop = job("b", deadline=None, posted_at=None, first_seen="2026-10-08")
    assert [j.id for j in prune([keep, drop], T)] == ["a"]


def test_count_matches_stored_jobs():
    # 이번에 안 보였지만 유지되는 이전 공고도 포함, 삭제된 공고는 제외 → 화면 목록과 같은 수
    kept = job("gojobs:2", src="gojobs", first_seen="2026-12-01")
    stale = job("gojobs:3", src="gojobs", deadline="2026-10-01", first_seen="2026-09-01")
    old = {"jobs": [kept.to_dict(), stale.to_dict()]}
    out = merge(old, {"gojobs": FetchResult([job("gojobs:1", src="gojobs")], 10)}, T, NOW)
    assert out["sources"]["gojobs"]["count"] == 2


def test_currently_listed_item_is_not_pruned():
    listed = job("gosi_local:1", src="gosi_local", kind="exam", deadline=None, posted_at="2026-08-01")
    gone = job("gosi_local:2", src="gosi_local", kind="exam", deadline=None, posted_at="2026-08-01", first_seen="2026-08-01")
    out = merge({"jobs": [gone.to_dict()]}, {"gosi_local": FetchResult([listed], 10)}, T, NOW)
    assert [j["id"] for j in out["jobs"]] == ["gosi_local:1"]
    assert out["sources"]["gosi_local"]["count"] == 1


def test_other_sources_untouched_by_partial_run():
    # 지방직만 수집하는 실행이 국가직의 (출처에 아직 게시된) 오래된 공고를 지우면 안 된다
    nat = job("gosi_national:1", src="gosi_national", kind="exam", deadline=None, posted_at="2026-01-02", first_seen="2026-12-07")
    old = {"jobs": [nat.to_dict()], "sources": {"gosi_national": {"ok": True, "raw_count": 10, "count": 1, "error": None, "last_success": "x"}}}
    out = merge(old, {"gosi_local": FetchResult([], 10)}, T, NOW)
    assert [j["id"] for j in out["jobs"]] == ["gosi_national:1"]
    assert out["sources"]["gosi_national"]["count"] == 1


def test_failed_source_old_jobs_not_pruned():
    old_job = job("alio:1", deadline="2026-10-01", first_seen="2026-09-01")
    out = merge({"jobs": [old_job.to_dict()]}, {"alio": SourceError("x")}, T, NOW)
    assert [j["id"] for j in out["jobs"]] == ["alio:1"]


def test_cursor_saved_and_kept_on_failure():
    out = merge(None, {"gojobs": FetchResult([], 10, cursor="401367")}, T, NOW)
    assert out["sources"]["gojobs"]["cursor"] == "401367"
    out2 = merge(out, {"gojobs": SourceError("x")}, T, NOW)
    assert out2["sources"]["gojobs"]["cursor"] == "401367"
    out3 = merge(out, {"gojobs": FetchResult([], 10)}, T, NOW)  # cursor 없는 결과는 이전 값 유지
    assert out3["sources"]["gojobs"]["cursor"] == "401367"


def test_rejected_saved_and_removes_stored_jobs():
    old = {"jobs": [job("alio:1", first_seen="2026-12-01").to_dict(), job("alio:2", first_seen="2026-12-01").to_dict()]}
    out = merge(old, {"alio": FetchResult([job("alio:1")], 2, rejected=["alio:2"])}, T, NOW)
    assert [j["id"] for j in out["jobs"]] == ["alio:1"]
    assert out["sources"]["alio"]["rejected"] == ["alio:2"]
    out2 = merge(out, {"alio": SourceError("x")}, T, NOW)
    assert out2["sources"]["alio"]["rejected"] == ["alio:2"]
