# 공공 IT 채용 공고 모음

공기업·공공기관 IT 채용, 공무원 IT 채용, 국가직·지방직 공채 시험 공고, 그리고 "좋은 회사"의 민간 개발자 공고를 매일 자동으로 모아 한 페이지에 보여줍니다.

- 페이지: https://jgkim1008.github.io/public-it-jobs/
- 수집 시각: 매일 14:10 KST Mac(launchd)이 지방직 시험 공고를 수집하고 GitHub Actions 수집을 바로 실행 요청 / Mac이 꺼진 날은 GitHub 예약 실행(13:37 KST, 몇 시간씩 늦을 수 있음)이 대신 수집

| 출처 | 내용 | 수집 위치 |
|---|---|---|
| 잡알리오 | 공공기관 NCS 정보통신 진행중 공고 | GitHub Actions |
| 나라일터 | 공무원·공공기관 모집공고 중 제목에 IT 키워드 | GitHub Actions |
| 국가공무원 채용시스템 | 국가직 공채 시험 계획·일정 공고 | GitHub Actions |
| 지방자치단체 인터넷원서접수센터 | 지방직 시험 계획 공고 (해외 IP 차단) | Mac |
| 점핏 | 민간 개발자 공고 중 좋은 회사(아래) | GitHub Actions |

**좋은 회사**(하나라도 맞으면): 국민연금 가입자 300명 이상 / 30명 이상이면서 추정 평균연봉 5,500만 원 이상 / 점핏 회사 태그(대기업, 평균연봉 6,000 이상 등) / 제목·복지에 4.5일제·주4일제. 기준은 `config/rules.yml`의 `private:`에서 바꿀 수 있습니다(코드 기본값: `collector/rules.py`의 `PrivateRules`).
회사 색인 `data/companies.json`은 국민연금 가입 사업장 내역(공공데이터포털 15083277)으로 매월 26일 갱신합니다(`companies` 워크플로).

## 자주 하는 일

- **지금 바로 수집:** `gh workflow run collect.yml` (또는 Actions 탭 → collect → Run workflow)
- **회사 색인 지금 갱신:** `gh workflow run companies.yml` (로컬: `.venv/bin/python -m collector.companies`)
- **IT 판별 키워드 수정:** `config/rules.yml` 수정 후 push
- **지방직 Mac 수집 설치:** `scripts/install_local.sh` / 로그: `~/Library/Logs/public-it-jobs.log`
- **로컬 실행:** `python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]' && .venv/bin/python -m collector.main`
- **테스트:** `.venv/bin/pytest -q && node --test tests/*.test.mjs`
