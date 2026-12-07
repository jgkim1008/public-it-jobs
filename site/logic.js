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
  return [job.title, job.org, job.job, job.region, job.career, job.employment].filter(Boolean).join(" ").toLowerCase();
}

export function matchKeywords(job, keywords) {
  const text = haystack(job);
  return keywords.filter(k => text.includes(k.toLowerCase()));
}

export function sortJobs(jobs) {
  return [...jobs].sort((a, b) => {
    if (!a.deadline !== !b.deadline) return a.deadline ? -1 : 1;
    return (a.deadline || "").localeCompare(b.deadline || "") || (a.id || "").localeCompare(b.id || "");
  });
}

export function splitJobs(all, { showClosed, source, query }, today) {
  const q = (query || "").trim().toLowerCase();
  const hit = j => !q || haystack(j).includes(q);
  let jobs = [], exams = [];
  if (source !== "exam") {
    jobs = all.filter(j => j.kind === "job" && (source === "all" || j.source === source) && hit(j)
      && (showClosed || !j.deadline || j.deadline >= today));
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
