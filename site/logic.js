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
  return [job.title, job.org, job.job, job.region, job.career, job.employment, ...(job.it_fields || [])].filter(Boolean).join(" ").toLowerCase();
}

export function matchKeywords(job, keywords) {
  const text = haystack(job);
  return keywords.filter(k => text.includes(k.toLowerCase()));
}

const NONREGULAR_WORDS = /기간제|임기제|계약직|계약근로|한시|대체|단기|인턴|시간선택|공무직|무기계약|위촉|아르바이트/;
const REGULAR_WORDS = /공무원|공채|경력경쟁|공개경쟁|정규직/;

// "regular" | "nonregular" | null(알 수 없음).
// 고용형태 칸(잡알리오)이 있으면 그것으로, 없으면(나라일터) 제목의 단어로 추정한다.
export function employmentType(job) {
  const t = job.title || "";
  if (/(^|[^비])정규직/.test(t)) return "regular"; // 제목에 정규직이 명시되면 우선(고용형태 칸이 "비정규직 외 1"처럼 섞인 경우)
  if (job.employment) return /(^|[^비])정규직/.test(job.employment) ? "regular" : "nonregular";
  if (NONREGULAR_WORDS.test(t)) return "nonregular";
  if (REGULAR_WORDS.test(t)) return "regular";
  return null;
}

const EMPLOYMENT_RANK = { regular: 0, null: 1, nonregular: 2 };

export function sortJobs(jobs) {
  return [...jobs].sort((a, b) => {
    const ra = EMPLOYMENT_RANK[employmentType(a)], rb = EMPLOYMENT_RANK[employmentType(b)];
    if (ra !== rb) return ra - rb;
    if (!a.deadline !== !b.deadline) return a.deadline ? -1 : 1;
    return (a.deadline || "").localeCompare(b.deadline || "") || (a.id || "").localeCompare(b.id || "");
  });
}

const EMPLOYMENT_FILTER = { regular: "regular", contract: "nonregular" };

// employment: "all" | "regular"(정규직) | "contract"(계약직 = 기간제·임기제·무기계약·인턴 등 정규직이 아닌 것)
export function splitJobs(all, { showClosed, source, query, employment = "all" }, today) {
  const q = (query || "").trim().toLowerCase();
  const hit = j => !q || haystack(j).includes(q);
  let jobs = [], exams = [];
  if (source !== "exam") {
    jobs = all.filter(j => j.kind === "job" && (source === "all" || j.source === source) && hit(j)
      && (showClosed || !j.deadline || j.deadline >= today)
      && (!EMPLOYMENT_FILTER[employment] || employmentType(j) === EMPLOYMENT_FILTER[employment]));
  }
  if (source === "all" || source === "exam") {
    exams = all.filter(j => j.kind === "exam" && hit(j))
      .sort((a, b) => (b.posted_at || "").localeCompare(a.posted_at || ""));
  }
  return { jobs: sortJobs(jobs), exams };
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
