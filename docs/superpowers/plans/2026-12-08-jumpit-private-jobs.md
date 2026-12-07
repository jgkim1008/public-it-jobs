# 점핏 민간 개발자 채용(1단계) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 점핏 개발자 공고 중 "좋은 회사"(국민연금 기준 대기업·고연봉, 점핏 태그, 4.5일제·주4일제) 공고만 매일 수집해 기존 사이트에 배지와 함께 보여준다.

**Architecture:** 국민연금 CSV(월 1회)로 기준을 넘는 회사 색인 `data/companies.json`을 만든다. 새 출처 `jumpit`은 목록을 읽고, 처음 보는 공고만 상세를 열어 판정하며, 통과·탈락을 기억한다(잡알리오와 같은 증분 방식). 화면은 기존 정적 페이지에 출처·배지만 더한다.

**Tech Stack:** Python 3.12(requests, PyYAML, pytest), 정적 HTML/ES 모듈(node --test), GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-07-private-dev-jobs-design.md`

## Global Constraints

- 판정 기준(하나라도 맞으면 통과): 직원 300명 이상 / 직원 30명 이상이면서 추정 평균연봉 5,500만 원 이상 / 점핏 태그 "대기업", "평균연봉 6,000 이상", "평균연봉 7,000 이상", "평균연봉 상위 10%" / 제목·복지에 4.5일제·주4일제 문구.
- 기준값은 `config/rules.yml`의 `private:` 아래에 둔다.
- 추정 평균연봉(만 원) = 당월고지금액 / 가입자수 / 보험료율 × 12 / 10000. 보험료율: 자료생성년월 2025-12 이하 0.09, 2026년 0.095, 이후 매년 +0.005(최대 0.13).
- 국민연금 CSV는 cp949, 등록 상태(`사업장가입상태코드 1 등록 2 탈퇴` == "1")만 쓴다. 같은 (사업자번호 6자리, 정규화 이름)은 가입자수·고지금액을 합친다.
- 점핏 요청 간 1초, 타임아웃 20초. 목록 `size=100`.
- 기존 공공 출처 동작·테스트는 바뀌지 않는다.

## Review Focus

- 회사 색인 파일이 없을 때(첫 배포 전, 다운로드 실패): 점핏 출처만 "실패: 회사 색인 없음"으로 표시되고 다른 출처는 정상.
- 회사 색인 월이 바뀐 날: 예전 탈락 공고도 다시 판정한다(새로 기준을 넘은 회사 반영).
- 상세 조회 실패: 그 공고만 판정 보류, 다음 날 다시 확인(탈락으로 기록하지 않음).
- 이미 통과한 공고는 매일 다시 상세를 열지 않는다(`perks`가 기록돼 있으면 아는 공고).
- 점핏 공고가 많아져도 "공공 전체" 보기로 공공 공고만 볼 수 있다.

---

### Task 1: 회사 색인 (`collector/companies.py`)

**Files:**
- Create: `collector/companies.py`
- Test: `tests/test_companies.py` (CSV 몇 줄을 테스트 안에서 만든다)

**Interfaces:**
- Produces:
  - `norm_name(name: str) -> str` — `(주)`, `㈜`, `주식회사`, `(유)`, `유한회사`, `(사)`, `사단법인`, `(재)`, `재단법인`, 괄호 내용, 공백·`·.,&-` 제거, 소문자.
  - `pension_rate(ym: str) -> float` — "2026-10" → 0.095.
  - `build_index(csv_text: str, rules: PrivateRules) -> dict` — `{"month": "2026-10", "companies": {"133850|대신정보통신": {"name": "대신정보통신(주)", "e": 652, "s": 5043, "u": True}}}`. 기준(`qualifies`)을 넘는 회사만 담는다. `u`는 정규화 이름이 전체 데이터에서 유일한지.
  - `lookup(index: dict, serial: str, name: str) -> dict | None` — ① `serial[:6]|norm` 정확히 ② 같은 6자리 아래 포함 관계로 하나만 ③ 이름만 같고 `u`가 참인 항목 하나. 없으면 None.
  - `qualifies(employees: int, salary: int, rules: PrivateRules) -> bool`.
  - `PrivateRules`(Task 3의 rules에 추가: `min_employees=300`, `salary_min=5500`, `salary_min_employees=30`, `good_tags`, `perk_patterns`).

- [ ] Step 1: 테스트 작성 — `test_norm_name`(`"대신정보통신(주)"`·`"주식회사 대신 정보통신"` → `"대신정보통신"`), `test_pension_rate`(2025-12→0.09, 2026-10→0.095, 2027-01→0.10), `test_build_index_merges_branches_and_filters`(같은 사업자번호 두 지점 가입자 200+150 → e=350 통과, 20명 고연봉 탈락, 탈퇴 행 무시), `test_salary_estimate`(고지금액 260296840, 652명, 2026-10 → s=5043), `test_lookup_order`(정확 → 포함 → 유일 이름, 유일하지 않은 이름은 None).
- [ ] Step 2: `pytest tests/test_companies.py` 실패 확인.
- [ ] Step 3: 구현.
- [ ] Step 4: 통과 확인, 전체 `pytest -q`.
- [ ] Step 5: 커밋 `feat: 국민연금 사업장 데이터로 회사 색인`.

### Task 2: 색인 내려받기 CLI + 월간 워크플로

**Files:**
- Modify: `collector/companies.py` (`download() -> str`, `main()`)
- Create: `.github/workflows/companies.yml`, `data/companies.json`(첫 생성)

**Interfaces:**
- `python -m collector.companies [--out data/companies.json] [--csv 파일]` — 다운로드: `GET https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?publicDataPk=15083277&publicDataDetailPk=uddi:95cfb15f-c82b-43ad-acb2-93379d9ba82a&fileDetailSn=1` → JSON의 `atchFileId` → `GET https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=...&fileDetailSn=1` (cp949 CSV, 약 115MB).
- 워크플로: 매월 26일 01:00 UTC + 수동 실행. 색인 생성 → 바뀌었으면 커밋·푸시(`data: 회사 색인 YYYY-MM`). Actions(해외)에서 받기가 막히면 Mac LaunchAgent로 옮기는 것은 이 태스크에서 확인 후 결정.

- [ ] Step 1: 로컬에서 실행해 `data/companies.json` 생성, 크기(목표 2MB 이하)와 회사 수 기록.
- [ ] Step 2: 워크플로 작성, 푸시 후 수동 실행으로 Actions에서 다운로드되는지 확인.
- [ ] Step 3: 커밋 `feat: 회사 색인 월간 갱신`.

### Task 3: 점핏 출처 (`collector/sources/jumpit.py`)

**Files:**
- Create: `collector/sources/jumpit.py`, `tests/test_jumpit.py`, `tests/fixtures/jumpit_list.json`, `tests/fixtures/jumpit_detail_*.json`(실데이터에서 저장)
- Modify: `collector/models.py`(Job에 `employees: int|None`, `avg_salary: int|None`, `perks: list[str]|None`, `company_tags: list[str]|None`), `collector/rules.py`(`private` 섹션 읽기), `config/rules.yml`, `collector/sources/__init__.py`

**Interfaces:**
- Consumes: Task 1 `lookup`, `qualifies`, 색인 경로 상수 `COMPANIES_PATH = ROOT/"data"/"companies.json"`(테스트에서 바꿔 끼움).
- Produces: `fetch(session, rules, today, prev) -> FetchResult` — `cursor`는 색인 `month`. `prev.cursor != month`면 `known_ids`·`rejected`를 무시하고 전부 다시 판정.
  - Job: `id="jumpit:{id}"`, `source="jumpit"`, `kind="job"`, `org=companyName`, `url="https://jumpit.saramin.co.kr/position/{id}"`, `posted_at`=상세 `publishedAt` 날짜(아는 공고는 None → 저장분 유지), `deadline`=`alwaysOpen`이면 None 아니면 `closedAt` 날짜, `job=jobCategory`, `career`=`newcomer`면 "신입"(최대 경력>0이면 "신입/경력"), 아니면 `"경력 {min}~{max}년"`, `region=locations` 첫 항목.
  - 통과 시 `employees`/`avg_salary`(색인), `company_tags`(통과 태그), `perks`(문구로 찾은 것, 없으면 `[]` — 상세 확인 표시).
  - 4.5일제 문구: `4.5일`, `주 4.5일`, `주4일`, `주 4일`, `주4일제` → "4.5일제" 또는 "주4일제".
  - 색인 파일 없으면 `SourceError("회사 색인 없음")`.

- [ ] Step 1: 픽스처 저장(목록 1페이지 일부 + 통과·탈락·4.5일제 상세 각 1개 이상; 4.5일제 실공고가 없으면 상세 하나의 `welfares`를 고친 픽스처).
- [ ] Step 2: 테스트 — `test_parse_list_fields`, `test_pass_by_pension`, `test_pass_by_tag`, `test_pass_by_perk_text`, `test_reject_small_company`, `test_known_not_refetched`, `test_month_change_rejudges`, `test_detail_failure_undecided`, `test_missing_index_is_source_error`.
- [ ] Step 3: 실패 확인 → 구현 → 통과, 전체 `pytest -q`.
- [ ] Step 4: 커밋 `feat: 점핏 출처`.

### Task 4: 수집 연결 (`main.py`, `store.py`)

**Files:** Modify `collector/main.py`, `collector/store.py`; Test `tests/test_main.py`, `tests/test_store.py`

**Interfaces:**
- 아는 공고 조건: `it_fields`나 `perks`가 None이 아닌 저장분(상세 확인을 마친 공고).
- merge: 새 Job의 `it_fields`, `perks`, `company_tags`, `posted_at`이 None이면 저장분 값을 이어받는다.

- [ ] Step 1: 테스트 — `test_jumpit_job_with_perks_is_known`, `test_perks_and_posted_at_carried_over`.
- [ ] Step 2: 실패 확인 → 구현 → 통과.
- [ ] Step 3: 실데이터로 `--only jumpit`을 임시 파일에 돌려 통과 건수·소요 시간 확인.
- [ ] Step 4: 커밋 `feat: 점핏 수집 연결`.

### Task 5: 화면

**Files:** Modify `site/logic.js`, `site/app.js`, `site/index.html`, `site/style.css`; Test `tests/logic.test.mjs`

**Interfaces:**
- 출처 선택 값: `all`, `public`(공공 전체: alio·gojobs·시험), `alio`, `gojobs`, `private`(jumpit, 이후 saramin), `exam`. `splitJobs`가 처리.
- 배지: `직원 1,200명`, `평균 6,100만(추정)`, 각 `company_tags`, 각 `perks`. 강조·검색 대상에 포함.
- `SOURCE_NAMES.jumpit = "점핏"`, 바닥글 출처에 점핏.

- [ ] Step 1: 테스트 — `splitJobs public은 jumpit 제외`, `private은 jumpit만`, `perks·company_tags 강조 대상`.
- [ ] Step 2: 실패 확인 → 구현 → 통과.
- [ ] Step 3: 커밋 `feat: 민간 기업 출처 보기와 회사 배지`.

### Task 6: 배포·확인

- [ ] 푸시 → 수집 워크플로 수동 실행 → 성공 확인.
- [ ] 배포된 페이지에서 점핏 카드·배지·"공공 전체" 보기 확인(헤드리스 크롬).
- [ ] README 출처 표·일정에 점핏·회사 색인 추가, 커밋.
