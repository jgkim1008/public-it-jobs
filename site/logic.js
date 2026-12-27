// 화면에서 쓰는 순수 함수들(DOM 없음). node --test로 검증한다.

const DAY = 86400000;

export function runDate(updatedAt) {
  return (updatedAt || "").slice(0, 10);
}

// NEW = 그 공고 출처의 마지막 성공 수집일에 처음 발견됨.
// 다른 출처(예: Mac의 지방직)만 나중에 돌아도 이 출처의 NEW는 유지된다.
export function isNew(job, sources, updatedAt) {
  const ref = sources?.[job.source]?.last_success || updatedAt;
  return !!job.first_seen && job.first_seen === runDate(ref);
}

export function dday(deadline, today) {
  if (!deadline) return null;
  return Math.round((Date.parse(deadline) - Date.parse(today)) / DAY);
}

export function parseKeywords(input) {
  const out = [];
  for (const w of (input || "").split(/[,\s]+/)) {
    if (w && !out.includes(w)) out.push(w);
  }
  return out;
}

function haystack(job) {
  return [job.title, job.org, job.job, job.region, job.career, job.employment,
    ...(job.it_fields || []), ...(job.company_tags || []), ...(job.perks || [])].filter(Boolean).join(" ").toLowerCase();
}

export function matchKeywords(job, keywords) {
  const text = haystack(job);
  return keywords.filter(k => text.includes(k.toLowerCase()));
}

const NONREGULAR_WORDS = /기간제|임기제|계약직|계약근로|한시|대체|단기|인턴|시간선택|공무직|무기계약|위촉|아르바이트/;
const REGULAR_WORDS = /공무원|특정직|공채|경력경쟁|공개경쟁|정규직/;

// "regular" | "nonregular" | null(알 수 없음).
// IT 분야 이름에 고용형태가 적혀 있으면 그것이 우선(공고 전체의 고용형태는 IT가 아닌 자리와 섞여 있다).
// 고용형태 칸(잡알리오)이 있으면 그것으로, 없으면(나라일터) 제목의 단어로 추정한다.
export function employmentType(job) {
  const t = job.title || "";
  const it = job.it_fields || [];
  if (it.some(f => /(^|[^비])정규직/.test(f))) return "regular";
  if (it.length && it.every(f => NONREGULAR_WORDS.test(f))) return "nonregular";
  if (/(^|[^비])정규직/.test(t)) return "regular"; // 제목에 정규직이 명시되면 우선(고용형태 칸이 "비정규직 외 1"처럼 섞인 경우)
  if (job.employment) return /(^|[^비])정규직/.test(job.employment) ? "regular" : "nonregular";
  if (NONREGULAR_WORDS.test(t)) return "nonregular";
  if (REGULAR_WORDS.test(t) || job.source === "jumpit") return "regular"; // 점핏은 정규직 위주이고 고용형태 칸이 없다
  return null;
}

// 전입·전출·인사교류: 이미 같은 직급으로 재직 중인 공무원만 지원할 수 있다(일반인 지원 불가).
const INTERNAL_ONLY_WORDS = /전입|전출|인사교류/;

export function isInternalOnly(job) {
  return INTERNAL_ONLY_WORDS.test(job.title || "");
}

const EMPLOYMENT_RANK = { regular: 0, null: 1, nonregular: 2 };

// sort: "default"(정규직 우선, 그 안에서 마감 임박순) | "deadline"(고용형태 무관 마감 임박순). 상시는 맨 뒤.
export function sortJobs(jobs, sort = "default") {
  return [...jobs].sort((a, b) => {
    if (sort !== "deadline") {
      const ra = EMPLOYMENT_RANK[employmentType(a)], rb = EMPLOYMENT_RANK[employmentType(b)];
      if (ra !== rb) return ra - rb;
    }
    if (!a.deadline !== !b.deadline) return a.deadline ? -1 : 1;
    return (a.deadline || "").localeCompare(b.deadline || "") || (a.id || "").localeCompare(b.id || "");
  });
}

const EMPLOYMENT_FILTER = { regular: "regular", contract: "nonregular" };

