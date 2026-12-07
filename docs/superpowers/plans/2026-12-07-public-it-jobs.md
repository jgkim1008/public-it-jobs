# 공공 IT 채용 공고 모음 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 매일 07:00 KST에 공공 부문 IT 채용 공고와 공무원 공채 시험 공고 4개 출처를 모아 `data/jobs.json`에 합치고, GitHub Pages 정적 페이지로 보여준다.

**Architecture:** Python 수집기(`collector/`)가 출처별 모듈로 목록 HTML을 파싱 → `store.merge`가 이전 JSON과 합치고 정리 → GitHub Actions가 커밋하고 `site/` + `data/jobs.json`을 Pages로 배포한다. 프런트는 빌드 없는 HTML/JS이고, 순수 로직은 `site/logic.js`에 두어 `node --test`로 검증한다.

**Tech Stack:** Python 3.12, requests, beautifulsoup4, PyYAML, pytest / 순수 HTML·CSS·JS(ES modules), node --test / GitHub Actions, GitHub Pages(`build_type=workflow`)

**Spec:** `docs/superpowers/specs/2026-12-07-public-it-jobs-design.md`

## Global Constraints

- 저장소: `jgkim1008/public-it-jobs`, **public**. 비밀값은 커밋하지 않는다.
- 일정: `cron: '0 22 * * *'`(= 07:00 KST) + `workflow_dispatch`
- 날짜 계산은 모두 `zoneinfo.ZoneInfo("Asia/Seoul")` 기준이다(러너는 UTC).
- HTTP: 요청 사이 1초 지연, 타임아웃 20초, User-Agent `Mozilla/5.0 (compatible; public-it-jobs/1.0)`. 응답은 항상 `r.content.decode("utf-8", errors="replace")`로 디코딩한다(`r.text` 금지, 한글 인코딩 추측 오류 방지).
- 파싱한 모든 텍스트(제목·기관 등)는 연속 공백을 한 칸으로 합치고 앞뒤 공백을 지운다(잡알리오 제목에 이중 공백이 있음).
- 저장 날짜 형식: `YYYY-MM-DD` 문자열. 시각은 ISO 8601에 `+09:00`.
- 어떤 출처가 실패해도 그 출처의 기존 공고는 유지한다. 모든 출처가 실패하면 종료 코드는 1이다.
- 조건에 안 맞는 공고를 숨기지 않는다. 강조만 한다.
- 프런트에 외부 라이브러리를 쓰지 않는다. localStorage 접근은 모두 try/catch로 감싼다.

## Review Focus

1. **NEW 판정 시점:** 07:00 실행 전에 열어도 전날 수집분의 NEW가 보여야 한다. NEW는 브라우저의 오늘이 아니라 `first_seen == updated_at의 KST 날짜`로 판정한다 → Task 7 `isNew` 테스트
2. **출처 정상 판정:** 시험 공고 출처는 그날 합격자·면접 안내만 있어 필터 후 0건일 수 있다. 이건 정상이다. `ok`는 *파싱된 원본 행 수* > 0 기준이고, 필터 후 건수는 `count`로 따로 둔다 → Task 6 `test_exam_source_all_filtered_is_ok`
3. **키워드 오탐:** `개발`이 기관명(한국자활복지개발원, 도시개발공사)에, `보안`이 보안검색·보안경비에 걸리면 안 된다. 제외 구문을 지운 뒤 키워드를 검사한다 → Task 2 `test_is_it_exclusions`
4. **마감일 없는 항목의 보존 기간:** 상시 공고와 시험 공고는 deadline이 null이라 영원히 남을 수 있다. `posted_at`(없으면 `first_seen`)이 60일 지나면 삭제한다 → Task 6 `test_prune_null_deadline`
5. **실패한 출처가 데이터를 지우는 경우:** 한 출처가 예외를 던져도 그 출처의 이전 공고와 `first_seen`이 그대로 남아야 한다 → Task 6 `test_failed_source_keeps_old`

---

## 파일 구조

```
public-it-jobs/
  pyproject.toml                 # 의존성, pytest 설정
  config/rules.yml               # IT 키워드/제외 구문, 시험 포함/제외 단어
  collector/
    __init__.py
    models.py                    # Job, FetchResult, SourceError
    rules.py                     # Rules, load_rules, is_it, is_exam_notice, guess_career
    http.py                      # make_session, get_html, post_html
    dates.py                     # today_kst, now_kst_iso, parse_date
    sources/__init__.py          # SOURCES 레지스트리
    sources/alio.py
    sources/gojobs.py
    sources/gosi_national.py
    sources/gosi_local.py
    store.py                     # merge, prune
    main.py                      # run(), CLI 진입점
  data/jobs.json                 # 수집 결과(Actions가 커밋)
  site/index.html, site/app.js, site/logic.js, site/style.css
  tests/fixtures/*.html          # ✅ 이미 저장됨(2026-12-07 실제 응답)
  tests/test_*.py, tests/logic.test.mjs
  .github/workflows/probe.yml    # Task 1 전용, Task 8에서 삭제
  .github/workflows/collect.yml
```

**이미 저장된 fixture** (`tests/fixtures/`):
- `alio_list.html`: `recruit.do?pageNo=1&detail_code=R600020&ing=2`, 10행
- `gojobs_list.html`: `apmList.do?menuNo=401&searchJobsecode=020&pageIndex=1`, 10행
- `gosi_national_list.html`: `oprut/RpaRpTestPbancLst.do`, 10행
- `gosi_local_list.html`: `klid/sihum/examgosi.do`, 10행(대기열 통과 후)
- `local_gate.html`: 지방직 대기열 첫 페이지(`nf_token`, form action 포함)

---

### Task 1: 저장소 생성 + 해외 접속 확인 (Actions probe)

설계 문서 7장의 위험 1번이다. 이 결과에 따라 이후 출처 구성이 달라지므로 **가장 먼저** 한다.

