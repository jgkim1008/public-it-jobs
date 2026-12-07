import re


def clean(s: str | None) -> str:
    """연속 공백을 한 칸으로 합치고 앞뒤 공백을 지운다."""
    return re.sub(r"\s+", " ", s or "").strip()
