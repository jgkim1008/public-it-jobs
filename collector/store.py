"""이전 jobs.json과 이번 수집 결과를 합치고 오래된 공고를 정리한다."""
from __future__ import annotations

from datetime import date, timedelta

from collector.models import FetchResult, Job

DEADLINE_KEEP_DAYS = 30
NO_DEADLINE_KEEP_DAYS = 60


def prune(jobs: list[Job], today: date) -> list[Job]:
    deadline_cut = (today - timedelta(days=DEADLINE_KEEP_DAYS)).isoformat()
    posted_cut = (today - timedelta(days=NO_DEADLINE_KEEP_DAYS)).isoformat()
    kept = []
    for j in jobs:
        if j.deadline:
            if j.deadline < deadline_cut:
                continue
        else:
            ref = j.posted_at or j.first_seen
            if ref and ref < posted_cut:
                continue
        kept.append(j)
    return kept


def merge(old: dict | None, results: dict[str, FetchResult | Exception], today: date, now_iso: str) -> dict:
    old = old or {}
    by_id: dict[str, Job] = {d["id"]: Job.from_dict(d) for d in old.get("jobs", [])}
    sources: dict[str, dict] = dict(old.get("sources", {}))
    today_s = today.isoformat()

    for name, res in results.items():
        prev = sources.get(name, {})
        if isinstance(res, Exception):
            sources[name] = {
                "ok": False,
                "raw_count": 0,
                "count": sum(1 for j in by_id.values() if j.source == name),
                "error": str(res),
                "last_success": prev.get("last_success"),
            }
            continue
        for j in res.jobs:
            existing = by_id.get(j.id)
            j.first_seen = (existing.first_seen if existing else None) or today_s
            by_id[j.id] = j
        sources[name] = {"ok": True, "raw_count": res.raw_count, "count": len(res.jobs), "error": None, "last_success": now_iso}

    jobs = prune(list(by_id.values()), today)
    jobs.sort(key=lambda j: (j.deadline or j.posted_at or "", j.id))
    return {"updated_at": now_iso, "sources": sources, "jobs": [j.to_dict() for j in jobs]}
