from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Rules:
    it_keywords: list[str]
    it_exclude: list[str]
    exam_include: list[str]
    exam_exclude: list[str]
    job_exclude: list[str] = field(default_factory=list)


def load_rules(path: Path) -> Rules:
    data = yaml.safe_load(Path(path).read_text("utf-8")) or {}
    return Rules(
        it_keywords=list(data.get("it_keywords", [])),
        it_exclude=list(data.get("it_exclude", [])),
        exam_include=list(data.get("exam_include", [])),
        exam_exclude=list(data.get("exam_exclude", [])),
        job_exclude=list(data.get("job_exclude", [])),
    )


def _has_keyword(text: str, kw: str) -> bool:
    # 영문 키워드(IT, AI, SW)는 다른 영문자에 붙어 있으면(ORBIT, NAIS) 인정하지 않는다.
    if kw.isascii():
        return re.search(rf"(?<![A-Za-z]){re.escape(kw)}(?![A-Za-z])", text) is not None
    return kw in text


def is_it(text: str, rules: Rules) -> bool:
    for phrase in rules.it_exclude:
        text = text.replace(phrase, " ")
    return any(_has_keyword(text, k) for k in rules.it_keywords)


def is_job_followup(title: str, rules: Rules) -> bool:
    """합격자 발표 같은 채용 후속 안내인지."""
    return any(w in title for w in rules.job_exclude)


def is_exam_notice(title: str, rules: Rules) -> bool:
    if is_it(title, rules):
        return True
    return any(w in title for w in rules.exam_include) and not any(w in title for w in rules.exam_exclude)


def guess_career(title: str) -> str | None:
    new, exp = "신입" in title, "경력" in title
    if new and exp:
        return "신입/경력"
    if exp:
        return "경력"
    if new:
        return "신입"
    return None
