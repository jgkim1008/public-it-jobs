"""2026-12-24 점검에서 찾은 문제들의 회귀 테스트."""
import json
import os
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from collector.changed import meaningful_change
from collector.main import PARTIAL_FAILURE, run
from collector.models import FetchResult, Job, SourceError, SourcePrev
from collector.rules import is_exam_notice, is_it
from collector.sources import alio, gojobs, gosi_local, gosi_national, jumpit
from collector.store import merge, prune
from conftest import ROOT, read

T = date(2026, 12, 24)
NOW = "2026-12-24T15:00:00+09:00"
RULES = ROOT / "config" / "rules.yml"


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr("collector.http.DELAY", 0)


def mk(id, **kw):
    base = dict(source=id.split(":")[0], kind="job", org="o", title="전산직 채용", url="u", posted_at="2026-12-20", deadline="2026-12-30")
    return Job(id=id, **{**base, **kw})


# --- 규칙 ---

def test_yearly_exam_schedule_is_exam_notice(R):
    assert is_exam_notice("2027년도 서울특별시 지방공무원 신규임용 시험일정 등 공고", R)


def test_hunting_license_exam_is_not_exam_notice(R):
    assert not is_exam_notice("2026년도 울산광역시 수렵면허시험 시행계획 공고", R)


@pytest.mark.parametrize("title", [
    "한국방송통신대학교 국립대학육성사업 사업단계약직(심리상담) 신규채용 공고",
    "경인지방데이터청 한시임기제 운전9호 모집 공고",
    "2026년 4분기 3차 한국개발연구원(KDI) 위촉직원 채용 공고(연구직 및 전문직)",
    "전남대학교 생체재료개발센터 직원 채용 공고",
    "대구경북경제자유구역청 개발지원본부장(개방형직위) 공개모집 공고",
    "경기지방고용노동청 공무직근로자(미화원, 보안실무관, 통계조사관) 채용 공고",
])
def test_org_names_are_not_it(R, title):
    assert not is_it(title, R)


def test_it_jobs_at_those_orgs_still_match(R):
    assert is_it("한국방송통신대학교 전산직 채용 공고", R)
    assert is_it("소프트웨어개발센터 직원 채용", R)
    assert is_it("동북지방데이터청 빅데이터 분석 인력 채용", R)


# --- 나라일터: 놓침 방지 ---

def gojobs_pages(monkeypatch, pages):
    """pages(쪽 번호) → 그 쪽의 공고 목록"""
    calls = []
    monkeypatch.setattr(gojobs, "get_html", lambda s, u, params=None: params["pageIndex"])
    monkeypatch.setattr(gojobs, "parse_list", lambda p: calls.append(p) or pages(p))
    return calls


def ten(top, page, posted="2026-12-23"):
    return [mk(f"gojobs:{top - (page - 1) * 10 - i}", posted_at=posted) for i in range(10)]


def test_gojobs_reads_back_to_previous_cursor_after_long_gap(monkeypatch, R):
    gojobs_pages(monkeypatch, lambda p: ten(2000, p))
    res = gojobs.fetch(None, R, T, SourcePrev(cursor="1200"))
    assert {f"gojobs:{n}" for n in range(1201, 2001)} <= {j.id for j in res.jobs}
    assert res.cursor == "2000"


def test_gojobs_empty_middle_page_is_failure(monkeypatch, R):
    gojobs_pages(monkeypatch, lambda p: ten(2000, p) if p < 3 else [])
    with pytest.raises(SourceError):
        gojobs.fetch(None, R, T, SourcePrev(cursor="1200"))


def test_gojobs_page_limit_keeps_previous_cursor(monkeypatch, R):
    monkeypatch.setattr(gojobs, "MAX_PAGES", 3)
    gojobs_pages(monkeypatch, lambda p: ten(2000, p))
    res = gojobs.fetch(None, R, T, SourcePrev(cursor="1200"))
    assert len(res.jobs) == 30 and res.cursor is None  # None → 저장분의 이전 cursor 유지


# --- 시험 공고: 여러 쪽 + 긴 보관 ---

def exam(src, n, posted):
    return mk(f"{src}:{n}", kind="exam", deadline=None, posted_at=posted, title=f"{n} 임용시험 계획 공고")


def test_local_reads_pages_until_old(monkeypatch, R):
    pages = {1: [exam("gosi_local", 1, "2026-12-22")], 2: [exam("gosi_local", 2, "2026-12-01")],
             3: [exam("gosi_local", 3, "2026-08-01")], 4: [exam("gosi_local", 4, "2026-07-01")]}
    calls = []
    monkeypatch.setattr(gosi_local, "pass_gate", lambda s: None)
    monkeypatch.setattr(gosi_local, "get_html", lambda s, u, params=None: params["pageNo"])
    monkeypatch.setattr(gosi_local, "parse_list", lambda p: calls.append(p) or pages[p])
    res = gosi_local.fetch(None, R, T)
    assert calls == [1, 2, 3]
    assert [j.id for j in res.jobs] == ["gosi_local:1", "gosi_local:2"]  # 2쪽부터는 오래된 공고를 새로 들이지 않는다


