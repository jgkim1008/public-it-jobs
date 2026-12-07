import json
from datetime import date

import pytest

from collector.models import SourceError, SourcePrev
from collector.sources import jumpit
from conftest import FIXTURES, read

T = date(2026, 12, 8)
INDEX = {"month": "2026-10", "companies": {"121862|로그프레소": {"name": "로그프레소", "e": 50, "s": 7000, "u": True}}}
ALL = {"jumpit:55775597", "jumpit:55772352", "jumpit:55775083", "jumpit:1"}


@pytest.fixture(autouse=True)
def setup(monkeypatch, tmp_path):
    monkeypatch.setattr("collector.http.DELAY", 0)
    path = tmp_path / "companies.json"
    path.write_text(json.dumps(INDEX, ensure_ascii=False), "utf-8")
    monkeypatch.setattr(jumpit, "COMPANIES_PATH", path)
    return path


def fake_site(calls, broken=()):
    def get(session, url, params=None):
        if "/api/position/" in url:
            pid = url.rsplit("/", 1)[1]
            calls.append(pid)
            if pid in broken:
                raise SourceError("detail timeout")
            return read(f"jumpit_detail_{pid}.json")
        return read("jumpit_list.json")

    return get


def run(monkeypatch, R, prev=None, broken=()):
    calls = []
    monkeypatch.setattr(jumpit, "get_html", fake_site(calls, broken))
    res = jumpit.fetch(None, R, T, prev)
    return res, {j.id: j for j in res.jobs}, calls


def test_parse_list_fields():
    jobs = {j.id: j for j in jumpit.parse_list(read("jumpit_list.json"))}
    j = jobs["jumpit:55775597"]
    assert (j.source, j.kind, j.org) == ("jumpit", "job", "로그프레소")
    assert j.url == "https://jumpit.saramin.co.kr/position/55775597"
    assert j.deadline == "2027-01-05" and j.job == "빅데이터 엔지니어"
    assert j.career == "경력 5~20년" and j.region == "서울 마포구"
    assert jobs["jumpit:1"].deadline is None  # 상시


def test_pass_by_pension(monkeypatch, R):
    res, jobs, _ = run(monkeypatch, R)
    j = jobs["jumpit:55775597"]
    assert (j.employees, j.avg_salary, j.perks) == (50, 7000, [])
    assert j.posted_at == "2026-12-07"
    assert res.cursor == "2026-10" and res.raw_count == 4


def test_pass_by_tag(monkeypatch, R):
    _, jobs, _ = run(monkeypatch, R)
    j = jobs["jumpit:55772352"]
    assert j.employees is None and j.company_tags == ["평균연봉 6,000 이상"]


def test_pass_by_perk_text(monkeypatch, R):
    _, jobs, _ = run(monkeypatch, R)
    assert jobs["jumpit:1"].perks == ["4.5일제"]


def test_reject_small_company(monkeypatch, R):
    res, jobs, _ = run(monkeypatch, R)
    assert "jumpit:55775083" not in jobs and res.rejected == ["jumpit:55775083"]


def test_known_not_refetched(monkeypatch, R):
    prev = SourcePrev(cursor="2026-10", known_ids=frozenset(ALL - {"jumpit:55775083"}), rejected=frozenset({"jumpit:55775083"}))
    res, jobs, calls = run(monkeypatch, R, prev)
    assert calls == []
    assert set(jobs) == ALL - {"jumpit:55775083"} and res.rejected == ["jumpit:55775083"]
    assert jobs["jumpit:55775597"].employees == 50  # 색인 정보는 목록만으로 다시 채운다
    assert jobs["jumpit:1"].perks is None  # 상세에서 얻는 값은 저장분에서 이어받는다(store.merge)


def test_month_change_rejudges(monkeypatch, R):
    prev = SourcePrev(cursor="2026-09", known_ids=frozenset(ALL - {"jumpit:55775083"}), rejected=frozenset({"jumpit:55775083"}))
    _, _, calls = run(monkeypatch, R, prev)
    assert len(calls) == 4


def test_detail_failure_undecided(monkeypatch, R):
    res, jobs, _ = run(monkeypatch, R, broken={"55775083", "1"})
    assert "jumpit:1" not in jobs and "jumpit:55775083" not in res.rejected


def test_missing_index_is_source_error(monkeypatch, R, setup):
    setup.unlink()
    with pytest.raises(SourceError, match="회사 색인"):
        run(monkeypatch, R)
