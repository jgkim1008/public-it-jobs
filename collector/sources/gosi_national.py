"""국가공무원 채용시스템(인사혁신처) 공개채용 시험공고."""
from __future__ import annotations

import re
from datetime import date

from bs4 import BeautifulSoup

from collector.dates import parse_date
from collector.http import get_html
from collector.models import FetchResult, Job, SourceError, SourcePrev
from collector.rules import Rules, is_exam_notice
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


def fetch(session, rules: Rules, today: date, prev: SourcePrev | None = None) -> FetchResult:
    rows = parse_list(get_html(session, LIST_URL))
    if not rows:
        raise SourceError("파싱 0건")
    return FetchResult(jobs=[j for j in rows if is_exam_notice(j.title, rules)], raw_count=len(rows))
