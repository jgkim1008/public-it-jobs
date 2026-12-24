from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields


class SourceError(Exception):
    """출처 수집 실패(네트워크 오류, 비정상 응답, 파싱 0건 등)."""


@dataclass
class Job:
    id: str
    source: str
    kind: str  # "job" | "exam"
    org: str
    title: str
    url: str
    posted_at: str | None
    deadline: str | None
    job: str | None = None
    career: str | None = None
    region: str | None = None
    employment: str | None = None
    first_seen: str | None = None
    it_fields: list[str] | None = None  # 잡알리오: 상세에서 찾은 IT 채용분야. None = 상세 확인 전
    employees: int | None = None  # 민간: 국민연금 가입자 수
    avg_salary: int | None = None  # 민간: 추정 평균연봉(만 원)
    perks: list[str] | None = None  # 민간: 공고에서 찾은 근무제(4.5일제 등). None = 상세 확인 전
    company_tags: list[str] | None = None  # 민간: 통과에 쓴 회사 태그(대기업 등)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Job:
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


@dataclass(frozen=True)
class SourcePrev:
    """지난 수집에서 이어받는 정보(증분 수집용)."""
    cursor: str | None = None  # 출처별 "여기까지 봤다" 표시(나라일터: 최대 공고 번호)
    known_ids: frozenset[str] = frozenset()  # 이미 저장된(통과한) 공고
    rejected: frozenset[str] = frozenset()  # 상세 확인 결과 IT가 아니라고 판정된 공고


@dataclass
class FetchResult:
    jobs: list[Job] = field(default_factory=list)  # 필터 후
    raw_count: int = 0  # 파싱된 원본 행 수
    cursor: str | None = None  # 다음 수집에서 "여기까지는 이미 봤다"를 판단하는 값(출처별 의미)
    rejected: list[str] | None = None  # 상세 확인으로 제외한 공고 ID(현재 목록에 있는 것만). None = 추적 안 함
    listed: list[str] | None = None  # 출처의 전체 목록을 빠짐없이 읽었을 때 그 공고 ID 전부. None = 전체인지 모름


def check_details(attempted: int, failed: int) -> None:
    """상세 페이지를 연 것 중 절반 넘게(3건 이상) 실패했으면 한두 공고의 문제가 아니라 출처 장애로 본다."""
    if failed >= 3 and failed * 2 > attempted:
        raise SourceError(f"상세 페이지 {attempted}건 중 {failed}건 실패")
