"""지방공공기관 채용정보 API(클린아이). 기관·공고는 지어낸 것이고, 태그·코드·값의 형식은 2026-12-27 실제 응답에 맞췄다."""
import json
import os
import subprocess
from datetime import date
from xml.sax.saxutils import escape

import pytest

from collector.main import run
from collector.models import SourceError
from collector.rules import load_rules
from collector.sources import SOURCES, cleaneye
from conftest import ROOT

T = date(2026, 12, 27)
RULES = ROOT / "config" / "rules.yml"
R = load_rules(RULES)


def xml(items, total=0, code="0", msg="SUCCESS_INFO"):
    rows = "".join("<item>" + "".join(f"<{k}>{escape(v)}</{k}>" for k, v in i.items()) + "</item>" for i in items)
    return (f'<?xml version="1.0" encoding="UTF-8"?><response><openXmlEmployInfo-header><resultCode>{code}</resultCode><resultMsg>{msg}</resultMsg>'
            f"</openXmlEmployInfo-header><openXmlEmployInfo-body><items>{rows}</items><totalCount>{total}</totalCount></openXmlEmployInfo-body></response>")


NO_DATA = ('<?xml version="1.0" encoding="UTF-8"?><response><openXmlEmployInfo-header><resultCode>3</resultCode>'
           "<resultMsg>NONOTEXISTDATA_ERROR</resultMsg></openXmlEmployInfo-header></response>")


def row(no="82504", **kw):
    return {"ENT_NAME": "가나시설공단", "ENT_TITLE": "2026년 직원 채용", "ENT_GB": "지방공단", "STATUS": "모집중", "ENT_RECRUIT": "정보통신",
            "EMPLOY_GB": "신입+경력", "JOB_TYPE": "일반정규직", "DUTY_DETAIL": "-", "WORK_PLACE": "null", "PUB_DATE": "2026-12-20",
            "PUB_END_DATE": "2027-01-05", "URL": f"https://job.cleaneye.go.kr/user/ypCareersData.do?idx={no}", "NO": no, **kw}


SIDO = xml([{"No": "1", "SIDO_CD": "007001", "SIDO_NAME": "서울특별시"}, {"No": "2", "SIDO_CD": "007002", "SIDO_NAME": "부산광역시"}], total=2)


@pytest.fixture
def api(monkeypatch):
    calls, pages = [], {"007001": xml([row()]), "007002": NO_DATA}
    monkeypatch.setenv("DATA_GO_KR_KEY", "ab%2Bcd%3D%3D")

    def fake(session, url, params=None):
        calls.append((url, params))
        return SIDO if url == cleaneye.SIDO_URL else pages[params["sidoCd"]]

    monkeypatch.setattr(cleaneye, "get_html", fake)
    return calls, pages


def test_fetch_maps_fields(api):
    res = cleaneye.fetch(None, R, T)
    [j] = res.jobs
    assert (j.source, j.kind, j.org, j.title) == ("cleaneye", "job", "가나시설공단", "2026년 직원 채용")
    assert (j.posted_at, j.deadline, j.region, j.employment, j.career) == ("2026-12-20", "2027-01-05", "서울특별시", "일반정규직", "신입/경력")
    assert (j.it_fields, j.url, res.raw_count, res.listed) == (["정보통신"], "https://job.cleaneye.go.kr/user/ypCareersData.do?idx=82504", 1, ["cleaneye:82504"])
    assert j.id == "cleaneye:82504"


def test_encoded_key_is_decoded_once(api):
    cleaneye.fetch(None, R, T)
    assert {p["serviceKey"] for _, p in api[0]} == {"ab+cd=="}


def test_filters_non_it_closed_and_followups(api):
    api[1]["007001"] = xml([
        row("1", ENT_TITLE="운전원 채용", ENT_RECRUIT="운전·운송"),
        row("2", ENT_TITLE="지난 전산직 채용", PUB_END_DATE="2026-12-26"),
        row("3", ENT_TITLE="전산직 최종합격자 공고"),
        row("4", ENT_TITLE="전산직 채용", ENT_RECRUIT="경영·회계·사무", PUB_DATE="20261220", PUB_END_DATE="20270105"),
    ])
    res = cleaneye.fetch(None, R, T)
    assert [(j.title, j.deadline, j.it_fields) for j in res.jobs] == [("전산직 채용", "2027-01-05", [])]
    assert res.rejected == ["cleaneye:1", "cleaneye:3"]  # 마감된 공고는 기록하지 않는다