**Files:**
- Create: `.gitignore`(`__pycache__/`, `.venv/`, `.pytest_cache/`, `_site/`)
- Create: `.github/workflows/probe.yml`

- [ ] **Step 1: 원격 저장소 생성 및 push**

Run (`/Users/gimjungeon/work/public-it-jobs`에서):
```bash
gh repo create jgkim1008/public-it-jobs --public --source . --push
```
Expected: 저장소 URL 출력, 기존 docs 커밋 2개 + fixture 커밋이 push됨

- [ ] **Step 2: probe 워크플로 작성**

`workflow_dispatch` 전용 job 하나(ubuntu-latest). bash 단계에서 아래 4개를 `curl -sL -m 30 -A "Mozilla/5.0"`로 요청하고, 각각 `http_code`, `size_download`, 핵심 마커 개수를 출력한다:

| 출처 | URL | 마커(grep -c) |
|---|---|---|
| alio | `https://job.alio.go.kr/recruit.do?pageNo=1&detail_code=R600020&ing=2` | `recruitview.do?idx=` |
| gojobs | `https://www.gojobs.go.kr/apmList.do?menuNo=401&searchJobsecode=020&pageIndex=1` | `fn_apmView('` |
| national | `https://gongmuwon.gosi.kr/oprut/RpaRpTestPbancLst.do` | `pstId=` |
| local | 쿠키 jar로 `https://local.gosi.go.kr/klid/main/main.do` GET → `action="..."`과 `nf_token` 추출 → 그 action에 `nf_token` POST → `https://local.gosi.go.kr/klid/sihum/examgosi.do` GET | `fn_view('` |

마커가 0인 출처가 하나라도 있으면 job을 실패로 끝낸다(`exit 1`).

- [ ] **Step 3: 커밋·push 후 실행하고 결과 확인**

```bash
git add .gitignore .github/workflows/probe.yml && git commit -m "ci: 해외 IP 접속 확인용 probe 워크플로" && git push
gh workflow run probe.yml && sleep 5 && gh run watch "$(gh run list --workflow=probe.yml -L1 --json databaseId -q '.[0].databaseId')" --exit-status
gh run view --log "$(gh run list --workflow=probe.yml -L1 --json databaseId -q '.[0].databaseId')" | grep -E "alio|gojobs|national|local"
```
Expected: 4개 출처 모두 200이고 마커 ≥ 1

- [ ] **Step 4: 판정**

- 4개 모두 통과하면 Task 2로 간다.
- 막힌 출처가 있으면 **멈추고 사용자에게 보고**한다. 어느 출처가 어떤 응답을 받았는지 알리고, 설계 문서 4장의 대비책(그 출처만 Mac launchd에서 수집 후 push)으로 갈지 확인받는다. 이 계획의 나머지는 출처 모듈 단위라 대비책을 택해도 그대로 쓴다.

---

### Task 2: 프로젝트 골격, 모델, 규칙

**Files:**
- Create: `pyproject.toml`, `config/rules.yml`, `collector/__init__.py`, `collector/models.py`, `collector/rules.py`, `collector/dates.py`
- Test: `tests/test_rules.py`, `tests/test_dates.py`

**Interfaces:**
- Produces:
  - `models.Job` (dataclass): `id: str, source: str, kind: str ("job"|"exam"), org: str, title: str, url: str, posted_at: str|None, deadline: str|None, job: str|None=None, career: str|None=None, region: str|None=None, employment: str|None=None, first_seen: str|None=None`, 그리고 `to_dict() -> dict`, `Job.from_dict(d) -> Job`
    - `employment`(정규직/비정규직 등)는 스펙 6.4 표에 없지만 잡알리오 목록에 있는 값이라 추가한다(구현 측 결정).
  - `models.FetchResult` (dataclass): `jobs: list[Job]`(필터 후), `raw_count: int`(파싱된 원본 행 수)
  - `models.SourceError(Exception)`
  - `rules.Rules` (dataclass): `it_keywords, it_exclude, exam_include, exam_exclude: list[str]`
  - `rules.load_rules(path: Path) -> Rules`
  - `rules.is_it(text: str, rules: Rules) -> bool`: `it_exclude`의 구문을 text에서 모두 지운 뒤, `it_keywords` 중 하나라도 부분 문자열로 있으면 True(대소문자 구분)
  - `rules.is_exam_notice(title: str, rules: Rules) -> bool`: `is_it(title)`이면 True. 아니면 `exam_include` 중 하나가 있고 `exam_exclude`는 하나도 없을 때 True
  - `rules.guess_career(title: str) -> str|None`: "신입"과 "경력"이 둘 다 있으면 "신입/경력", "경력"만 있으면 "경력", "신입"만 있으면 "신입", 둘 다 없으면 None
  - `dates.today_kst() -> date`, `dates.now_kst_iso() -> str`, `dates.parse_date(s: str) -> str|None`: `"2026.12.07"`, `"2026.11.30."`, `"2026-12-07"`, `"26.12.20"`(앞에 20을 붙임)을 `"YYYY-MM-DD"`로 바꾼다. 형식이 맞지 않으면 None

`config/rules.yml` 초기값:
```yaml
it_keywords: [전산, 정보보호, 정보보안, 정보화, 정보통신, 정보기술, IT, SW, 소프트웨어, 개발, 데이터, 빅데이터, AI, 인공지능, 클라우드, 네트워크, 시스템, 보안, 방송통신]
it_exclude: [개발원, 개발공사, 개발공단, 도시개발, 지역개발, 개발제한, 보안검색, 보안경비, 시설보안, 보안요원, 시스템에어컨, 냉난방시스템]
exam_include: [계획 공고, 시험계획, 시행계획, 시험 공고, 임용시험, 채용시험, 일정 공고, 사전 공고]
exam_exclude: [합격자, 성적, 이의, 면접, 포기, 장소, 가산점, 신체검사, 부처배치, 채용후보자, 편의제공]
```

- [ ] **Step 1: `pyproject.toml` 작성**

