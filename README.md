# 공공 IT 채용 공고 모음

공기업·공공기관 IT 채용, 공무원 IT 채용, 국가직·지방직 공채 시험 공고, 그리고 "좋은 회사"의 민간 개발자 공고를 매일 자동으로 모아 한 페이지에 보여줍니다.

- 페이지: https://jgkim1008.github.io/public-it-jobs/
- 수집 시각: 매일 14시 이후 Mac(launchd, 1시간마다 확인해 하루 한 번 — 잠자기 중이었으면 깨어난 뒤 1시간 안에)이 국내 공공 사이트(잡알리오·나라일터·국가직·지방직)를 수집하고 GitHub Actions 수집(점핏)을 바로 실행 요청 / 점핏은 Mac이 꺼진 날에도 GitHub 예약 실행(13:37 KST, 몇 시간씩 늦을 수 있음)으로 수집
- 일부 출처만 실패해도 Mac이 1시간마다 다시 시도합니다(자정까지)
- 국내 공공 사이트는 GitHub 서버(해외 IP)에서 접속이 막혀(2026-12-18부터 잡알리오·나라일터·국가직도) Mac이 꺼진 날에는 갱신되지 않습니다

| 출처 | 내용 | 수집 위치 |
|---|---|---|
| 잡알리오 | 공공기관 NCS 정보통신 진행중 공고 | Mac |
| 지방공공기관 채용정보 API(클린아이) | 지방공기업·출자출연기관 공고 중 제목·모집분야가 IT (인증키가 있을 때만) | Mac |
| 나라일터 | 공무원·공공기관 모집공고 중 제목에 IT 키워드 | Mac |
| 국가공무원 채용시스템 | 국가직 공채 시험 계획·일정 공고 | Mac |
| 지방자치단체 인터넷원서접수센터 | 지방직 시험 계획 공고 | Mac |
| 점핏 | 민간 개발자 공고 중 좋은 회사(아래) | GitHub Actions |

**좋은 회사**(하나라도 맞으면): 국민연금 가입자 300명 이상 / 30명 이상이면서 추정 평균연봉 5,500만 원 이상 / 점핏 회사 태그(대기업, 평균연봉 6,000 이상 등) / 제목·복지에 4.5일제·주4일제. 기준은 `config/rules.yml`의 `private:`에서 바꿀 수 있습니다(코드 기본값: `collector/rules.py`의 `PrivateRules`).
회사 색인 `data/companies.json`은 국민연금 가입 사업장 내역(공공데이터포털 15083277)으로 매월 26일 갱신합니다(`companies` 워크플로).

## 자주 하는 일

- **지금 바로 수집:** `FORCE=1 ~/.public-it-jobs/repo/scripts/local_daily.sh ~/.public-it-jobs/repo/.venv/bin/python` (Mac 수집 후 GitHub 점핏 수집까지 요청. `launchctl kickstart`는 14시 전이거나 오늘 수집이 끝났으면 아무것도 하지 않음) / 점핏만: `gh workflow run collect.yml`
- **회사 색인 지금 갱신:** `gh workflow run companies.yml` (로컬: `.venv/bin/python -m collector.companies`)
- **IT 판별 키워드 수정:** `config/rules.yml` 수정 후 push (다음 수집 때 저장된 공고와 이전에 탈락한 공고도 새 규칙으로 다시 판정)
- **지방공기업 인증키 넣기:** 공공데이터포털에서 [채용정보 조회](https://www.data.go.kr/data/15159757/openapi.do)와 [시도코드 조회](https://www.data.go.kr/data/15061217/openapi.do) 두 API를 활용신청한 뒤 `scripts/set_api_key.sh` 실행 (키는 `~/.public-it-jobs/env`에만 저장, 저장소에는 올리지 않음)
- **Mac 수집 설치:** `scripts/install_local.sh` / 로그: `~/Library/Logs/public-it-jobs.log`
- **로컬 실행:** `python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]' && .venv/bin/python -m collector.main`
- **테스트:** `.venv/bin/pytest -q && node --test tests/*.test.mjs`
