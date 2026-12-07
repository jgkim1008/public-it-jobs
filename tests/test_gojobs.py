from datetime import date

import pytest

from collector.sources import gojobs
from conftest import read


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr("collector.http.DELAY", 0)


def test_gojobs_parse_fixture():
    jobs = gojobs.parse_list(read("gojobs_list.html"))
    assert len(jobs) == 10
    j = next(x for x in jobs if x.id == "gojobs:401367")
    assert j.title == "경제사회노동위원회 전문임기제공무원 경력경쟁채용시험 공고(대변인, 가급)"
    assert (j.org, j.job, j.career) == ("경제사회노동위원회", "국가", "경력")
    assert (j.posted_at, j.deadline) == ("2026-12-07", "2026-12-21")
    assert j.url == "https://www.gojobs.go.kr/apmView.do?empmnsn=401367"
    assert j.kind == "job" and j.source == "gojobs"


def test_gojobs_filters_non_it(monkeypatch, R):
    html = read("gojobs_list.html")
    monkeypatch.setattr(gojobs, "get_html", lambda *a, **k: html)
    res = gojobs.fetch(None, R, date(2026, 12, 30))  # 14일 넘게 지난 날짜 → 1쪽 후 중단
    assert res.raw_count == 10 and res.jobs == []  # fixture 10건은 모두 비IT


def test_gojobs_stops_on_old_page(monkeypatch, R):
    html = read("gojobs_list.html")
    calls = []

    def fake(s, u, params=None):
        calls.append(params["pageIndex"])
        return html

    monkeypatch.setattr(gojobs, "get_html", fake)
    gojobs.fetch(None, R, date(2026, 12, 7))
    assert calls == list(range(1, gojobs.MAX_PAGES + 1)) and gojobs.MAX_PAGES == 30  # 최근 공고만 있는 쪽이 반복되면 최대 30쪽에서 멈춤


def test_gojobs_keeps_it_posting(monkeypatch, R):
    html = read("gojobs_list.html").replace("고용노동부 익산지청 기간제 직업상담원 채용 공고", "고용노동부 익산지청 전산직 채용 공고")
    monkeypatch.setattr(gojobs, "get_html", lambda *a, **k: html)
    res = gojobs.fetch(None, R, date(2026, 12, 30))
    assert [j.id for j in res.jobs] == ["gojobs:401366"]


def _with_title(old, new):
    return read("gojobs_list.html").replace(old, new)


def test_gojobs_ignores_org_name(monkeypatch, R):
    # 기관명(과학기술정보통신부)에 IT 키워드가 있어도 제목이 비IT면 제외
    html = read("gojobs_list.html").replace("고용노동부 광주지방고용노동청 익산지청", "과학기술정보통신부 우정사업본부 익산우체국")
    assert "과학기술정보통신부 우정사업본부" in html
    monkeypatch.setattr(gojobs, "get_html", lambda *a, **k: html)
    assert gojobs.fetch(None, R, date(2026, 12, 30)).jobs == []


def test_gojobs_drops_followup_notices(monkeypatch, R):
    html = _with_title("고용노동부 익산지청 기간제 직업상담원 채용 공고", "고용노동부 전산사무관 채용 서류전형 합격자 공고")
    monkeypatch.setattr(gojobs, "get_html", lambda *a, **k: html)
    assert gojobs.fetch(None, R, date(2026, 12, 30)).jobs == []
