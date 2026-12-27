"""수집 실행: python -m collector.main [--only NAME] [--skip NAME]"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from collector.dates import now_kst_iso, today_kst
from collector.http import make_session
from collector.models import SourceError, SourcePrev
from collector.rules import fingerprint, load_rules, title_passes
from collector.sources import KEY_ENV, SOURCES
from collector.store import merge

ROOT = Path(__file__).resolve().parent.parent
DETAIL_MARKS = {"it_fields", "perks"}
PARTIAL_FAILURE = 3  # 종료 코드: 일부 출처만 실패(2는 argparse 사용법 오류가 쓴다)


def run(
    data_path: Path,
    rules_path: Path,
    today: date | None = None,
    sources: dict | None = None,
    only: list[str] | None = None,
    skip: list[str] | None = None,
) -> int:
    today = today or today_kst()
    sources = SOURCES if sources is None else sources
    names = [n for n in sources if (not only or n in only) and n not in (skip or [])]
    for name in [n for n in names if n in KEY_ENV and not os.environ.get(KEY_ENV[n], "").strip()]:
        print(f"[{name}] 건너뜀: 인증키({KEY_ENV[name]}) 없음")
        names.remove(name)
    rules = load_rules(rules_path)
    session = make_session()
    data_path = Path(data_path)
    old = json.loads(data_path.read_text("utf-8")) if data_path.exists() else None
    prev_status = (old or {}).get("sources", {})
    old_jobs = (old or {}).get("jobs", [])

    def prev_for(name: str) -> SourcePrev:
        st = prev_status.get(name, {})
        if st.get("rules") != fingerprint(rules, name):
            return SourcePrev()  # 규칙이 바뀌었으면 지난 판정을 버리고 다시 판정한다
        # 상세 판정을 마친 공고만 "이미 아는 공고"로 본다: 상태에 rejected 기록이 있고(예전 방식 데이터 제외)
        # 공고에 상세 확인 표시(잡알리오 it_fields, 점핏 perks)가 있어야 한다. 표시가 없으면 상세를 한 번 더 연다.
        checked = st.get("rejected") is not None
        known = (j["id"] for j in old_jobs if j.get("source") == name and DETAIL_MARKS & {k for k, v in j.items() if v is not None})
        return SourcePrev(
            cursor=st.get("cursor"),
            known_ids=frozenset(known) if checked else frozenset(),
            rejected=frozenset(st.get("rejected") or []),
        )

    results = {}
    for name in names:
        try:
            results[name] = sources[name](session, rules, today, prev_for(name))
        except SourceError as e:
            results[name] = e
        except Exception as e:  # 한 출처의 버그가 다른 출처를 막지 않게
            results[name] = SourceError(f"{e.__class__.__name__}: {e}")
        r = results[name]
        print(f"[{name}] " + (f"실패: {r}" if isinstance(r, Exception) else f"원본 {r.raw_count}건, 표시 {len(r.jobs)}건"))

    succeeded = {n for n, r in results.items() if not isinstance(r, Exception)}
    if old:  # 제목으로 판정하는 출처는 저장분도 지금 규칙으로 다시 거른다
        old = {**old, "jobs": [j for j in old_jobs if j["source"] not in succeeded or title_passes(j["source"], j["title"], rules)]}
    out = merge(old, results, today, now_kst_iso())
    for name in names:
        out["sources"][name]["rules"] = fingerprint(rules, name) if name in succeeded else prev_status.get(name, {}).get("rules")
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", "utf-8")

    if len(succeeded) == len(names):
        return 0
    return PARTIAL_FAILURE if succeeded else 1


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="공공 IT 채용 공고 수집")
    p.add_argument("--only", action="append", help="이 출처만 수집(여러 번 지정 가능)")
    p.add_argument("--skip", action="append", help="이 출처는 건너뜀(여러 번 지정 가능)")
    p.add_argument("--data", default=str(ROOT / "data" / "jobs.json"))
    p.add_argument("--rules", default=str(ROOT / "config" / "rules.yml"))
    return p.parse_args(argv)


if __name__ == "__main__":
    a = parse_args()
    sys.exit(run(Path(a.data), Path(a.rules), only=a.only, skip=a.skip))
