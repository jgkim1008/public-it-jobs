"""잡알리오(공공기관 채용정보) — NCS 정보통신(R600020) 진행중 공고."""
from __future__ import annotations

from datetime import date

from bs4 import BeautifulSoup

from collector.dates import parse_date
from collector.http import get_html
from collector.models import FetchResult, Job, SourceError
from collector.rules import Rules, guess_career
from collector.text import clean

SOURCE = "alio"
LIST_URL = "https://job.alio.go.kr/recruit.do"
VIEW_URL = "https://job.alio.go.kr/recruitview.do?idx={idx}"
PAGE_SIZE = 10
MAX_PAGES = 10


def parse_list(html: str) -> list[Job]:
    soup = BeautifulSoup(html, "html.parser")
    jobs = []
    for box in soup.select('input[name="idxs"]'):
        tr = box.find_parent("tr")
        tds = tr.find_all("td", recursive=False) if tr else []
        if len(tds) < 8:
            continue
        idx = box.get("value", "").strip()
        title = clean(tds[2].get_text(" "))
        deadline_text = tds[7].get_text(" ").split()[0] if tds[7].get_text(strip=True) else ""
        jobs.append(
            Job(
                id=f"{SOURCE}:{idx}",
                source=SOURCE,
                kind="job",
                org=clean(tds[3].get_text(" ")),
                title=title,
                url=VIEW_URL.format(idx=idx),
                posted_at=parse_date(clean(tds[6].get_text(" "))),
                deadline=parse_date(deadline_text),
                region=clean(tds[4].get_text(" ")) or None,
                employment=clean(tds[5].get_text(" ")) or None,
                career=guess_career(title),
            )
        )
    return jobs


def fetch(session, rules: Rules, today: date, cursor: str | None = None) -> FetchResult:
    seen: dict[str, Job] = {}
    raw = 0
    for page in range(1, MAX_PAGES + 1):
        rows = parse_list(get_html(session, LIST_URL, params={"pageNo": page, "detail_code": "R600020", "ing": "2"}))
        if page == 1 and not rows:
            raise SourceError("파싱 0건")
        raw += len(rows)
        for j in rows:
            seen.setdefault(j.id, j)
        if len(rows) < PAGE_SIZE:
            break
    # 키워드 필터 없음: NCS 정보통신 분류를 그대로 믿는다(놓치지 않기 우선).
    return FetchResult(jobs=list(seen.values()), raw_count=raw)
