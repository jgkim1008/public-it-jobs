import { isNew, dday, parseKeywords, matchKeywords, splitJobs, staleSources, employmentType, linkFor, companyBadges, isInternalOnly, openCounts, SOURCE_CATEGORY, EXAM_SOURCES } from "./logic.js";

// 해외 IP 차단으로 Mac(launchd)에서 수집하는 출처 (scripts/local_daily.sh)
const MAC_SOURCES = ["alio", "cleaneye", "gojobs", "gosi_national", "gosi_local"];
const SOURCE_NAMES = { alio: "잡알리오", cleaneye: "지방공기업", gojobs: "나라일터", gosi_national: "국가직 시험", gosi_local: "지방직 시험", jumpit: "점핏" };
const STORE_KEY = "highlight";
const EMPLOYMENT_KEY = "employment";
const CATEGORY_KEY = "category";
const SORT_KEY = "sort";
const SOURCE_KEY = "source";
const SEG_VALUES = { employment: ["all", "regular", "contract"], category: ["all", "corp", "civil", "private"], sort: ["default", "deadline"] };
// 변화가 없으면 46시간마다만 커밋되므로(collector/changed.py) 경고 기준은 그보다 넉넉하게.
const STALE_HOURS = 72;
const $ = id => document.getElementById(id);

const state = { data: null, today: kstToday(), source: null };

function kstToday() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Seoul" }).format(new Date());
}

function load(key) {
  try { return localStorage.getItem(key) || ""; } catch { return ""; }
}
function save(key, value) {
  try { localStorage.setItem(key, value); } catch { /* 저장 불가 환경: 무시 */ }
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

function fmtTime(iso) {
  const d = new Date(iso);
  return new Intl.DateTimeFormat("ko-KR", { timeZone: "Asia/Seoul", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }).format(d);
}

function renderHeader() {
  const { updated_at, jobs, sources } = state.data;
  const newCount = jobs.filter(j => isNew(j, sources, updated_at)).length;
  $("meta").textContent = `마지막 갱신 ${fmtTime(updated_at)} · 새 공고 ${newCount}건`;

  const alerts = $("alerts");
  alerts.replaceChildren();
  const stale = new Set(staleSources(sources, new Date().toISOString(), STALE_HOURS));
  for (const [name, s] of Object.entries(sources)) {
    const label = SOURCE_NAMES[name] || name;
    if (!s.ok) alerts.append(el("p", "alert", `${label} 수집 실패: ${s.error || "알 수 없는 오류"}`));
    else if (stale.has(name)) {
      const days = s.last_success ? Math.floor((Date.now() - Date.parse(s.last_success)) / 86400000) : null;
      alerts.append(el("p", "alert warn", `${label}: ${days ? `${days}일째` : "한동안"} 갱신 안 됨${MAC_SOURCES.includes(name) ? " (Mac이 꺼져 있었는지 확인)" : ""}`));
    }
  }

  const ul = $("sources");
  ul.replaceChildren();
  const counts = openCounts(jobs, state.today);
  for (const name of Object.keys(SOURCE_NAMES)) {
    const s = sources[name];
    if (!s) continue;
    const bad = !s.ok || stale.has(name);
    const b = el("button", `chip ${bad ? "bad" : "good"}`);
    b.type = "button";
    b.dataset.source = name;
    b.append(el("span", "chip-name", SOURCE_NAMES[name]), el("span", "chip-val", s.ok ? `${counts[name] || 0}건` : "실패"));
    const li = el("li");
    li.append(b);
    ul.append(li);
  }
  markSource();
}

function markSource() {
  for (const b of $("sources").querySelectorAll("button[data-source]")) {
    b.setAttribute("aria-pressed", String(b.dataset.source === state.source));
  }
}

// 출처 버튼: 누르면 그 출처만, 다시 누르면 해제. 구분도 그 출처 쪽으로 맞춘다.
function setSource(name) {
  state.source = name && SOURCE_NAMES[name] ? name : null;
  save(SOURCE_KEY, state.source || "");
  if (state.source) {
    setSeg("category", SOURCE_CATEGORY[state.source]);
    save(CATEGORY_KEY, SOURCE_CATEGORY[state.source]);
  }
  markSource();
}

function ddayLabel(job) {
  const d = dday(job.deadline, state.today);
  if (d === null) return { text: "상시", cls: "muted" };
  if (d < 0) return { text: "마감", cls: "muted" };
  if (d === 0) return { text: "오늘 마감", cls: "hot" };
  return { text: `D-${d}`, cls: d <= 3 ? "hot" : "" };
}

function card(job, keywords, isExam) {
  const hits = matchKeywords(job, keywords);
  const li = el("li", `card${hits.length ? " hit" : ""}`);
  const main = el("div", "card-main");

  const badges = el("div", "badges");
  if (isNew(job, state.data.sources, state.data.updated_at)) badges.append(el("span", "badge new", "NEW"));
  if (isExam) badges.append(el("span", "badge exam", "시험"));
  if (!isExam && isInternalOnly(job)) badges.append(el("span", "badge internal", "현직 공무원만"));
  else if (employmentType(job) === "regular") badges.append(el("span", "badge regular", "정규직"));
  else if (employmentType(job) === "nonregular") badges.append(el("span", "badge contract", "계약직"));
  for (const b of companyBadges(job)) badges.append(el("span", "badge company", b));
  for (const h of hits) badges.append(el("span", "badge match", h));
  if (badges.childElementCount) main.append(badges);

  const a = el("a", "title", job.title);
  a.href = linkFor(job, navigator.userAgent);
  a.target = "_blank";
  a.rel = "noopener";
  main.append(a);

  const parts = isExam
    ? [job.org, job.job, job.posted_at && `공고 ${job.posted_at}`]
    : [job.org, job.job, job.career, job.region, job.employment];
  main.append(el("p", "sub", parts.filter(Boolean).join(" · ")));
  if (job.it_fields?.length) main.append(el("p", "fields", `IT 분야: ${job.it_fields.join(" · ")}`));
  li.append(main);

  if (!isExam) {
    const { text, cls } = ddayLabel(job);
    li.append(el("span", `dday ${cls}`, text));
  }
  return li;
}

function renderList() {
  const keywords = parseKeywords($("highlight").value);
  const opts = {
    showClosed: $("showClosed").checked, showInternal: $("showInternal").checked, category: selected("category"), query: $("query").value,
    employment: selected("employment"), source: state.source, sort: selected("sort"),
  };
  const { jobs, exams } = splitJobs(state.data.jobs, opts, state.today);

  const examSource = EXAM_SOURCES.includes(opts.source);
  $("jobsSection").hidden = examSource;
  $("examsSection").hidden = !(opts.category === "all" || opts.category === "civil") || (opts.source && !examSource);

  for (const [listId, countId, items, isExam] of [["jobs", "jobsCount", jobs, false], ["exams", "examsCount", exams, true]]) {
    const ol = $(listId);
    ol.replaceChildren(...items.map(j => card(j, keywords, isExam)));
    if (!items.length) ol.append(el("li", "empty", "조건에 맞는 공고가 없어요."));
    const hitCount = items.filter(j => matchKeywords(j, keywords).length).length;
    $(countId).textContent = keywords.length ? `${items.length}건 · 강조 ${hitCount}` : `${items.length}건`;
  }
}

function selected(id) {
  const on = $(id).querySelector('button[aria-pressed="true"]');
  return on ? on.dataset.value : SEG_VALUES[id][0];
}

function setSeg(id, value) {
  const v = SEG_VALUES[id].includes(value) ? value : SEG_VALUES[id][0];
  for (const b of $(id).querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.value === v));
}