def test_national_pinned_notice_does_not_prevent_stopping(monkeypatch, R):
    pin = exam("gosi_national", 99, "2026-12-20")  # 고정 공고는 모든 쪽에 나온다
    pages = {1: [pin, exam("gosi_national", 5, "2026-12-10")], 2: [pin, exam("gosi_national", 4, "2026-08-01")]}
    calls = []
    monkeypatch.setattr(gosi_national, "get_html", lambda s, u: 1)
    monkeypatch.setattr(gosi_national, "post_html", lambda s, u, data: data["hdn_curr_page"])
    monkeypatch.setattr(gosi_national, "parse_list", lambda p: calls.append(p) or pages[p])
    res = gosi_national.fetch(None, R, T)
    assert calls == [1, 2]
    assert [j.id for j in res.jobs] == ["gosi_national:99", "gosi_national:5"]


def test_exam_notice_kept_180_days():
    keep = exam("gosi_national", 1, (T - timedelta(days=180)).isoformat())
    drop = exam("gosi_national", 2, (T - timedelta(days=181)).isoformat())
    assert [j.id for j in prune([keep, drop], T)] == ["gosi_national:1"]


# --- 점핏: 내려간 공고 ---

def test_unlisted_open_job_removed_when_list_complete():
    old = {"jobs": [mk("jumpit:1").to_dict(), mk("jumpit:2").to_dict(), mk("jumpit:3", deadline="2026-12-20").to_dict()]}
    out = merge(old, {"jumpit": FetchResult([mk("jumpit:1")], 1, listed=["jumpit:1"])}, T, NOW)
    assert {j["id"] for j in out["jobs"]} == {"jumpit:1", "jumpit:3"}  # 마감일이 지난 공고는 기존 보관 규칙대로


def test_listed_but_undecided_job_is_kept():
    old = {"jobs": [mk("jumpit:2").to_dict()]}
    out = merge(old, {"jumpit": FetchResult([], 1, listed=["jumpit:2"])}, T, NOW)
    assert [j["id"] for j in out["jobs"]] == ["jumpit:2"]


@pytest.fixture
def jumpit_site(monkeypatch, tmp_path):
    index = tmp_path / "companies.json"
    index.write_text(json.dumps({"month": "2026-10", "companies": {}}))
    monkeypatch.setattr(jumpit, "COMPANIES_PATH", index)

    def install(total, detail=None):
        body = json.loads(read("jumpit_list.json"))
        body["result"]["totalCount"] = total

        def get(s, url, params=None):
            if "/api/position/" not in url:
                return json.dumps(body)
            if detail:
                raise detail
            return read(f"jumpit_detail_{url.rsplit('/', 1)[1]}.json")

        monkeypatch.setattr(jumpit, "get_html", get)
    return install


def test_jumpit_reports_listed_only_when_complete(jumpit_site, R):
    jumpit_site(total=4)
    assert len(jumpit.fetch(None, R, T).listed) == 4
    jumpit_site(total=5)
    assert jumpit.fetch(None, R, T).listed is None


# --- 상세 페이지 장애 ---

def test_jumpit_all_details_failing_is_source_failure(jumpit_site, R):
    jumpit_site(total=4, detail=SourceError("503"))
    with pytest.raises(SourceError, match="상세"):
        jumpit.fetch(None, R, T)


def alio_site(monkeypatch, detail):
    pages = iter([read("alio_list.html"), "<html></html>"])
    monkeypatch.setattr(alio, "get_html", lambda s, url, params=None: detail(url) if "recruitview" in url else next(pages))


def test_alio_blank_detail_pages_are_source_failure(monkeypatch, R):
    alio_site(monkeypatch, lambda url: "<html>점검 중</html>")
    with pytest.raises(SourceError, match="상세"):
        alio.fetch(None, R, T)


def test_alio_single_blank_detail_is_undecided(monkeypatch, R):
    alio_site(monkeypatch, lambda url: "<html>점검 중</html>" if "307820" in url else read("alio_detail_307388.html"))
    res = alio.fetch(None, R, T)
    assert "alio:307820" not in res.rejected and len(res.rejected) == 9


# --- 규칙 변경 반영 ---

