"""시험 공고 목록(국가직·지방직)을 여러 쪽 읽는 공통 부분."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta

from collector.models import FetchResult, Job, SourceError
from collector.rules import Rules, is_exam_notice

LOOKBACK_DAYS = 60  # 매번 이만큼 다시 읽으므로 며칠 쉬거나 규칙이 바뀌어도 놓치지 않는다
MAX_PAGES = 20


def fetch_exam_pages(read_page: Callable[[int], list[Job]], rules: Rules, today: date) -> FetchResult:
    """새로 나온 공고가 모두 LOOKBACK_DAYS일보다 오래된 쪽까지 읽는다.
    모든 쪽 위에 반복되는 고정 공고는 이미 본 것으로 보고 이 판단에서 뺀다."""
    cutoff = (today - timedelta(days=LOOKBACK_DAYS)).isoformat()
    seen: dict[str, Job] = {}
    jobs: list[Job] = []
    for page in range(1, MAX_PAGES + 1):
        rows = read_page(page)
        if page == 1 and not rows:
            raise SourceError("파싱 0건")
        fresh = [j for j in rows if j.id not in seen]
        seen.update((j.id, j) for j in fresh)
        # 1쪽은 고정 공고(연간 계획 등)가 있어 전부, 2쪽부터는 기간 안의 공고만
        jobs += [j for j in fresh if (page == 1 or (j.posted_at or "") >= cutoff) and is_exam_notice(j.title, rules)]
        if all((j.posted_at or "") < cutoff for j in fresh):  # 새 공고가 없는 쪽(목록 끝)도 여기서 멈춘다
            break
    return FetchResult(jobs=jobs, raw_count=len(seen))