@pytest.mark.parametrize("org,title,shown", [
    ("다라스마트미디어센터", "(재)다라AI·미디어센터 기간제 채용 공고(사업관리)", False),  # 제목 속 이름이 기관명과 다르다
    ("마바IT융합기술원", "마바IT융합기술원 연구직 채용", False),
    ("재단법인 마바IT융합기술원", "마바IT융합기술원 전산직 채용", True),
    ("재단법인 사아재단", "(재)사아재단 정보보안 담당자 채용", True),
])
def test_it_only_in_org_name_is_not_it(api, org, title, shown):
    api[1]["007001"] = xml([row(ENT_NAME=org, ENT_TITLE=title, ENT_RECRUIT="사업관리")])
    assert bool(cleaneye.fetch(None, R, T).jobs) is shown


def test_same_title_postings_keep_their_own_links(api):
    api[1]["007001"] = xml([row("1", ENT_RECRUIT="기타"), row("2")])
    assert [(j.id, j.url[-5:]) for j in cleaneye.fetch(None, R, T).jobs] == [("cleaneye:2", "idx=2")]


def test_open_ended_deadline(api):
    api[1]["007001"] = xml([row("1", PUB_END_DATE="9999-12-31"), row("2", PUB_DATE="2021-02-01", PUB_END_DATE="9999-12-31")])
    assert [(j.id, j.deadline) for j in cleaneye.fetch(None, R, T).jobs] == [("cleaneye:1", None)]


def test_url_without_scheme_or_missing(api):
    api[1]["007001"] = xml([row("1", URL="www.example.test/a"), row("2", ENT_TITLE="전산직 채용 2차", URL="")])
    assert [j.url for j in cleaneye.fetch(None, R, T).jobs] == ["http://www.example.test/a", cleaneye.HOME_URL]


def test_incomplete_list_does_not_claim_all(api):
    api[1]["007001"] = xml([row()], total=50)
    assert cleaneye.fetch(None, R, T).listed is None


@pytest.mark.parametrize("body", [
    xml([], code="22", msg="LIMITED"),
    "<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</errMsg></cmmMsgHeader></OpenAPI_ServiceResponse>",
    "<html>점검",
    xml([]),
    NO_DATA,
    xml([row(PUB_DATE="미정", PUB_END_DATE="미정")]),
])
def test_bad_responses_are_errors(api, body):
    api[1]["007001"] = body
    with pytest.raises(SourceError) as e:
        cleaneye.fetch(None, R, T)
    assert "ab+cd" not in str(e.value) and "ab%2B" not in str(e.value)  # 오류 문구는 공개 페이지에 나간다


def test_without_key_source_is_skipped_not_failed(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DATA_GO_KR_KEY", raising=False)
    out = tmp_path / "j.json"
    assert run(out, RULES, T, sources={"cleaneye": SOURCES["cleaneye"]}) == 0
    assert "cleaneye" not in json.loads(out.read_text("utf-8"))["sources"]
    assert "건너뜀" in capsys.readouterr().out


def test_key_script_saves_private_file_and_daily_passes_it(tmp_path):
    state = tmp_path / "state"
    env = {**os.environ, "PUBLIC_IT_JOBS_ENV": str(state / "env"), "PUBLIC_IT_JOBS_DONE": str(state / "done"), "FORCE": "1"}
    env.pop("DATA_GO_KR_KEY", None)
    script = ROOT / "scripts/set_api_key.sh"
    bad = subprocess.run(["bash", str(script)], input="x'; rm\n", env=env, capture_output=True, text=True)
    assert bad.returncode == 1 and not (state / "env").exists()
    key = "abc%2Bdef/ghi+jkl0123456=="
    ok = subprocess.run(["bash", str(script)], input=key + "\n", env=env, capture_output=True, text=True)
    assert ok.returncode == 0 and key not in ok.stdout + ok.stderr
    assert (state / "env").stat().st_mode & 0o777 == 0o600

    scripts, bin_ = tmp_path / "scripts", tmp_path / "bin"
    scripts.mkdir(), bin_.mkdir()
    (scripts / "local_daily.sh").write_text((ROOT / "scripts/local_daily.sh").read_text("utf-8"), "utf-8")
    (scripts / "collect_and_push.sh").write_text(f'#!/bin/bash\nprintf %s "$DATA_GO_KR_KEY" > "{tmp_path}/seen"\n')
    (bin_ / "gh").write_text("#!/bin/bash\n")
    for f in (scripts / "collect_and_push.sh", bin_ / "gh"):
        f.chmod(0o755)
    env["PATH"] = f"{bin_}:{env['PATH']}"
    subprocess.run(["bash", str(scripts / "local_daily.sh"), "python"], env=env, check=True, capture_output=True)
    assert (tmp_path / "seen").read_text() == key