의존성: `requests`, `beautifulsoup4`, `PyYAML`. dev 의존성: `pytest`. `[tool.pytest.ini_options] testpaths=["tests"]`. 확인:
```bash
python3.12 -m venv .venv && .venv/bin/pip install -e '.[dev]'
```

- [ ] **Step 2: 실패하는 테스트 작성** (`tests/test_rules.py`, `tests/test_dates.py`)

```python
R = load_rules(Path("config/rules.yml"))

def test_is_it_positive():
    assert is_it("2026년 한국전력공사 전산직 신입 채용", R)
    assert is_it("정보보호 전문임기제 공무원 채용", R)
    assert is_it("한국자활복지개발원 전산 담당 채용", R)   # 기관명의 '개발'은 지워지고 '전산'으로 판정

def test_is_it_exclusions():
    assert not is_it("2026년 제4차 한국자활복지개발원 직원채용 공고", R)
    assert not is_it("인천도시개발공사 시설직 채용", R)
    assert not is_it("공항 보안검색요원 채용", R)
    assert not is_it("서울교육대학교 대학회계시설관리직(경비원) 채용 모집 공고", R)

def test_is_exam_notice():
    assert is_exam_notice("2027년도 국가공무원 공개경쟁채용시험 등 일정 공고", R)
    assert is_exam_notice("2027년도 우정9급(계리) 공무원 공개경쟁채용시험 일정 등 사전 공고", R)
    assert is_exam_notice("2026년도 제4회 전남광주통합특별시 지방공무원 경력경쟁임용시험(농업, 수산) 계획 공고", R)
    assert not is_exam_notice("2026년 제2회 대전광역시 지방공무원 공개(경력)경쟁 임용 필기시험 합격자 발표 및 인성검사·면접시험 시행계획 공고", R)
    assert not is_exam_notice("2026년도 국가공무원 7급 공개경쟁채용 면접시험 세부일정 및 응시자 준수사항 공고", R)
    assert not is_exam_notice("2026년 하반기 울산광역시 전입시험 안내", R)

def test_guess_career():
    assert guess_career("전문임기제공무원 경력경쟁채용시험 공고") == "경력"
    assert guess_career("신입 및 경력 채용") == "신입/경력"
    assert guess_career("직원 채용 공고") is None

def test_parse_date():
    assert parse_date("2026.12.07") == "2026-12-07"
    assert parse_date("2026.11.30.") == "2026-11-30"
    assert parse_date("26.12.20") == "2026-12-20"
    assert parse_date(" 2026-12-21 ") == "2026-12-21"
    assert parse_date("채용시까지") is None
```

- [ ] **Step 3: 실패 확인** — `.venv/bin/pytest -q` → ImportError로 FAIL

- [ ] **Step 4: `models.py`, `rules.py`, `dates.py`, `config/rules.yml` 구현** (위 Interfaces 그대로)

- [ ] **Step 5: 통과 확인** — `.venv/bin/pytest -q` → 모두 PASS

- [ ] **Step 6: 커밋** — `git add -A && git commit -m "feat: 공고 모델, IT/시험 판별 규칙, 날짜 파싱"`

---

### Task 3: HTTP 도우미 + 잡알리오 수집

**Files:**
- Create: `collector/http.py`, `collector/sources/__init__.py`(Task 5에서 완성), `collector/sources/alio.py`
- Test: `tests/test_alio.py`

**Interfaces:**
- Consumes: `Job`, `FetchResult`, `SourceError`, `Rules`, `parse_date`, `guess_career`
- Produces:
  - `http.make_session() -> requests.Session`: Global Constraints의 UA 설정
  - `http.get_html(session, url: str, params: dict|None=None) -> str`, `http.post_html(session, url: str, data: dict) -> str`: 요청 전 `time.sleep(DELAY)`(모듈 상수 `DELAY = 1.0`, 테스트에서 0으로 패치), 타임아웃 20초, 200이 아니거나 네트워크 오류면 `SourceError`, UTF-8 디코딩
  - 모든 출처 모듈 공통: `SOURCE: str`, `parse_list(html: str) -> list[Job]`(필터 없음, `first_seen=None`), `fetch(session, rules: Rules, today: date) -> FetchResult`
  - 모든 출처 공통 규칙: **1쪽에서 파싱된 행이 0개면 `SourceError("파싱 0건")`**

잡알리오 세부:
- 목록 URL: `https://job.alio.go.kr/recruit.do`, params `{"pageNo": n, "detail_code": "R600020", "ing": "2"}`(R600020 = NCS 정보통신, ing=2 = 진행중)
- 행: `name="idxs"` 체크박스가 있는 `<tr>`. 열 순서: 체크박스(idx) / 번호 / 제목(a) / 기관 / 지역 / 고용형태 / 공고일 `YYYY.MM.DD` / 마감 `YY.MM.DD` + D-n / 상태
- Job: `id=f"alio:{idx}"`, `kind="job"`, `url=f"https://job.alio.go.kr/recruitview.do?idx={idx}"`, `region`, `employment`, `career=guess_career(title)`
- 페이지: 1쪽부터 행이 10개 미만인 쪽이 나올 때까지, 최대 10쪽
- **필터: 키워드 필터를 쓰지 않는다.** NCS 정보통신 분류를 그대로 믿는다. 비IT로 보이는 공고(수도센터 등)도 섞이지만 "놓치지 않기"가 우선이다(구현 측 결정). 그래서 `FetchResult.jobs`는 파싱 결과 전체다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_alio_parse_fixture():
    jobs = alio.parse_list(Path("tests/fixtures/alio_list.html").read_text("utf-8"))
    assert len(jobs) == 10
    j = jobs[0]
    assert j.id == "alio:307820"
    assert j.title.startswith("한전KDN(주) 강원사업처 전력통신 업무보조원")
    assert (j.org, j.region, j.employment) == ("한전KDN", "강원", "비정규직")
    assert (j.posted_at, j.deadline) == ("2026-12-07", "2026-12-20")
    assert j.url == "https://job.alio.go.kr/recruitview.do?idx=307820"
    assert j.kind == "job" and j.source == "alio"

