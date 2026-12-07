from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass
class Rules:
    it_keywords: list[str]
    it_exclude: list[str]
    exam_include: list[str]
    exam_exclude: list[str]


def load_rules(path: Path) -> Rules:
    data = yaml.safe_load(Path(path).read_text("utf-8")) or {}
    return Rules(
        it_keywords=list(data.get("it_keywords", [])),
        it_exclude=list(data.get("it_exclude", [])),
        exam_include=list(data.get("exam_include", [])),
        exam_exclude=list(data.get("exam_exclude", [])),
    )


def is_it(text: str, rules: Rules) -> bool:
    for phrase in rules.it_exclude:
        text = text.replace(phrase, " ")
    return any(k in text for k in rules.it_keywords)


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
