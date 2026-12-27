"""지방공공기관(지방공기업·출자출연기관) 채용정보 — 클린아이 잡플러스의 공식 API.

클린아이 사이트는 robots.txt로 자동 수집을 막고 있어, 공공데이터포털 API로 받는다(두 API 모두 활용신청 필요):
  - 채용정보 조회 15159757, 시도코드 조회 15061217
인증키는 환경변수 DATA_GO_KR_KEY. 없으면 이 출처는 건너뛴다(collector.main)."""
from __future__ import annotations

import hashlib
import os
import re
from datetime import date, timedelta
from urllib.parse import unquote
from xml.etree import ElementTree

from collector.dates import parse_date
from collector.http import get_html
from collector.models import FetchResult, Job, SourceError, SourcePrev
from collector.rules import Rules, guess_career, is_it, is_job_followup
from collector.store import NO_DEADLINE_KEEP_DAYS
from collector.text import clean

SOURCE = "cleaneye"
KEY_ENV = "DATA_GO_KR_KEY"
LIST_URL = "https://apis.data.go.kr/B551982/openApiEmployInfo/openXmlEmployInfo"
SIDO_URL = "https://apis.data.go.kr/B551982/openApiSidoCd3/openXmlSidoCd2"
HOME_URL = "https://job.cleaneye.go.kr/"
IT_FIELD = "정보통신"  # ENT_RECRUIT는 자유 입력이 아니라 NCS 대분류 하나다(예: 경영·회계·사무)
_NO_DATA = "3"  # NONOTEXISTDATA_ERROR: 그 지역에 공고가 없다는 뜻
_DATE = re.compile(r"(\d{4})[.\-/]?(\d{2})[.\-/]?(\d{2})")


def parse_items(text: str, what: str) -> tuple[list[dict[str, str]], int | None]:
    """응답 XML의 item 목록과 totalCount. 오류 응답이면 SourceError."""
    try:
        root = ElementTree.fromstring(text.strip())
    except ElementTree.ParseError as e:
        raise SourceError(f"{what}: XML 형식이 아님") from e
    code = (root.findtext(".//resultCode") or "").strip()
    if code == _NO_DATA:
        return [], 0
    error = root.findtext(".//errMsg") or (root.findtext(".//resultMsg") if code.strip("0") else None)
    if error or code.strip("0"):
        raise SourceError(f"{what}: {clean(error or code)}")
    items = [{c.tag: clean(c.text or "") for c in item} for item in root.iter("item")]
    total = (root.findtext(".//totalCount") or "").strip()
    return items, int(total) if total.isdigit() else None


def _date(s: str | None) -> str | None:
    m = _DATE.search(s or "")
    return parse_date("-".join(m.groups())) if m and m[1] != "9999" else None  # 9999-12-31 = 상시


def _url(s: str) -> str:
    if re.match(r"https?://", s):
        return s
    return f"http://{s}" if re.match(r"[\w-]+(\.[\w-]+)+", s) else HOME_URL


def _id(item: dict[str, str]) -> str:
    if item.get("NO"):  # 클린아이 공고번호(상세 주소의 idx와 같다)
        return f"{SOURCE}:{item['NO']}"
    key = "|".join(re.sub(r"\s+", "", item.get(k, "")) for k in ("ENT_NAME", "ENT_TITLE", "PUB_DATE"))
    return f"{SOURCE}:{hashlib.sha256(key.encode()).hexdigest()[:12]}"


def _duty_title(title: str, org: str) -> str:
    """제목에서 기관 이름을 뺀 것. 이름에만 IT가 든 기관((재)경주AI·미디어센터 등)의 일반 공고를 거르기 위해서다."""
    name = re.sub(r"\(재\)|재단법인|\(주\)|주식회사", "", org).strip()
    if name:
        title = re.sub(rf"(\(재\)|재단법인)?\s*{re.escape(name)}", " ", title)
    return re.sub(r"(\(재\)|재단법인)\s*\S+", " ", title)  # 제목 속 이름이 기관명과 다를 때


def _regions(session, key: str, today: date) -> dict[str, str]:
    for year in (today.year, today.year - 1, 2017):  # 2017 = 명세의 예시 연도
        params = {"serviceKey": key, "pageNo": 1, "numOfRows": 300, "type": "xml", "ac_year": year}
        items, _ = parse_items(get_html(session, SIDO_URL, params=params), "시도코드")
        codes = {i["SIDO_CD"]: i.get("SIDO_NAME", "") for i in items if i.get("SIDO_CD")}
        if codes:
            return codes
    raise SourceError("시도코드 0건")


def fetch(session, rules: Rules, today: date, prev: SourcePrev | None = None) -> FetchResult:
    key = unquote(os.environ.get(KEY_ENV, "").strip())  # 포털의 Encoding 키·Decoding 키 둘 다 받는다
    if not key:
        raise SourceError(f"인증키({KEY_ENV}) 없음")

    raw = dated = 0
    complete = True
    today_s = today.isoformat()
    oldest = (today - timedelta(days=NO_DEADLINE_KEEP_DAYS)).isoformat()
    listed: dict[str, Job] = {}
    kept: list[Job] = []
    for code, region in _regions(session, key, today).items():
        text = get_html(session, LIST_URL, params={"serviceKey": key, "sidoCd": code, "type": "xml"})
        items, total = parse_items(text, region or code)
        raw += len(items)
        complete = complete and total in (0, None, len(items))  # 전부 한 번에 주면서 totalCount는 0으로 온다
        for i in items:
            posted, deadline = _date(i.get("PUB_DATE")), _date(i.get("PUB_END_DATE"))
            dated += bool(posted or deadline)
            if (deadline or "9999") < today_s or (not deadline and (posted or "") < oldest):
                continue  # 지난 공고
            title, org, field = i.get("ENT_TITLE", ""), i.get("ENT_NAME", ""), i.get("ENT_RECRUIT", "")
            it_field = field == IT_FIELD or is_it(field, rules, rules.alio_keywords)
            job = Job(
                id=_id(i), source=SOURCE, kind="job", org=org, title=title, url=_url(i.get("URL", "")),
                posted_at=posted, deadline=deadline, region=region or None, employment=i.get("JOB_TYPE") or None,
                career=guess_career(f"{title} {i.get('EMPLOY_GB', '')}"), it_fields=[field] if it_field else [],
            )
            listed[job.id] = job
            if (it_field or is_it(_duty_title(title, org), rules, rules.alio_keywords)) and not is_job_followup(title, rules):
                kept.append(job)
    if not raw:
        raise SourceError("공고 0건")
    if not dated:
        raise SourceError("접수일 형식을 읽지 못함")

    kept_ids = {j.id for j in kept}
    return FetchResult(
        jobs=kept, raw_count=raw,
        rejected=[i for i in listed if i not in kept_ids],
        listed=list(listed) if complete else None,
    )
