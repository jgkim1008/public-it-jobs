"""국가공무원 채용시스템(인사혁신처) 공개채용 시험공고."""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from collector.dates import parse_date
from collector.http import get_html, post_html
from collector.models import FetchResult, Job, SourcePrev
from collector.rules import Rules
from collector.sources.exam_pages import fetch_exam_pages
from collector.text import clean

SOURCE = "gosi_national"
LIST_URL = "https://gongmuwon.gosi.kr/oprut/RpaRpTestPbancLst.do"
VIEW_URL = "https://gongmuwon.gosi.kr/oprut/RpaRpTestPbancDtl.do?pstId={pst}"


def parse_list(html: str) -> list[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    for ul in soup.select("ul.tbody"):
        hidden = [li for li in ul.find_all("li", recursive=False) if "display: none" in (li.get("style") or "")]
        if len(hidden) < 2 or not re.fullmatch(r"\d+", clean(hidden[0].get_text())):
            continue
        pst = clean(hidden[0].get_text())
        kind_li = ul.find("li", attrs={"data-title": "시험종류"})
        date_li = ul.find("li", class_="datetime")
        jobs.append(
            Job(
                id=f"{SOURCE}:{pst}",
                source=SOURCE,
                kind="exam",
                org="인사혁신처",
                title=clean(hidden[1].get_text(" ")),
                url=VIEW_URL.format(pst=pst),
                posted_at=parse_date(clean(date_li.get_text())) if date_li else None,
                deadline=None,
                job=clean(kind_li.get_text(" ")) or None if kind_li else None,
            )
        )
    return jobs


def _page(session, page: int) -> list[Job]:
    # 쪽 넘김은 목록 폼(frm1)의 hdn_curr_page를 POST해야 한다.
    return parse_list(get_html(session, LIST_URL) if page == 1 else post_html(session, LIST_URL, {"hdn_curr_page": page}))


def fetch(session, rules: Rules, today: date, prev: SourcePrev | None = None) -> FetchResult:
    return fetch_exam_pages(lambda page: _page(session, page), rules, today)
