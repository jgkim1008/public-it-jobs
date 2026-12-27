from datetime import date

import pytest

from collector.models import SourceError
from collector.sources import SOURCES, gosi_local, gosi_national
from conftest import read


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr("collector.http.DELAY", 0)


def test_national_parse_fixture():
    jobs = gosi_national.parse_list(read("gosi_national_list.html"))
    assert len(jobs) == 10
    j = next(x for x in jobs if x.id == "gosi_national:4984")
    assert j.title == "2027년도 공직적격성평가(PSAT) 시험계획 공고"
    assert (j.posted_at, j.kind, j.deadline, j.org) == ("2026-11-05", "exam", None, "인사혁신처")
    assert j.url == "https://gongmuwon.gosi.kr/oprut/RpaRpTestPbancDtl.do?pstId=4984"
    assert next(x for x in jobs if x.id == "gosi_national:4987").job == "7급 공채"


def test_national_filter(monkeypatch, R):
    monkeypatch.setattr(gosi_national, "get_html", lambda *a, **k: read("gosi_national_list.html"))
    monkeypatch.setattr(gosi_national, "post_html", lambda *a, **k: read("gosi_national_list.html"))
    res = gosi_national.fetch(None, R, date(2026, 12, 7))
    ids = {j.id for j in res.jobs}
    assert {"gosi_national:4984", "gosi_national:4836", "gosi_national:4986", "gosi_national:4985"} <= ids
    assert not ids & {"gosi_national:4989", "gosi_national:4987", "gosi_national:4982", "gosi_national:4975", "gosi_national:4835"}
    assert res.raw_count == 10


def test_national_empty_raises(monkeypatch, R):
    monkeypatch.setattr(gosi_national, "get_html", lambda *a, **k: "<html></html>")
    with pytest.raises(SourceError):
        gosi_national.fetch(None, R, date(2026, 12, 7))


def test_local_parse_fixture():
    jobs = gosi_local.parse_list(read("gosi_local_list.html"))
    assert len(jobs) == 10
    j = jobs[0]
    assert j.id == "gosi_local:2026-22-4075"
    assert j.org == "전라남도" and j.posted_at == "2026-11-30"
    assert j.title.endswith("경력경쟁임용시험(농업, 수산) 계획 공고")
    assert j.url == "https://local.gosi.go.kr/klid/sihum/examgosiView.do?strOperOrgCd=22&strSeq=4075&strClass=1&strOperYy=2026"
    assert (j.kind, j.deadline) == ("exam", None)


def test_local_gate_posts_token(monkeypatch, R):
    posted = {}
    monkeypatch.setattr(
        gosi_local, "get_html",
        lambda s, u, params=None: read("local_gate.html") if "main.do" in u else read("gosi_local_list.html"),
    )
    monkeypatch.setattr(gosi_local, "post_html", lambda s, u, data: posted.update(url=u, data=data) or "")
    res = gosi_local.fetch(None, R, date(2026, 12, 7))
    assert posted["url"].startswith("https://local.gosi.go.kr/klid/main/main.do;KLID_SESSIONID=")
    assert posted["data"]["nf_token"]
    assert res.raw_count == 10
    ids = {j.id for j in res.jobs}
    assert "gosi_local:2026-22-4075" in ids
    assert "gosi_local:2026-15-4071" not in ids  # 합격자 발표 공고는 제외


def test_gate_without_token_raises(monkeypatch):
    monkeypatch.setattr(gosi_local, "get_html", lambda *a, **k: "<html></html>")
    with pytest.raises(SourceError):
        gosi_local.pass_gate(None)


def test_sources_registry_order():
    assert list(SOURCES) == ["alio", "cleaneye", "gojobs", "gosi_national", "gosi_local", "jumpit"]
