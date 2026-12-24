"""잡알리오(공공기관 채용정보) — NCS 정보통신(R600020) 진행중 공고 중, 상세 페이지의 채용분야로 IT인 것.

잡알리오는 공고 단위로 NCS 대분류를 여러 개 붙이므로(예: 수자원공사 특수직에 정보통신 포함 6개)
목록만으로는 IT 여부를 알 수 없다. 처음 보는 공고만 상세 페이지를 열어 판정하고 결과를 기억한다."""
from __future__ import annotations

from datetime import date

from bs4 import BeautifulSoup

from collector.dates import parse_date
from collector.http import get_html
from collector.models import FetchResult, Job, SourceError, SourcePrev, check_details
from collector.rules import Rules, guess_career, is_it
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


def parse_detail(html: str) -> tuple[list[str], list[str]]:
    """상세 페이지의 채용분야(전형별 표의 th.interviewName)와 근무분야(쉼표 구분) 목록."""
    soup = BeautifulSoup(html, "html.parser")
    if not any(clean(th.get_text()) == "근무분야" for th in soup.find_all("th")):
        raise SourceError("상세 페이지 형식이 아님")  # 점검 페이지 등: 비IT로 판정하면 안 된다
    positions = [p for p in (clean(th.get_text(" ")) for th in soup.select("th.interviewName")) if p]
    work: list[str] = []
    for th in soup.find_all("th"):
        if clean(th.get_text()) == "근무분야":
            td = th.find_next_sibling("td")
            if td:
                work += [w for w in (clean(x) for x in td.get_text(" ").split(",")) if w]
    return positions, work


def it_fields(positions: list[str], work: list[str], rules: Rules) -> list[str]:
    """IT에 해당하는 채용분야. 채용분야 이름에 없으면 근무분야(예: 전산직)에서 찾는다."""
    pick = lambda items: [x for x in items if is_it(x, rules, rules.alio_keywords)]
    return pick(positions) or pick(work)


def fetch(session, rules: Rules, today: date, prev: SourcePrev | None = None) -> FetchResult:
    prev = prev or SourcePrev()
    listed: dict[str, Job] = {}
    raw = 0
    for page in range(1, MAX_PAGES + 1):
        rows = parse_list(get_html(session, LIST_URL, params={"pageNo": page, "detail_code": "R600020", "ing": "2"}))
        if page == 1 and not rows:
            raise SourceError("파싱 0건")
        raw += len(rows)
        for j in rows:
            listed.setdefault(j.id, j)
        if len(rows) < PAGE_SIZE:
            break

    kept, rejected = [], []
    attempted = failed = 0
    for j in listed.values():
        if j.id in prev.known_ids:
            kept.append(j)  # it_fields는 저장분에서 이어받는다(store.merge)
            continue
        if j.id in prev.rejected:
            rejected.append(j.id)
            continue
        attempted += 1
        try:
            positions, work = parse_detail(get_html(session, j.url))
        except SourceError:
            failed += 1
            continue  # 판정 보류: 다음 수집에서 다시 확인
        if is_it(" / ".join([j.title, *positions, *work]), rules, rules.alio_keywords):
            j.it_fields = it_fields(positions, work, rules)
            kept.append(j)
        else:
            rejected.append(j.id)
    check_details(attempted, failed)
    return FetchResult(jobs=kept, raw_count=raw, rejected=rejected)