def test_alio_empty_page_raises(monkeypatch):
    # fetch가 0행 HTML을 받으면 SourceError
    monkeypatch.setattr(alio, "get_html", lambda *a, **k: "<html></html>")
    with pytest.raises(SourceError):
        alio.fetch(None, R, date(2026, 12, 7))

def test_alio_paginates_until_short_page(monkeypatch):
    full = Path("tests/fixtures/alio_list.html").read_text("utf-8")
    pages = iter([full, full, "<html></html>"])
    calls = []
    monkeypatch.setattr(alio, "get_html", lambda s, url, params=None: (calls.append(params["pageNo"]), next(pages))[1])
    res = alio.fetch(None, R, date(2026, 12, 7))
    assert calls == [1, 2, 3] and res.raw_count == 20
```
(첫 번째 행의 idx가 fixture와 다르면 fixture의 첫 `name="idxs"` 값을 확인해 고친다. 같은 idx가 두 번 나오면 하나로 합친다.)

- [ ] **Step 2: 실패 확인** — `.venv/bin/pytest tests/test_alio.py -q` → FAIL
- [ ] **Step 3: `http.py`, `sources/alio.py` 구현** (BeautifulSoup, `html.parser`)
- [ ] **Step 4: 통과 확인** — PASS
- [ ] **Step 5: 커밋** — `git commit -am "feat: 잡알리오 정보통신 공고 수집"`(새 파일은 add)

---

### Task 4: 나라일터 수집

**Files:**
- Create: `collector/sources/gojobs.py`
- Test: `tests/test_gojobs.py`

**Interfaces:**
- Consumes: Task 3의 공통 출처 인터페이스, `is_it`, `guess_career`
- Produces: `gojobs.SOURCE = "gojobs"`, `parse_list`, `fetch`

세부:
- 목록 URL: `https://www.gojobs.go.kr/apmList.do`, params `{"menuNo": "401", "searchJobsecode": "020", "pageIndex": n}`
- 행: `href="javascript:fn_apmView('020', '<번호>')"` 링크를 가진 `<tr>`. 열 순서: 번호 / 제목 셀(앞에 기관유형 아이콘 `img alt` = 국가·지자체·교육·공공, 그다음 링크) / 기관 / 공고일 / 마감일 / 조회수
- Job: `id=f"gojobs:{번호}"`, `kind="job"`, `url=f"https://www.gojobs.go.kr/apmView.do?empmnsn={번호}"`, `job=<아이콘 alt>`(기관유형), `career=guess_career(title)`
- 필터: `is_it(f"{title} {org}", rules)`
- 페이지 중단 규칙: 1쪽부터 시작한다. 한 쪽의 **모든 행**의 `posted_at`이 `today - 14일`보다 이르면 멈춘다. 최대 15쪽. 매일 돌기 때문에 14일이면 하루 이틀 실패해도 놓치지 않는다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_gojobs_parse_fixture():
    jobs = gojobs.parse_list(Path("tests/fixtures/gojobs_list.html").read_text("utf-8"))
    assert len(jobs) == 10
    j = next(x for x in jobs if x.id == "gojobs:401367")
    assert j.title == "경제사회노동위원회 전문임기제공무원 경력경쟁채용시험 공고(대변인, 가급)"
    assert (j.org, j.job, j.career) == ("경제사회노동위원회", "국가", "경력")
    assert (j.posted_at, j.deadline) == ("2026-12-07", "2026-12-21")
    assert j.url == "https://www.gojobs.go.kr/apmView.do?empmnsn=401367"

def test_gojobs_filters_non_it(monkeypatch):
    html = Path("tests/fixtures/gojobs_list.html").read_text("utf-8")
    monkeypatch.setattr(gojobs, "get_html", lambda *a, **k: html)
    res = gojobs.fetch(None, R, date(2026, 12, 30))  # 14일 넘게 지난 날짜 → 1쪽 후 중단
    assert res.raw_count == 10 and res.jobs == []   # fixture 10건은 모두 비IT

def test_gojobs_stops_on_old_page(monkeypatch):
    html = Path("tests/fixtures/gojobs_list.html").read_text("utf-8")
    calls = []
    monkeypatch.setattr(gojobs, "get_html", lambda s, u, params=None: (calls.append(params["pageIndex"]), html)[1])
    gojobs.fetch(None, R, date(2026, 12, 7))
    assert calls == list(range(1, 16))   # 최근 공고만 있는 쪽이 반복되면 최대 15쪽에서 멈춤
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: `sources/gojobs.py` 구현**
- [ ] **Step 4: 통과 확인** → PASS
- [ ] **Step 5: 커밋** — `git commit -m "feat: 나라일터 IT 공고 수집"`

---

### Task 5: 국가직·지방직 공채 시험 공고 수집

**Files:**
- Create: `collector/sources/gosi_national.py`, `collector/sources/gosi_local.py`
- Modify: `collector/sources/__init__.py`
- Test: `tests/test_gosi.py`

**Interfaces:**
- Consumes: Task 3의 공통 출처 인터페이스, `is_exam_notice`, `post_html`
- Produces:
  - `gosi_national.SOURCE = "gosi_national"`, `gosi_local.SOURCE = "gosi_local"`, 각각 `parse_list`, `fetch`
  - `gosi_local.pass_gate(session) -> None`: 대기열 통과. 실패하면 `SourceError`
  - `sources.SOURCES: dict[str, Callable[[Session, Rules, date], FetchResult]]`. 순서는 `alio`, `gojobs`, `gosi_national`, `gosi_local`

