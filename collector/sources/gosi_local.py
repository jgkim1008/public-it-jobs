"""지방자치단체 인터넷원서접수센터 시험공고. 해외 IP가 차단되어 Mac에서만 수집한다."""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from collector.dates import parse_date
from collector.http import get_html, post_html
from collector.models import FetchResult, Job, SourceError, SourcePrev
from collector.rules import Rules, is_exam_notice
from collector.text import clean

SOURCE = "gosi_local"
BASE = "https://local.gosi.go.kr"
GATE_URL = BASE + "/klid/main/main.do"
LIST_URL = BASE + "/klid/sihum/examgosi.do"
VIEW_URL = BASE + "/klid/sihum/examgosiView.do?strOperOrgCd={org}&strSeq={seq}&strClass=1&strOperYy={yy}"
_VIEW = re.compile(r"fn_view\(\s*'(\d+)'\s*,\s*'(\d+)'\s*,\s*'(\d+)'")


def pass_gate(session) -> None:
    """접속 대기열(NetFunnel): 첫 페이지의 nf_token을 폼 action으로 POST해 세션을 연다."""
    soup = BeautifulSoup(get_html(session, GATE_URL), "html.parser")
    form = soup.find("form", id="nfForm")
    token = soup.find("input", attrs={"name": "nf_token"})
    if not form or not form.get("action") or not token or not token.get("value"):
        raise SourceError("대기열 토큰을 찾지 못함")
    post_html(session, BASE + form["action"], {"nf_token": token["value"]})


def parse_list(html: str) -> list[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    for a in soup.find_all("a", href=_VIEW):
        yy, org_cd, seq = _VIEW.search(a["href"]).groups()
        tr = a.find_parent("tr")
        tds = tr.find_all("td", recursive=False) if tr else []
        if len(tds) < 5:
            continue
        jobs.append(
            Job(
                id=f"{SOURCE}:{yy}-{org_cd}-{seq}",
                source=SOURCE,
                kind="exam",
                org=clean(tds[1].get_text(" ")),
                title=clean(a.get("title") or a.get_text(" ")),
                url=VIEW_URL.format(org=org_cd, seq=seq, yy=yy),
                posted_at=parse_date(clean(tds[4].get_text(" "))),
                deadline=None,
            )
        )
    return jobs


def fetch(session, rules: Rules, today: date, prev: SourcePrev | None = None) -> FetchResult:
    pass_gate(session)
    rows = parse_list(get_html(session, LIST_URL))
    if not rows:
        raise SourceError("파싱 0건")
    return FetchResult(jobs=[j for j in rows if is_exam_notice(j.title, rules)], raw_count=len(rows))
