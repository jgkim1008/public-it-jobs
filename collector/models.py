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

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Job:
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


@dataclass
class FetchResult:
    jobs: list[Job] = field(default_factory=list)  # 필터 후
    raw_count: int = 0  # 파싱된 원본 행 수
    cursor: str | None = None  # 다음 수집에서 "여기까지는 이미 봤다"를 판단하는 값(출처별 의미)