국가직 세부:
- 목록 URL: `https://gongmuwon.gosi.kr/oprut/RpaRpTestPbancLst.do`(1쪽만. 매일 돌기 때문에 최근 10건이면 충분하다)
- 항목: `<ul class="tbody ...">` 하나가 1건이다. 첫 두 개의 숨김 `<li style='display: none;'>`이 pstId와 제목이다. `data-title="시험종류"`인 li가 시험종류(예: "7급 공채"), `li.datetime`이 게시일 `YYYY-MM-DD`다.
- Job: `id=f"gosi_national:{pstId}"`, `kind="exam"`, `org="인사혁신처"`, `job=<시험종류>`, `deadline=None`, `url=f"https://gongmuwon.gosi.kr/oprut/RpaRpTestPbancDtl.do?pstId={pstId}"`(GET으로 열리는 것 확인함)
- 필터: `is_exam_notice(title)`

지방직 세부:
- `pass_gate`: `GET https://local.gosi.go.kr/klid/main/main.do` → HTML에서 `<form id="nfForm" action="...">`과 `name="nf_token" value="..."` 추출 → `POST https://local.gosi.go.kr{action}`에 `{"nf_token": token}`. 같은 session(쿠키 유지)
- 목록 URL: `https://local.gosi.go.kr/klid/sihum/examgosi.do`(1쪽)
- 행: `fn_view('<년도>','<기관코드>','<seq>', ...)` 링크를 가진 `<tr>`. 열 순서: 번호 / 시행기관 / 제목(a의 title 속성 또는 텍스트) / 첨부 / 공고일 `YYYY.MM.DD.` / 조회수
- Job: `id=f"gosi_local:{년도}-{기관코드}-{seq}"`, `kind="exam"`, `org=<시행기관>`, `deadline=None`, `url=f"https://local.gosi.go.kr/klid/sihum/examgosiView.do?strOperOrgCd={기관코드}&strSeq={seq}&strClass=1&strOperYy={년도}"`(새 세션 GET으로 열리는 것 확인함)
- 필터: `is_exam_notice(title)`

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_national_parse_fixture():
    jobs = gosi_national.parse_list(read("gosi_national_list.html"))
    assert len(jobs) == 10
    j = next(x for x in jobs if x.id == "gosi_national:4984")
    assert j.title == "2027년도 공직적격성평가(PSAT) 시험계획 공고"
    assert (j.posted_at, j.kind, j.deadline) == ("2026-11-05", "exam", None)
    assert j.url == "https://gongmuwon.gosi.kr/oprut/RpaRpTestPbancDtl.do?pstId=4984"

def test_national_filter(monkeypatch):
    monkeypatch.setattr(gosi_national, "get_html", lambda *a, **k: read("gosi_national_list.html"))
    ids = {j.id for j in gosi_national.fetch(None, R, date(2026, 12, 7)).jobs}
    assert {"gosi_national:4984", "gosi_national:4836", "gosi_national:4986", "gosi_national:4985"} <= ids
    assert not ids & {"gosi_national:4989", "gosi_national:4987", "gosi_national:4982", "gosi_national:4975", "gosi_national:4835"}

def test_local_parse_fixture():
    jobs = gosi_local.parse_list(read("gosi_local_list.html"))
    assert len(jobs) == 10
    j = jobs[0]
    assert j.id == "gosi_local:2026-22-4075"
    assert j.org == "전라남도" and j.posted_at == "2026-11-30"
    assert j.title.endswith("경력경쟁임용시험(농업, 수산) 계획 공고")
    assert j.url == "https://local.gosi.go.kr/klid/sihum/examgosiView.do?strOperOrgCd=22&strSeq=4075&strClass=1&strOperYy=2026"

def test_local_gate_posts_token(monkeypatch):
    posted = {}
    monkeypatch.setattr(gosi_local, "get_html", lambda s, u, params=None: read("local_gate.html") if "main.do" in u else read("gosi_local_list.html"))
    monkeypatch.setattr(gosi_local, "post_html", lambda s, u, data: posted.update(url=u, data=data) or "")
    res = gosi_local.fetch(None, R, date(2026, 12, 7))
    assert posted["url"].startswith("https://local.gosi.go.kr/klid/main/main.do;KLID_SESSIONID=")
    assert posted["data"]["nf_token"]
    assert res.raw_count == 10
    assert "gosi_local:2026-22-4075" in {j.id for j in res.jobs}

def test_gate_without_token_raises(monkeypatch):
    monkeypatch.setattr(gosi_local, "get_html", lambda *a, **k: "<html></html>")
    with pytest.raises(SourceError):
        gosi_local.pass_gate(None)
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: 두 모듈과 `sources/__init__.py` 구현**
- [ ] **Step 4: 통과 확인** → PASS
- [ ] **Step 5: 실제 접속 스모크 테스트(로컬)**

```bash
.venv/bin/python -c "
from collector.http import make_session; from collector.rules import load_rules; from collector.dates import today_kst
from collector.sources import SOURCES; from pathlib import Path
s=make_session(); r=load_rules(Path('config/rules.yml'))
for n,f in SOURCES.items(): res=f(s,r,today_kst()); print(n,res.raw_count,len(res.jobs))"
```
Expected: 4줄, 모두 `raw_count ≥ 1`

- [ ] **Step 6: 커밋** — `git commit -m "feat: 국가직·지방직 공채 시험 공고 수집"`

---

### Task 6: 합치기·정리(store) + 실행 진입점(main)

**Files:**
- Create: `collector/store.py`, `collector/main.py`
- Test: `tests/test_store.py`, `tests/test_main.py`

**Interfaces:**
- Consumes: `Job`, `FetchResult`, `SOURCES`, `load_rules`, `make_session`, `today_kst`, `now_kst_iso`
- Produces:
  - `store.merge(old: dict|None, results: dict[str, FetchResult|Exception], today: date, now_iso: str) -> dict`
  - `store.prune(jobs: list[Job], today: date) -> list[Job]`
  - `main.run(data_path: Path, rules_path: Path, today: date|None=None, sources: dict|None=None) -> int`: 종료 코드를 반환한다. `python -m collector.main`은 `data/jobs.json`과 `config/rules.yml`로 실행하고 `sys.exit(run(...))`
  - 출력 JSON 형태(프런트가 사용):
    ```json
    {"updated_at": "2026-12-08T07:02:11+09:00",
     "sources": {"alio": {"ok": true, "raw_count": 40, "count": 40, "error": null}, ...},
     "jobs": [ Job.to_dict(), ... ]}
    ```

