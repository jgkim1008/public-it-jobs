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


META_URL = "https://www.data.go.kr/tcs/dss/selectFileDataDownload.do"
FILE_URL = "https://www.data.go.kr/cmm/cmm/fileDownload.do"
DATASET = {"publicDataPk": "15083277", "publicDataDetailPk": "uddi:95cfb15f-c82b-43ad-acb2-93379d9ba82a", "fileDetailSn": "1"}


def download(session) -> str:
    """최신 CSV(cp949, 약 115MB)를 받아 문자열로."""
    meta = session.get(META_URL, params=DATASET, timeout=60)
    meta.raise_for_status()
    file_id = meta.json()["atchFileId"]
    r = session.get(FILE_URL, params={"atchFileId": file_id, "fileDetailSn": "1"}, timeout=600)
    r.raise_for_status()
    return r.content.decode("cp949")


def main(argv: list[str] | None = None) -> int:
    import argparse
    import json
    from pathlib import Path

    from collector.http import make_session
    from collector.rules import load_rules

    root = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser(description="국민연금 데이터로 회사 색인 생성")
    p.add_argument("--out", default=str(root / "data" / "companies.json"))
    p.add_argument("--csv", help="내려받은 CSV 파일(없으면 다운로드)")
    p.add_argument("--rules", default=str(root / "config" / "rules.yml"))
    a = p.parse_args(argv)
    text = Path(a.csv).read_bytes().decode("cp949") if a.csv else download(make_session())
    index = build_index(text, load_rules(Path(a.rules)).private)
    if not index["companies"]:
        print("회사 0곳: 데이터 형식을 확인하세요")
        return 1
    out = Path(a.out)
    out.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    print(f"{index['month']} 기준 {len(index['companies'])}곳 → {out} ({out.stat().st_size // 1024}KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
