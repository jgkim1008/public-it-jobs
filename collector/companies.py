"""국민연금 가입 사업장 내역(공공데이터포털 15083277)으로 "좋은 회사" 색인을 만든다.

추정 평균연봉 = 당월고지금액 / 가입자수 / 보험료율 × 12. 기준소득월액 상한 때문에 고연봉 회사는 낮게 나온다."""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict

from collector.rules import PrivateRules

_STRIP = re.compile(r"\(주\)|㈜|주식회사|\(유\)|유한회사|\(사\)|사단법인|\(재\)|재단법인")
_BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_PUNCT = re.compile(r"[\s·.,&\-]")


def norm_name(name: str) -> str:
    return _PUNCT.sub("", _BRACKETS.sub("", _STRIP.sub("", name or ""))).lower()


def pension_rate(ym: str) -> float:
    """연금개혁(2026년부터 매년 0.5%p 인상, 13%까지) 반영."""
    year = int(ym[:4])
    if year <= 2025:
        return 0.09
    return min(0.13, round(0.09 + 0.005 * (year - 2025), 3))


def qualifies(employees: int, salary: int, rules: PrivateRules) -> bool:
    if employees >= rules.min_employees:
        return True
    return employees >= rules.salary_min_employees and salary >= rules.salary_min


def build_index(csv_text: str, rules: PrivateRules) -> dict:
    agg: dict[tuple[str, str], list] = defaultdict(lambda: [0, 0, None])
    month = ""
    for r in csv.DictReader(io.StringIO(csv_text)):
        if r.get("사업장가입상태코드 1 등록 2 탈퇴") != "1":
            continue
        month = max(month, r["자료생성년월"])
        key = (r["사업자등록번호"], norm_name(r["사업장명"]))
        a = agg[key]
        a[0] += int(r["가입자수"] or 0)
        a[1] += int(r["당월고지금액"] or 0)
        a[2] = a[2] or r["사업장명"]
    name_count: dict[str, int] = defaultdict(int)
    for _, n in agg:
        name_count[n] += 1
    rate = pension_rate(month) if month else 0.09
    companies = {}
    for (sn, n), (emp, amount, name) in agg.items():
        salary = round(amount / emp / rate * 12 / 10000) if emp else 0
        if qualifies(emp, salary, rules):
            companies[f"{sn}|{n}"] = {"name": name, "e": emp, "s": salary, "u": name_count[n] == 1}
    return {"month": month, "companies": companies}


def lookup(index: dict, serial: str, name: str) -> dict | None:
    """① 사업자번호 앞 6자리+이름 ② 같은 번호 아래 이름 포함 관계(하나일 때) ③ 전체에서 유일한 이름."""
    companies = index.get("companies", {})
    sn, n = (serial or "")[:6], norm_name(name)
    if not n:
        return None
    hit = companies.get(f"{sn}|{n}")
    if hit:
        return hit
    split = [(k.split("|", 1), v) for k, v in companies.items()]
    if sn:
        near = [v for (ksn, kn), v in split if ksn == sn and (n in kn or kn in n)]
        if len(near) == 1:
            return near[0]
    same = [v for (_, kn), v in split if kn == n and v["u"]]
    return same[0] if len(same) == 1 else None
