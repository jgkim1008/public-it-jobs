# 공공 IT 채용 공고 모음

공기업·공공기관 IT 채용, 공무원 IT 채용, 국가직·지방직 공채 시험 공고를 매일 자동으로 모아 한 페이지에 보여줍니다.

- 페이지: https://jgkim1008.github.io/public-it-jobs/
- 수집 시각: 매일 14:00 KST 하루 한 번 (GitHub Actions) / 지방직 시험 공고는 14:10 Mac(launchd)

| 출처 | 내용 | 수집 위치 |
|---|---|---|
| 잡알리오 | 공공기관 NCS 정보통신 진행중 공고 | GitHub Actions |
| 나라일터 | 공무원·공공기관 모집공고 중 제목에 IT 키워드 | GitHub Actions |
| 국가공무원 채용시스템 | 국가직 공채 시험 계획·일정 공고 | GitHub Actions |
| 지방자치단체 인터넷원서접수센터 | 지방직 시험 계획 공고 (해외 IP 차단) | Mac |

## 자주 하는 일

- **지금 바로 수집:** `gh workflow run collect.yml` (또는 Actions 탭 → collect → Run workflow)
- **IT 판별 키워드 수정:** `config/rules.yml` 수정 후 push
- **지방직 Mac 수집 설치:** `scripts/install_local.sh` / 로그: `~/Library/Logs/public-it-jobs.log`
- **로컬 실행:** `python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]' && .venv/bin/python -m collector.main`
- **테스트:** `.venv/bin/pytest -q && node --test tests/*.test.mjs`
