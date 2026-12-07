from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
_DATE = re.compile(r"^(\d{2}|\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})\.?$")


def today_kst() -> date:
    return datetime.now(KST).date()


def now_kst_iso() -> str:
    return datetime.now(KST).replace(microsecond=0).isoformat()


def parse_date(s: str | None) -> str | None:
    if not s:
        return None
    m = _DATE.match(s.strip())
    if not m:
        return None
    y, mo, d = m.groups()
    if len(y) == 2:
        y = "20" + y
    try:
        return date(int(y), int(mo), int(d)).isoformat()
    except ValueError:
        return None
