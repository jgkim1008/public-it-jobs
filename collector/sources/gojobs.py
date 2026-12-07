"""나라일터 모집공고 — IT 키워드로 거른다."""
from __future__ import annotations

import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from collector.dates import parse_date
from collector.http import get_html
from collector.models import FetchResult, Job, SourceError, SourcePrev
from collector.rules import Rules, guess_career, is_it, is_job_followup
from collector.text import clean

SOURCE = "gojobs"
LIST_URL = "https://www.gojobs.go.kr/apmList.do"
VIEW_URL = "https://www.gojobs.go.kr/apmView.do?empmnsn={sn}"
MAX_PAGES = 30  # 하루 50건 안팎이 올라와 15쪽은 약 3일치뿐이다
LOOKBACK_DAYS = 14
_VIEW = re.compile(r"fn_apmView\(\s*'(\d+)'\s*,\s*'(\d+)'\s*\)")


def parse_list(html: str) -> list[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    for a in soup.find_all("a", href=_VIEW):
        sn = _VIEW.search(a["href"]).group(2)
        tr = a.find_parent("tr")
        tds = tr.find_all("td", recursive=False) if tr else []
        if len(tds) < 5:
            continue
        title = clean(a.get_text(" "))
        img = tds[1].find("img")
        jobs.append(
            Job(
                id=f"{SOURCE}:{sn}",
                source=SOURCE,
                kind="job",
                org=clean(tds[2].get_text(" ")),
                title=title,
                url=VIEW_URL.format(sn=sn),
                posted_at=parse_date(clean(tds[3].get_text(" "))),
                deadline=parse_date(clean(tds[4].get_text(" "))),
                job=clean(img.get("alt")) if img and img.get("alt") else None,
                career=guess_career(title),
            )
        )
    return jobs


def fetch(session, rules: Rules, today: date, prev: SourcePrev | None = None) -> FetchResult:
    """증분 수집: 목록은 최신순이므로, 한 쪽의 모든 공고가 지난번 최대 번호(cursor) 이하면 멈춘다.
    cursor가 없으면(첫 실행) 최근 LOOKBACK_DAYS일까지 읽는다. 어느 쪽이든 최대 MAX_PAGES쪽."""
    cursor = prev.cursor if prev else None
    seen_max = int(cursor) if cursor and cursor.isdigit() else None
    cutoff = (today - timedelta(days=LOOKBACK_DAYS)).isoformat()
    kept: dict[str, Job] = {}
    raw = 0
    top = seen_max or 0
    for page in range(1, MAX_PAGES + 1):
        rows = parse_list(get_html(session, LIST_URL, params={"menuNo": "401", "searchJobsecode": "020", "pageIndex": page}))
        if page == 1 and not rows:
            raise SourceError("파싱 0건")
        if not rows:
            break
        raw += len(rows)
        sns = [int(j.id.split(":")[1]) for j in rows]
        top = max(top, *sns)
        for j in rows:
            # 기관명(과학기술정보통신부 등)은 오탐이 많아 제목만 본다.
            if is_it(j.title, rules) and not is_job_followup(j.title, rules):
                kept.setdefault(j.id, j)
        if seen_max is not None and all(sn <= seen_max for sn in sns):
            break
        if all((j.posted_at or "") < cutoff for j in rows):
            break
    return FetchResult(jobs=list(kept.values()), raw_count=raw, cursor=str(top) if top else None)
