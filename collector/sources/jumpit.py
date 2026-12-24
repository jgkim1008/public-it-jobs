"""점핏(사람인 개발자 채용) — "좋은 회사"의 공고만.

좋은 회사: 국민연금 색인(data/companies.json) 기준을 넘거나, 점핏 회사 태그(대기업, 평균연봉 6,000 이상 등)가 있거나,
제목·복지에 4.5일제·주4일제 문구가 있는 곳. 처음 보는 공고만 상세를 열어 판정하고 결과를 기억한다.
회사 색인의 월이 바뀌면 전부 다시 판정한다."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from collector.companies import lookup
from collector.http import get_html
from collector.models import FetchResult, Job, SourceError, SourcePrev, check_details
from collector.rules import Rules

SOURCE = "jumpit"
LIST_URL = "https://jumpit-api.saramin.co.kr/api/positions"
DETAIL_URL = "https://jumpit-api.saramin.co.kr/api/position/{id}"
VIEW_URL = "https://jumpit.saramin.co.kr/position/{id}"
PAGE_SIZE = 100
MAX_PAGES = 20
COMPANIES_PATH = Path(__file__).resolve().parents[2] / "data" / "companies.json"


def _career(p: dict) -> str | None:
    lo, hi = p.get("minCareer") or 0, p.get("maxCareer") or 0
    if p.get("newcomer"):
        return "신입/경력" if hi > 0 else "신입"
    return f"경력 {lo}~{hi}년" if hi else (f"경력 {lo}년 이상" if lo else None)


def parse_list(text: str) -> list[Job]:
    jobs = []
    for p in json.loads(text)["result"]["positions"]:
        closed = None if p.get("alwaysOpen") else (p.get("closedAt") or "")[:10] or None
        job = Job(
            id=f"{SOURCE}:{p['id']}",
            source=SOURCE,
            kind="job",
            org=p.get("companyName") or "",
            title=p.get("title") or "",
            url=VIEW_URL.format(id=p["id"]),
            posted_at=None,
            deadline=closed,
            job=p.get("jobCategory") or None,
            career=_career(p),
            region=(p.get("locations") or [None])[0],
        )
        job._serial = p.get("serialNumber") or ""  # 판정용(저장 안 함)
        jobs.append(job)
    return jobs


def find_perks(text: str, rules: Rules) -> list[str]:
    return [name for name, pat in rules.private.perk_patterns.items() if re.search(pat, text or "")]


def fetch(session, rules: Rules, today: date, prev: SourcePrev | None = None) -> FetchResult:
    prev = prev or SourcePrev()
    if not COMPANIES_PATH.exists():
        raise SourceError("회사 색인 없음(python -m collector.companies)")
    index = json.loads(COMPANIES_PATH.read_text("utf-8"))
    month = index.get("month")
    same_month = prev.cursor == month
    known = prev.known_ids if same_month else frozenset()
    rejected_before = prev.rejected if same_month else frozenset()

    listed: dict[str, Job] = {}
    raw = 0
    total = None
    for page in range(1, MAX_PAGES + 1):
        text = get_html(session, LIST_URL, params={"sort": "reg_dt", "page": page, "size": PAGE_SIZE})
        rows = parse_list(text)
        total = json.loads(text)["result"].get("totalCount") or total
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
        company = lookup(index, j.__dict__.pop("_serial", ""), j.org)
        if company:
            j.employees, j.avg_salary = company["e"], company["s"]
        if j.id in known:
            kept.append(j)
            continue
        if j.id in rejected_before:
            rejected.append(j.id)
            continue
        attempted += 1
        try:
            detail = json.loads(get_html(session, DETAIL_URL.format(id=j.id.split(":", 1)[1])))["result"]
        except (SourceError, ValueError, KeyError):
            failed += 1
            continue  # 판정 보류: 다음 수집에서 다시 확인
        tags = [t.get("name") for t in detail.get("tags") or []]
        j.company_tags = [t for t in rules.private.good_tags if t in tags]
        j.perks = find_perks(f"{j.title}\n{detail.get('welfares') or ''}", rules)
        j.posted_at = (detail.get("publishedAt") or "")[:10] or None
        (kept.append(j) if company or j.company_tags or j.perks else rejected.append(j.id))
    check_details(attempted, failed)
    complete = total is not None and len(listed) >= total  # 읽는 사이 목록이 밀려 빠진 공고가 있으면 False
    return FetchResult(jobs=kept, raw_count=raw, cursor=month, rejected=rejected, listed=list(listed) if complete else None)
