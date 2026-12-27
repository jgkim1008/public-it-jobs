from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml


@dataclass
class PrivateRules:
    """민간 공고의 "좋은 회사" 기준(설계: 2026-12-07-private-dev-jobs-design.md)."""
    min_employees: int = 300
    salary_min: int = 5500  # 만 원
    salary_min_employees: int = 30
    good_tags: list[str] = field(default_factory=lambda: ["대기업", "평균연봉 6,000 이상", "평균연봉 7,000 이상", "평균연봉 상위 10%"])
    perk_patterns: dict[str, str] = field(default_factory=lambda: {"4.5일제": r"4\.5\s*일", "주4일제": r"주\s*4\s*일"})


@dataclass
class Rules:
    it_keywords: list[str]
    it_exclude: list[str]
    exam_include: list[str]
    exam_exclude: list[str]
    job_exclude: list[str] = field(default_factory=list)
    alio_keywords: list[str] = field(default_factory=list)
    private: PrivateRules = field(default_factory=PrivateRules)


def load_rules(path: Path) -> Rules:
    data = yaml.safe_load(Path(path).read_text("utf-8")) or {}
    return Rules(
        it_keywords=list(data.get("it_keywords", [])),
        it_exclude=list(data.get("it_exclude", [])),
        exam_include=list(data.get("exam_include", [])),
        exam_exclude=list(data.get("exam_exclude", [])),
        job_exclude=list(data.get("job_exclude", [])),
        alio_keywords=list(data.get("alio_keywords", [])),
        private=PrivateRules(**(data.get("private") or {})),
    )


# 출처별로 판정에 쓰는 규칙. 이 값이 바뀌면 그 출처는 지난 판정을 버리고 다시 판정한다.
_EXAM_FIELDS = ("it_keywords", "it_exclude", "exam_include", "exam_exclude")
_SOURCE_FIELDS = {
    "alio": ("it_exclude", "alio_keywords"),
    "cleaneye": ("it_exclude", "alio_keywords", "job_exclude"),
    "gojobs": ("it_keywords", "it_exclude", "job_exclude"),
    "gosi_national": _EXAM_FIELDS,
    "gosi_local": _EXAM_FIELDS,
    "jumpit": ("private",),
}


def fingerprint(rules: Rules, source: str) -> str:
    values = asdict(rules)
    used = {k: values[k] for k in _SOURCE_FIELDS.get(source, values)}
    return hashlib.sha256(json.dumps(used, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def title_passes(source: str, title: str, rules: Rules) -> bool:
    """제목만으로 판정하는 출처의 공고가 지금 규칙을 통과하는지. 상세를 봐야 하는 출처는 항상 True."""
    if source == "gojobs":
        return is_it(title, rules) and not is_job_followup(title, rules)
    if source in ("gosi_national", "gosi_local"):
        return is_exam_notice(title, rules)
    return True


def _spans(text: str, word: str) -> list[tuple[int, int]]:
    # 영문 키워드(IT, AI, SW)는 다른 영문자에 붙어 있으면(ORBIT, NAIS) 인정하지 않는다.
    pat = rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])" if word.isascii() else re.escape(word)
    return [m.span() for m in re.finditer(pat, text)]


def is_it(text: str, rules: Rules, keywords: list[str] | None = None) -> bool:
    """키워드가 하나라도 있고, 그 위치가 제외 구문(예: 개발원, 보안요원) 안에 완전히 들어가지 않으면 IT."""
    excluded = [sp for phrase in rules.it_exclude for sp in _spans(text, phrase)]
    for kw in rules.it_keywords if keywords is None else keywords:
        for start, end in _spans(text, kw):
            if not any(es <= start and end <= ee for es, ee in excluded):
                return True
    return False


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