merge 규칙:
1. `old["jobs"]`를 `id`로 색인한다.
2. 성공한 출처(`FetchResult`): 새 공고마다 `first_seen = old의 first_seen`(있으면), 없으면 `today.isoformat()`. 새 값으로 필드를 덮어쓴다. **이번에 안 보인 이전 공고는 유지**한다(나라일터는 최근 쪽만 보기 때문). `sources[name] = {ok: True, raw_count, count: len(res.jobs), error: None}`
3. 실패한 출처(`Exception`): 그 출처의 이전 공고를 모두 유지한다. `sources[name] = {ok: False, raw_count: 0, count: <유지된 건수>, error: str(e)}`
4. `prune` 후 `deadline`(없으면 `posted_at`) 오름차순으로 정렬한다. `updated_at = now_iso`

prune 규칙:
- `deadline`이 있으면 `deadline < today - 30일`일 때 삭제
- `deadline`이 없으면 `(posted_at or first_seen) < today - 60일`일 때 삭제

main 규칙:
- 각 출처를 순서대로 호출한다. `SourceError`든 다른 예외든 잡아서 results에 넣는다(한 출처가 다른 출처를 막지 않는다).
- 결과 JSON을 `ensure_ascii=False, indent=1`로 쓴다.
- 모든 출처가 실패하면 파일은 쓰되 반환값은 1이다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
T = date(2026, 12, 8)
def job(id, src="alio", **kw): return Job(id=id, source=src, kind="job", org="o", title="t", url="u", posted_at="2026-12-01", deadline="2026-12-20", **kw)

def test_new_job_gets_first_seen_today():
    out = merge(None, {"alio": FetchResult([job("alio:1")], 1)}, T, "2026-12-08T07:00:00+09:00")
    assert out["jobs"][0]["first_seen"] == "2026-12-08"

def test_existing_job_keeps_first_seen():
    old = {"jobs": [job("alio:1", first_seen="2026-12-01").to_dict()]}
    out = merge(old, {"alio": FetchResult([job("alio:1")], 1)}, T, "x")
    assert out["jobs"][0]["first_seen"] == "2026-12-01"

def test_unseen_old_job_kept():
    old = {"jobs": [job("gojobs:9", src="gojobs", first_seen="2026-12-01").to_dict()]}
    out = merge(old, {"gojobs": FetchResult([], 10)}, T, "x")
    assert [j["id"] for j in out["jobs"]] == ["gojobs:9"]

def test_failed_source_keeps_old():
    old = {"jobs": [job("alio:1", first_seen="2026-11-30").to_dict()]}
    out = merge(old, {"alio": SourceError("timeout")}, T, "x")
    assert out["jobs"][0]["first_seen"] == "2026-11-30"
    assert out["sources"]["alio"] == {"ok": False, "raw_count": 0, "count": 1, "error": "timeout"}

def test_exam_source_all_filtered_is_ok():
    out = merge(None, {"gosi_local": FetchResult([], 10)}, T, "x")
    assert out["sources"]["gosi_local"] == {"ok": True, "raw_count": 10, "count": 0, "error": None}

def test_prune_deadline():
    keep = job("a", deadline="2026-11-08"); drop = job("b", deadline="2026-11-07")
    assert [j.id for j in prune([keep, drop], T)] == ["a"]

def test_prune_null_deadline():
    keep = job("a", deadline=None, posted_at="2026-10-09"); drop = job("b", deadline=None, posted_at="2026-10-08")
    assert [j.id for j in prune([keep, drop], T)] == ["a"]

def test_run_all_fail_returns_1(tmp_path):
    def boom(*a): raise SourceError("x")
    code = run(tmp_path / "jobs.json", Path("config/rules.yml"), T, sources={"alio": boom, "gojobs": boom})
    assert code == 1 and json.loads((tmp_path / "jobs.json").read_text())["sources"]["alio"]["ok"] is False

def test_run_partial_fail_returns_0(tmp_path):
    def boom(*a): raise RuntimeError("파서 깨짐")
    good = lambda *a: FetchResult([job("alio:1")], 1)
    assert run(tmp_path / "jobs.json", Path("config/rules.yml"), T, sources={"alio": good, "gojobs": boom}) == 0
