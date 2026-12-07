import csv
import io

from collector.companies import build_index, lookup, norm_name, pension_rate, qualifies
from collector.rules import PrivateRules

P = PrivateRules()
HEADER = ["자료생성년월", "사업장명", "사업자등록번호", "사업장가입상태코드 1 등록 2 탈퇴", "가입자수", "당월고지금액"]


def make_csv(rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(HEADER)
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def test_norm_name():
    assert norm_name("대신정보통신(주)") == "대신정보통신"
    assert norm_name("주식회사 대신 정보통신") == "대신정보통신"
    assert norm_name("㈜WATA Inc.") == "watainc"


def test_pension_rate():
    assert pension_rate("2025-12") == 0.09
    assert pension_rate("2026-10") == 0.095
    assert pension_rate("2027-01") == 0.10
    assert pension_rate("2040-01") == 0.13


def test_qualifies():
    assert qualifies(300, 3000, P)
    assert not qualifies(299, 5499, P)
    assert qualifies(30, 5500, P)
    assert not qualifies(29, 9000, P)  # 소규모는 연봉이 튀어도 제외


def test_salary_estimate():
    idx = build_index(make_csv([["2026-10", "대신정보통신(주)", "133850", "1", "652", "260296840"]]), P)
    assert idx["month"] == "2026-10"
    assert idx["companies"]["133850|대신정보통신"] == {"name": "대신정보통신(주)", "e": 652, "s": 5043, "u": True}


def test_build_index_merges_branches_and_filters():
    idx = build_index(make_csv([
        ["2026-10", "가나(주)", "111111", "1", "200", "100000000"],
        ["2026-10", "주식회사 가나", "111111", "1", "150", "50000000"],
        ["2026-10", "작은회사", "222222", "1", "20", "20000000"],  # 고연봉이지만 20명
        ["2026-10", "탈퇴회사", "333333", "2", "900", "500000000"],
    ]), P)
    assert set(idx["companies"]) == {"111111|가나"}
    assert idx["companies"]["111111|가나"]["e"] == 350


def test_lookup_order():
    idx = build_index(make_csv([
        ["2026-10", "가나(주)", "111111", "1", "400", "1"],
        ["2026-10", "다라소프트", "222222", "1", "400", "1"],
        ["2026-10", "마바", "333333", "1", "400", "1"],
        ["2026-10", "마바", "444444", "1", "400", "1"],  # 같은 이름 두 회사
    ]), P)
    assert lookup(idx, "1111112222", "(주)가나")["e"] == 400  # 정확히
    assert lookup(idx, "2222223333", "다라소프트코리아")["name"] == "다라소프트"  # 같은 번호 아래 포함 관계
    assert lookup(idx, "9999990000", "다라소프트")["name"] == "다라소프트"  # 번호 불일치, 이름 유일
    assert lookup(idx, "9999990000", "마바") is None  # 이름이 유일하지 않음
    assert lookup(idx, "9999990000", "없는회사") is None