def rules_with(tmp_path, old, new):
    text = RULES.read_text("utf-8")
    assert old in text
    p = tmp_path / "rules2.yml"
    p.write_text(text.replace(old, new), "utf-8")
    return p


def test_rule_change_clears_previous_decisions(tmp_path):
    got = []

    def src(session, rules, today, prev=None):
        got.append(prev)
        return FetchResult([mk("alio:1", it_fields=[])], 2, cursor="7", rejected=["alio:2"])

    data = tmp_path / "j.json"
    changed = rules_with(tmp_path, "alio_keywords: [", "alio_keywords: [통신, ")
    for r in (RULES, RULES, changed):
        run(data, r, T, sources={"alio": src})
    assert got[1].rejected == {"alio:2"} and got[1].cursor == "7"
    assert got[2] == SourcePrev()


def test_unrelated_rule_change_keeps_decisions(tmp_path):
    got = []

    def src(session, rules, today, prev=None):
        got.append(prev)
        return FetchResult([], 1, cursor="2026-10", rejected=["jumpit:2"])

    data = tmp_path / "j.json"
    run(data, RULES, T, sources={"jumpit": src})
    run(data, rules_with(tmp_path, "alio_keywords: [", "alio_keywords: [통신, "), T, sources={"jumpit": src})
    assert got[1].cursor == "2026-10"


def test_failed_run_does_not_mark_new_rules_applied(tmp_path):
    got = []

    def src(session, rules, today, prev=None):
        got.append(prev)
        if len(got) == 2:
            raise SourceError("x")
        return FetchResult([], 1, rejected=["alio:2"])

    data = tmp_path / "j.json"
    changed = rules_with(tmp_path, "alio_keywords: [", "alio_keywords: [통신, ")
    for r in (RULES, changed, changed):
        run(data, r, T, sources={"alio": src})
    assert got[2] == SourcePrev()


def test_stored_title_judged_jobs_are_refiltered(tmp_path):
    data = tmp_path / "j.json"
    bad = mk("gojobs:1", title="한국방송통신대학교 학사관리직(사무) 채용 시험 공고")
    data.write_text(json.dumps({"jobs": [bad.to_dict(), mk("gojobs:2").to_dict()], "sources": {}}))
    run(data, RULES, T, sources={"gojobs": lambda *a: FetchResult([], 1)})
    assert [j["id"] for j in json.loads(data.read_text())["jobs"]] == ["gojobs:2"]


def test_rules_mark_alone_is_worth_committing():
    s = {"ok": True, "error": None, "count": 0, "last_success": NOW}
    assert meaningful_change({"jobs": [], "sources": {"a": {**s, "rules": "x"}}}, {"jobs": [], "sources": {"a": {**s, "rules": "y"}}})


# --- 일부 실패 재시도 ---

def test_partial_failure_has_its_own_exit_code(tmp_path):
    def boom(*a):
        raise SourceError("503")
    code = run(tmp_path / "j.json", RULES, T, sources={"alio": boom, "gojobs": lambda *a: FetchResult([], 1)})
    assert code == PARTIAL_FAILURE == 3


@pytest.fixture
def daily(tmp_path):
    """local_daily.sh를 가짜 수집·gh·시계(15시)로 실행한다."""
    scripts, bin_ = tmp_path / "scripts", tmp_path / "bin"
    scripts.mkdir(), bin_.mkdir()
    log = tmp_path / "log"

    def script(p, body):
        p.write_text(f"#!/bin/bash\n{body}\n")
        p.chmod(0o755)

    script(scripts / "local_daily.sh", "")
    (scripts / "local_daily.sh").write_text((ROOT / "scripts/local_daily.sh").read_text("utf-8"), "utf-8")
    script(scripts / "collect_and_push.sh", f'echo collect >> "{log}"; exit "$STUB_CODE"')
    script(bin_ / "gh", f'echo gh >> "{log}"')
    script(bin_ / "date", 'case "$1" in +%F) echo 2026-12-24;; +%H) echo 15;; esac')

    def go(code):
        log.write_text("")
        env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "STUB_CODE": str(code), "PUBLIC_IT_JOBS_DONE": str(tmp_path / "state/done")}
        env.pop("FORCE", None)
        r = subprocess.run(["bash", str(scripts / "local_daily.sh"), "python"], env=env, capture_output=True, text=True)
        return r.returncode, log.read_text().split()
    return go


def test_daily_partial_failure_retries_but_requests_jumpit_once(daily):
    assert daily(3) == (3, ["collect", "gh"])
    assert daily(3) == (3, ["collect"])
    assert daily(0) == (0, ["collect"])
    assert daily(0) == (0, [])


def test_daily_total_failure_retries(daily):
    assert daily(1) == (1, ["collect"])
    assert daily(0) == (0, ["collect", "gh"])