```

- [ ] **Step 2: 실패 확인** → FAIL
- [ ] **Step 3: `store.py`, `main.py` 구현**
- [ ] **Step 4: 통과 확인** — `.venv/bin/pytest -q` 전체 PASS
- [ ] **Step 5: 실제 실행으로 초기 데이터 생성**

Run: `.venv/bin/python -m collector.main && python3 -c "import json;d=json.load(open('data/jobs.json'));print(d['sources']);print(len(d['jobs']))"`
Expected: 4개 출처 모두 `ok: True`, jobs ≥ 1

- [ ] **Step 6: 커밋** — `git add -A && git commit -m "feat: 수집 결과 합치기·정리와 실행 진입점, 초기 데이터"`

---

### Task 7: 웹 화면

**Files:**
- Create: `site/logic.js`, `site/app.js`, `site/index.html`, `site/style.css`
- Test: `tests/logic.test.mjs`

**Interfaces:**
- Consumes: Task 6의 JSON 형태(배포 시 `site/jobs.json`으로 복사됨, Task 8)
- Produces (`site/logic.js`, ES module export):
  - `runDate(updatedAt: string) -> string`: ISO 문자열의 KST 날짜 `YYYY-MM-DD`(문자열 앞 10자. 저장값이 이미 +09:00이다)
  - `isNew(job, updatedAt) -> boolean`: `job.first_seen === runDate(updatedAt)`
  - `dday(deadline: string|null, today: string) -> number|null`: 마감일 − 오늘(일). null이면 null
  - `parseKeywords(input: string) -> string[]`: 쉼표·공백으로 나누고, 빈 값을 빼고, 중복을 없앤다
  - `matchKeywords(job, keywords: string[]) -> string[]`: `title, org, job, region, career, employment`를 이은 텍스트에 들어 있는 키워드(대소문자 무시)
  - `sortJobs(jobs, today: string) -> jobs`: `kind==="job"`이면서 마감 안 된 것은 마감일 오름차순, 그다음 deadline null(상시). 시험(`exam`)은 별도 목록이라 정렬 대상이 아니다.
  - `splitJobs(jobs, {showClosed, source, query}, today) -> {jobs: [...], exams: [...]}`: `kind`로 나눈다. `showClosed=false`면 `deadline < today`인 채용 공고를 뺀다. `source`는 `"all"|"alio"|"gojobs"|"exam"`. `query`는 텍스트 포함 검색. exams는 `posted_at` 내림차순

화면 (스펙 6.5와 같음):
- 상단: 마지막 수집 시각, 새 공고 수(`isNew` 개수), 출처별 상태 칩. 출처 표시명: `alio`=잡알리오, `gojobs`=나라일터, `gosi_national`=국가직 시험, `gosi_local`=지방직 시험. 칩은 `ok`이면 "✓ {count}건"이고, `ok=false`면 빨간 경고 배너에 "{출처} 수집 실패: {error}". `updated_at`이 36시간보다 오래됐으면 "최근 수집이 멈췄어요" 경고도 띄운다.
- 강조 조건 입력란: `localStorage["highlight"]`에 저장한다(try/catch). 맞은 행은 강조 배경을 쓰고 맞은 키워드를 칩으로 보여준다.
- 필터: 출처 선택(전체/공기업/공무원 채용/공채 시험), "마감된 공고 보기" 체크, 검색어
- 목록 두 구역: "채용 공고"(NEW 배지, 기관·직무·신입/경력·지역·고용형태·D-day·원문 링크)와 "공채 시험 공고"(`시험` 배지, 기관, 시험종류, 공고일, 원문 링크). 링크는 `target="_blank" rel="noopener"`
- `fetch("jobs.json", {cache: "no-store"})`가 실패하면 오류 메시지를 보여준다.
- 색은 `:root` 토큰으로 정의하고 `prefers-color-scheme: dark`를 지원한다. 360px 폭에서 가로 스크롤이 없어야 한다.

- [ ] **Step 1: 실패하는 테스트 작성** (`tests/logic.test.mjs`, `node:test` + `node:assert/strict`)

```js
test("isNew uses run date, not browser date", () => {
  const u = "2026-12-08T07:02:11+09:00";
  assert.equal(isNew({ first_seen: "2026-12-08" }, u), true);
  assert.equal(isNew({ first_seen: "2026-12-07" }, u), false);
});
test("dday", () => {
  assert.equal(dday("2026-12-20", "2026-12-08"), 12);
  assert.equal(dday("2026-12-08", "2026-12-08"), 0);
  assert.equal(dday(null, "2026-12-08"), null);
});
test("parseKeywords", () => assert.deepEqual(parseKeywords(" 서울, 신입  정보처리기사,,서울"), ["서울", "신입", "정보처리기사"]));
test("matchKeywords case-insensitive over fields", () => {
  const j = { title: "전산(IT) 채용", org: "한국전력공사", region: "서울", career: "신입" };
  assert.deepEqual(matchKeywords(j, ["서울", "it", "경력"]), ["서울", "it"]);
});
test("splitJobs hides closed by default and separates exams", () => {
  const all = [
    { id: "a", kind: "job", deadline: "2026-12-07", source: "alio", title: "x" },
    { id: "b", kind: "job", deadline: "2026-12-10", source: "alio", title: "x" },
    { id: "c", kind: "job", deadline: null, source: "gojobs", title: "x" },
    { id: "d", kind: "exam", deadline: null, posted_at: "2026-11-05", source: "gosi_national", title: "x" },
  ];
  const r = splitJobs(all, { showClosed: false, source: "all", query: "" }, "2026-12-08");
  assert.deepEqual(r.jobs.map(j => j.id), ["b", "c"]);
  assert.deepEqual(r.exams.map(j => j.id), ["d"]);
});
```

- [ ] **Step 2: 실패 확인** — `node --test tests/` → FAIL
- [ ] **Step 3: `site/logic.js` 구현** → `node --test tests/` PASS
- [ ] **Step 4: `index.html`, `app.js`, `style.css` 구현**
- [ ] **Step 5: 로컬 확인** — `cp data/jobs.json site/jobs.json && python3 -m http.server -d site 8000`으로 연다. 확인할 것: 상단 상태 4개, 두 구역, 강조 입력 후 새로고침해도 유지, 360px 폭. 확인 후 `site/jobs.json`은 지운다(`.gitignore`에 `site/jobs.json` 추가).
- [ ] **Step 6: 커밋** — `git add -A && git commit -m "feat: 공고 목록 웹 화면"`

---

### Task 8: 매일 수집 + Pages 배포 워크플로

**Files:**
- Create: `.github/workflows/collect.yml`
- Delete: `.github/workflows/probe.yml`
- Create: `README.md`(짧게: 무엇인지, 페이지 주소, 수동 실행 방법, 키워드 수정 위치 `config/rules.yml`)

**collect.yml 구성:**
- `on`: `schedule: [{cron: '0 22 * * *'}]`, `workflow_dispatch`
- `permissions`: `contents: write`, `pages: write`, `id-token: write`
- `concurrency`: `group: collect`, `cancel-in-progress: false`
- job `collect`:
  1. checkout → setup-python 3.12(pip 캐시) → `pip install -e .`
  2. `python -m collector.main` (종료 코드가 1이면 job 실패 → GitHub이 실패 메일을 보냄. 이후 단계는 건너뛰므로 지난 페이지가 그대로 남는다)
  3. `data/jobs.json`이 바뀌었으면 `github-actions[bot]`으로 커밋하고 push(`git diff --quiet || ...`)
  4. `_site` 만들기: `cp -r site _site && cp data/jobs.json _site/jobs.json`
  5. `actions/upload-pages-artifact@v3`(path `_site`) → 같은 job 또는 다음 job에서 `actions/deploy-pages@v4`(environment `github-pages`)
- Python 테스트(`pytest -q`)와 `node --test tests/`는 수집 전에 실행한다. 테스트가 깨지면 배포하지 않는다.

- [ ] **Step 1: Pages 소스를 Actions로 설정**

Run: `gh api -X POST repos/jgkim1008/public-it-jobs/pages -f build_type=workflow`
Expected: 201(이미 켜져 있으면 409 → `gh api -X PUT ... -f build_type=workflow`)

- [ ] **Step 2: 워크플로 작성, probe 삭제, README 작성 후 커밋·push**

```bash
git rm .github/workflows/probe.yml && git add -A && git commit -m "ci: 매일 07시 수집 및 Pages 배포" && git push
```

- [ ] **Step 3: 수동 실행 후 성공 확인**

```bash
gh workflow run collect.yml && sleep 5 && gh run watch "$(gh run list --workflow=collect.yml -L1 --json databaseId -q '.[0].databaseId')" --exit-status
```
Expected: 성공 종료

- [ ] **Step 4: 배포된 페이지 확인**

```bash
curl -s https://jgkim1008.github.io/public-it-jobs/jobs.json | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['updated_at']);print({k:v['ok'] for k,v in d['sources'].items()})"
curl -s -o /dev/null -w "%{http_code}\n" https://jgkim1008.github.io/public-it-jobs/
```
Expected: 오늘 KST 시각, 4개 출처 `True`, 페이지 200

- [ ] **Step 5: 커밋 확인** — `git pull`로 bot 커밋(`data/jobs.json`)을 받아 로컬 저장소를 맞춘다.

---

## Self-Review 메모

- 스펙 대비: 4개 출처(6.2, Task 3–5), 판별 키워드·제외(6.3, Task 2), 데이터 필드·합치기·보존(6.4, Task 6), 화면·경고·강조·필터(6.5, Task 7), 일정·실패 메일·배포(6.6, Task 8), 해외 IP 위험 확인(7-1, Task 1), 0건 경고(7-2, 출처 공통 규칙 + 화면 배너). 7-3(지방직 대기열 변경 시 Playwright로 교체)은 실제로 깨질 때 할 일이라 이번 범위에서 뺐다. 7-4(API 키)는 목록 페이지 방식을 택해 필요 없다.
- 스펙과 달라진 점(구현 측 결정): `employment`·`kind` 필드 추가, 출처 상태에 `raw_count` 추가, 잡알리오는 키워드 필터 없이 NCS 정보통신 전체, 마감일 없는 항목은 60일 보존, NEW는 수집일 기준.

---

## 추가 (Task 1 결과 반영, 2026-12-07)

probe 결과(run 47719685087): 잡알리오·나라일터·국가직은 Actions에서 정상이고, `local.gosi.go.kr`은 443/80 모두 연결 시간 초과(해외 IP 차단)였다. 사용자 결정: **지방직만 Mac에서 수집**한다.

- **Task 6 추가 사항**
  - `main.run(..., only: list[str]|None=None, skip: list[str]|None=None)`, CLI는 `--only NAME`, `--skip NAME`(여러 번 지정 가능)
  - 이번 실행에서 돌리지 않은 출처는 이전 `jobs`와 이전 `sources[name]` 상태를 **그대로 유지**한다.
  - `sources[name]`에 `last_success`(마지막 성공 시각 ISO)를 추가한다. 성공하면 `now_iso`, 실패하면 이전 값을 유지한다.
  - 종료 코드 1은 "이번에 돌린 출처가 모두 실패"일 때만이다.
  - 테스트: `test_skipped_source_keeps_old_status`, `test_last_success_kept_on_failure`
- **Task 7 추가 사항**: 출처별 `last_success`가 36시간보다 오래됐으면 그 출처에 "N일째 갱신 안 됨" 경고를 띄운다(`staleSources(sources, nowIso, hours=36)`, 테스트 포함). 전체 `updated_at` 경고는 이것으로 대체한다.
- **Task 8 변경**: Actions는 `python -m collector.main --skip gosi_local`로 돌린다. 트리거에 `push`(paths `data/jobs.json`, `site/**`)를 추가한다. push 이벤트에서는 수집·커밋 단계를 건너뛰고 테스트와 배포만 한다. GITHUB_TOKEN으로 한 bot push는 워크플로를 다시 트리거하지 않으므로 반복 실행이 생기지 않는다. Mac이 push하면 배포가 트리거된다.
- **Task 9 (신규): Mac 지방직 수집**
  - `scripts/collect_local.sh`: 저장소로 cd → `git pull --rebase -q` → `.venv/bin/python -m collector.main --only gosi_local` → `data/jobs.json`이 바뀌었으면 커밋·push. push가 실패하면 `git fetch && git reset --hard origin/main` 후 수집부터 한 번 더 한다. 로그는 `~/Library/Logs/public-it-jobs.log`
  - `scripts/com.jgkim1008.public-it-jobs.local.plist`: LaunchAgent, `StartCalendarInterval` 매일 07:30(Mac이 잠자기 중이었으면 깨어날 때 실행됨). `scripts/install_local.sh`가 `~/Library/LaunchAgents`로 복사하고 `launchctl bootstrap gui/$UID`로 등록한다.
  - 검증: `launchctl kickstart -k gui/$UID/com.jgkim1008.public-it-jobs.local` 실행 → 로그에 성공 기록 → GitHub에 커밋 → Pages의 `jobs.json`에서 `gosi_local.ok == true`