async function main() {
  $("highlight").value = load(STORE_KEY);
  setSeg("employment", load(EMPLOYMENT_KEY));
  setSeg("category", load(CATEGORY_KEY));
  setSeg("sort", load(SORT_KEY));
  try {
    const res = await fetch("jobs.json", { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    state.data = await res.json();
  } catch (e) {
    $("meta").textContent = "";
    $("alerts").replaceChildren(el("p", "alert", `데이터를 불러오지 못했어요: ${e.message}`));
    return;
  }
  const savedSource = load(SOURCE_KEY);
  state.source = savedSource && state.data.sources?.[savedSource] && SEG_VALUES.category.includes(SOURCE_CATEGORY[savedSource]) ? savedSource : null;
  if (state.source) setSeg("category", SOURCE_CATEGORY[state.source]);
  renderHeader();
  renderList();
  $("sources").addEventListener("click", e => {
    const b = e.target.closest("button[data-source]");
    if (!b) return;
    setSource(b.dataset.source === state.source ? null : b.dataset.source);
    renderList();
  });
  $("highlight").addEventListener("input", () => { save(STORE_KEY, $("highlight").value); renderList(); });
  for (const [id, key] of [["employment", EMPLOYMENT_KEY], ["category", CATEGORY_KEY], ["sort", SORT_KEY]]) {
    $(id).addEventListener("click", e => {
      const b = e.target.closest("button[data-value]");
      if (!b) return;
      setSeg(id, b.dataset.value);
      save(key, b.dataset.value);
      if (id === "category") setSource(null); // 구분을 바꾸면 출처 하나 보기는 풀린다
      renderList();
    });
  }
  for (const id of ["query", "showClosed", "showInternal"]) $(id).addEventListener("input", renderList);
}

main();
