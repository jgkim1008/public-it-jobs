from datetime import date

import pytest

from collector.models import SourceError, SourcePrev
from collector.sources import alio
from conftest import read

DETAIL = {"307820": "alio_detail_307820.html", "307842": "alio_detail_307842.html", "307847": "alio_detail_307388.html"}


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr("collector.http.DELAY", 0)


def fake_site(calls, broken=()):
    pages = iter([read("alio_list.html"), "<html></html>"])

    def get(s, url, params=None):
        if "recruitview" in url:
            idx = url.rsplit("=", 1)[1]
            calls.append(idx)
            if idx in broken:
                raise SourceError("detail timeout")
            return read(DETAIL.get(idx, "alio_detail_307388.html"))
        return next(pages)

    return get


def test_parse_detail_collects_positions_and_work_field():
    positions, work = alio.parse_detail(read("alio_detail_307842.html"))
    assert "(무기계약직) 정보기술" in positions and len(positions) == 9
    assert work == ["일반직", "행정직", "시설직", "전산직"]


def test_it_fields_pick_it_positions(R):
    assert alio.it_fields(*alio.parse_detail(read("alio_detail_307842.html")), R) == ["(무기계약직) 정보기술", "(기간제계약직) 정보보안"]
    assert alio.it_fields(*alio.parse_detail(read("alio_detail_307675.html")), R) == ["기술직 6급 전산행정(정보보호팀)"]


def test_it_fields_fall_back_to_work_field(R):
    # 채용분야 이름(청년인턴, 기간제근로자)에 IT가 없으면 근무분야에서
    assert alio.it_fields(*alio.parse_detail(read("alio_detail_307331.html")), R) == ["전산직"]


def test_new_postings_checked_by_detail(monkeypatch, R):
    calls = []
    monkeypatch.setattr(alio, "get_html", fake_site(calls))
    res = alio.fetch(None, R, date(2026, 12, 7))
    assert [j.id for j in res.jobs] == ["alio:307842"]
    assert res.jobs[0].it_fields == ["(무기계약직) 정보기술", "(기간제계약직) 정보보안"]
    assert "alio:307820" in res.rejected and "alio:307847" in res.rejected
    assert len(res.rejected) == 9 and len(calls) == 10
    assert res.raw_count == 10


def test_known_and_rejected_are_not_refetched(monkeypatch, R):
    calls = []
    monkeypatch.setattr(alio, "get_html", fake_site(calls))
    first = alio.fetch(None, R, date(2026, 12, 7))
    calls.clear()
    monkeypatch.setattr(alio, "get_html", fake_site(calls))
    prev = SourcePrev(known_ids=frozenset(j.id for j in first.jobs), rejected=frozenset(first.rejected))
    res = alio.fetch(None, R, date(2026, 12, 7), prev)
    assert calls == []
    assert [j.id for j in res.jobs] == ["alio:307842"] and sorted(res.rejected) == sorted(first.rejected)


def test_detail_failure_leaves_posting_undecided(monkeypatch, R):
    calls = []
    monkeypatch.setattr(alio, "get_html", fake_site(calls, broken={"307842"}))
    res = alio.fetch(None, R, date(2026, 12, 7))
    assert res.jobs == [] and "alio:307842" not in res.rejected
