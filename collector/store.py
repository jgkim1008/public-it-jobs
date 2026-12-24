"""이전 jobs.json과 이번 수집 결과를 합치고 오래된 공고를 정리한다."""
from __future__ import annotations

from datetime import date, timedelta

from collector.models import FetchResult, Job

DEADLINE_KEEP_DAYS = 30
NO_DEADLINE_KEEP_DAYS = 60
EXAM_KEEP_DAYS = 180  # 연간 시험 계획·일정은 몇 달 뒤 시험까지 필요하다
DETAIL_FIELDS = ("it_fields", "perks", "company_tags", "posted_at")


def prune(jobs: list[Job], today: date, keep_ids: set[str] = frozenset()) -> list[Job]:
    """오래된 공고 삭제. keep_ids(이번 수집에서 출처에 아직 올라와 있는 공고)는 남긴다."""
    deadline_cut = (today - timedelta(days=DEADLINE_KEEP_DAYS)).isoformat()
    posted_cut = (today - timedelta(days=NO_DEADLINE_KEEP_DAYS)).isoformat()
    exam_cut = (today - timedelta(days=EXAM_KEEP_DAYS)).isoformat()
    kept = []
    for j in jobs:
        if j.id in keep_ids:
            kept.append(j)
            continue
        if j.deadline:
            if j.deadline < deadline_cut:
                continue
        else:
            ref = j.posted_at or j.first_seen
            if ref and ref < (exam_cut if j.kind == "exam" else posted_cut):
                continue
        kept.append(j)
    return kept


def merge(old: dict | None, results: dict[str, FetchResult | Exception], today: date, now_iso: str) -> dict:
    old = old or {}
    by_id: dict[str, Job] = {d["id"]: Job.from_dict(d) for d in old.get("jobs", [])}
    sources: dict[str, dict] = {k: dict(v) for k, v in old.get("sources", {}).items()}
    today_s = today.isoformat()
    listed: set[str] = set()

    for name, res in results.items():
        prev = sources.get(name, {})
        if isinstance(res, Exception):
            sources[name] = {
                "ok": False,
                "raw_count": 0,
                "count": 0,  # 아래에서 저장 건수로 채움
                "error": str(res),
                "last_success": prev.get("last_success"),
                "cursor": prev.get("cursor"),
                "rejected": prev.get("rejected"),
            }
            continue
        for j in res.jobs:
            existing = by_id.get(j.id)
            j.first_seen = (existing.first_seen if existing else None) or today_s
            if existing:  # 상세에서 얻은 정보는 목록 재수집(상세 생략)으로 지우지 않는다
                for f in DETAIL_FIELDS:
                    if getattr(j, f) is None:
                        setattr(j, f, getattr(existing, f))
            by_id[j.id] = j
            listed.add(j.id)
        sources[name] = {
            "ok": True,
            "raw_count": res.raw_count,
            "count": len(res.jobs),
            "error": None,
            "last_success": now_iso,
            "cursor": res.cursor if res.cursor is not None else prev.get("cursor"),
            "rejected": sorted(res.rejected) if res.rejected is not None else prev.get("rejected"),
        }
        for rid in res.rejected or []:  # 상세 확인으로 IT가 아니라고 판정된 공고는 저장분에서도 뺀다
            by_id.pop(rid, None)
        if res.listed is not None:  # 마감일 전인데 출처에서 내려간 공고(조기 마감·재등록)는 뺀다
            on_site = set(res.listed)
            for j in [j for j in by_id.values() if j.source == name and j.id not in on_site]:
                if not j.deadline or j.deadline >= today_s:
                    del by_id[j.id]

    # 정리는 이번에 수집에 성공한 출처의 공고에만 적용한다.
    # 실패했거나 이번에 돌리지 않은 출처(예: Mac 전용 지방직)는 그대로 두고, 그 출처가 성공할 때 정리된다.
    succeeded = {name for name, res in results.items() if not isinstance(res, Exception)}
    untouched = {j.id for j in by_id.values() if j.source not in succeeded}
    jobs = prune(list(by_id.values()), today, keep_ids=listed | untouched)
    for name, status in sources.items():  # 화면 목록과 같은 수가 되도록 정리 후 저장 건수
        status["count"] = sum(1 for j in jobs if j.source == name)
    jobs.sort(key=lambda j: (j.deadline or j.posted_at or "", j.id))
    return {"updated_at": now_iso, "sources": sources, "jobs": [j.to_dict() for j in jobs]}
