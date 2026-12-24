"""커밋할 만한 변화인지 판단한다: python -m collector.changed OLD.json NEW.json
종료 코드 0 = 변화 있음(커밋), 1 = 변화 없음(커밋 생략)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

HEARTBEAT = timedelta(hours=46)  # 변화가 없어도 이 간격마다 한 번은 커밋 → 화면의 "갱신 안 됨" 판단용
STATUS_KEYS = ("ok", "error", "count", "rules")


def meaningful_change(old: dict | None, new: dict) -> bool:
    if not old:
        return True
    if old.get("jobs") != new.get("jobs"):
        return True
    old_src, new_src = old.get("sources", {}), new.get("sources", {})
    if set(old_src) != set(new_src):
        return True
    for name, n in new_src.items():
        o = old_src[name]
        if any(o.get(k) != n.get(k) for k in STATUS_KEYS):
            return True
        if o.get("last_success") and n.get("last_success"):
            if datetime.fromisoformat(n["last_success"]) - datetime.fromisoformat(o["last_success"]) >= HEARTBEAT:
                return True
    return False


def main(argv: list[str] | None = None) -> int:
    old_path, new_path = (argv if argv is not None else sys.argv[1:])[:2]
    old_p = Path(old_path)
    old = json.loads(old_p.read_text("utf-8")) if old_p.exists() and old_p.stat().st_size else None
    new = json.loads(Path(new_path).read_text("utf-8"))
    return 0 if meaningful_change(old, new) else 1


if __name__ == "__main__":
    sys.exit(main())