// 구분: 공기업(잡알리오 + 지방공기업) / 공무원(나라일터 + 공채 시험) / 사기업(점핏, 이후 사람인)
const CATEGORY_SOURCES = { corp: ["alio", "cleaneye"], civil: ["gojobs"], private: ["jumpit", "saramin"] };
// 출처 버튼을 누르면 구분도 그 출처가 속한 쪽으로 맞춘다.
export const SOURCE_CATEGORY = { alio: "corp", cleaneye: "corp", gojobs: "civil", gosi_national: "civil", gosi_local: "civil", jumpit: "private", saramin: "private" };
export const EXAM_SOURCES = ["gosi_national", "gosi_local"];

// category: "all" | "corp" | "civil" | "private"
// employment: "all" | "regular"(정규직) | "contract"(계약직 = 기간제·임기제·무기계약·인턴 등 정규직이 아닌 것)
// source: 출처 하나만 볼 때 그 이름(없으면 전부). sort: sortJobs 참고.
// showInternal: 현직 공무원 대상(전입 등) 공고도 보여줄지(기본 숨김).
export function splitJobs(all, { showClosed, showInternal = false, category = "all", query, employment = "all", source = null, sort = "default" }, today) {
  const q = (query || "").trim().toLowerCase();
  const hit = j => (!q || haystack(j).includes(q)) && (!source || j.source === source);
  const inCategory = j => !CATEGORY_SOURCES[category] || CATEGORY_SOURCES[category].includes(j.source);
  let jobs = [], exams = [];
  jobs = all.filter(j => j.kind === "job" && inCategory(j) && hit(j)
    && (showClosed || !j.deadline || j.deadline >= today)
    && (showInternal || !isInternalOnly(j))
    && (!EMPLOYMENT_FILTER[employment] || employmentType(j) === EMPLOYMENT_FILTER[employment]));
  // 나라일터와 잡알리오에 같이 올린 공고는 정보가 더 많은 잡알리오 것만 보여준다.
  const sameAs = j => `${j.org}|${j.title}`.replace(/\s+/g, "");
  const onCorp = new Set(jobs.filter(j => CATEGORY_SOURCES.corp.includes(j.source)).map(sameAs));
  jobs = jobs.filter(j => j.source !== "gojobs" || !onCorp.has(sameAs(j)));
  if (category === "all" || category === "civil") {
    exams = all.filter(j => j.kind === "exam" && hit(j))
      .sort((a, b) => (b.posted_at || "").localeCompare(a.posted_at || ""));
  }
  return { jobs: sortJobs(jobs, sort), exams };
}

export function staleSources(sources, nowIso, hours = 36) {
  const now = Date.parse(nowIso);
  return Object.entries(sources || {})
    .filter(([, s]) => !s.last_success || now - Date.parse(s.last_success) > hours * 3600000)
    .map(([name]) => name);
}

// 잡알리오는 휴대폰(아래 UA)으로 PC 상세 주소를 열면 필터 없는 모바일 목록(/mobile2021/home.do)으로 보내버린다.
// 그래서 휴대폰에서는 모바일 상세 주소로 바로 연결한다. 기준은 잡알리오 페이지의 mobileCheck()와 같다.
const MOBILE_UA = /iPhone|iPod|Windows CE|Symbian|BlackBerry|Android/i;

export function linkFor(job, userAgent) {
  const url = job.url || "";
  if (!/^https?:\/\//.test(url)) return "#";
  if (job.source === "alio" && MOBILE_UA.test(userAgent || "")) {
    const m = url.match(/recruitview\.do\?idx=(\d+)/);
    if (m) return `https://job.alio.go.kr/mobile2021/recruit/recruitView.do?idx=${m[1]}`;
  }
  return url;
}

// 민간 공고가 "좋은 회사"로 들어온 근거
export function companyBadges(job) {
  const out = [];
  if (job.employees) out.push(`직원 ${job.employees.toLocaleString("en-US")}명`);
  if (job.avg_salary) out.push(`평균 ${job.avg_salary.toLocaleString("en-US")}만(추정)`);
  return [...out, ...(job.company_tags || []), ...(job.perks || [])];
}
// 출처별 건수: 기본 화면에 보이는 것(마감·현직 공무원 대상 제외)과 같게 센다.
export function openCounts(all, today) {
  const out = {};
  for (const j of all) {
    if (j.kind === "job" && ((j.deadline && j.deadline < today) || isInternalOnly(j))) continue;
    out[j.source] = (out[j.source] || 0) + 1;
  }
  return out;
}
