from datetime import date

import pytest

from collector.models import SourceError
from collector.sources import alio
from conftest import read


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr("collector.http.DELAY", 0)


def test_alio_parse_fixture():
    jobs = alio.parse_list(read("alio_list.html"))
    assert len(jobs) == 10
    j = jobs[0]
    assert j.id == "alio:307820"
    assert j.title.startswith("한전KDN(주) 강원사업처 전력통신 업무보조원")
    assert (j.org, j.region, j.employment) == ("한전KDN", "강원", "비정규직")
    assert (j.posted_at, j.deadline) == ("2026-12-07", "2026-12-20")
    assert j.url == "https://job.alio.go.kr/recruitview.do?idx=307820"
    assert j.kind == "job" and j.source == "alio"


def test_alio_empty_page_raises(monkeypatch, R):
    monkeypatch.setattr(alio, "get_html", lambda *a, **k: "<html></html>")
    with pytest.raises(SourceError):
        alio.fetch(None, R, date(2026, 12, 7))


def test_alio_paginates_until_short_page(monkeypatch, R):
    full = read("alio_list.html")
    pages = iter([full, full, "<html></html>"])
    calls = []

    def fake(s, url, params=None):
        if "recruitview" in url:
            return read("alio_detail_307388.html")
        calls.append(params["pageNo"])
        return next(pages)

    monkeypatch.setattr(alio, "get_html", fake)
    res = alio.fetch(None, R, date(2026, 12, 7))
    assert calls == [1, 2, 3]
    assert res.raw_count == 20
    assert len(res.jobs) + len(res.rejected) == 10  # 같은 idx는 하나로 합침
