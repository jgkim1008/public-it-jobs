import test from "node:test";
import assert from "node:assert/strict";
import { runDate, isNew, dday, parseKeywords, matchKeywords, sortJobs, splitJobs, staleSources, employmentType, linkFor, companyBadges, SOURCE_CATEGORY, EXAM_SOURCES, isInternalOnly, openCounts } from "../site/logic.js";

test("runDate takes KST date part", () => assert.equal(runDate("2026-12-08T07:02:11+09:00"), "2026-12-08"));

test("isNew uses the job's source run date, not browser date", () => {
  const sources = { alio: { last_success: "2026-12-08T07:02:11+09:00" } };
  assert.equal(isNew({ source: "alio", first_seen: "2026-12-08" }, sources, "2026-12-08T07:02:11+09:00"), true);
  assert.equal(isNew({ source: "alio", first_seen: "2026-12-07" }, sources, "2026-12-08T07:02:11+09:00"), false);
});

test("isNew is not reset by a later run of another source", () => {
  // 지방직만 다음 날 새벽에 돌아도 잡알리오의 NEW는 유지
  const sources = {
    alio: { last_success: "2026-12-07T07:02:00+09:00" },
    gosi_local: { last_success: "2026-12-08T06:30:00+09:00" },
  };
  const updatedAt = "2026-12-08T06:30:00+09:00";
  assert.equal(isNew({ source: "alio", first_seen: "2026-12-07" }, sources, updatedAt), true);
  assert.equal(isNew({ source: "gosi_local", first_seen: "2026-12-07" }, sources, updatedAt), false);
  assert.equal(isNew({ source: "unknown", first_seen: "2026-12-08" }, sources, updatedAt), true); // 출처 정보 없으면 updated_at 기준
});

test("dday", () => {
  assert.equal(dday("2026-12-20", "2026-12-08"), 12);
  assert.equal(dday("2026-12-08", "2026-12-08"), 0);
  assert.equal(dday("2026-12-07", "2026-12-08"), -1);
  assert.equal(dday(null, "2026-12-08"), null);
});

test("parseKeywords", () => assert.deepEqual(parseKeywords(" 서울, 신입  정보처리기사,,서울"), ["서울", "신입", "정보처리기사"]));

test("matchKeywords case-insensitive over fields", () => {
  const j = { title: "전산(IT) 채용", org: "한국전력공사", region: "서울", career: "신입" };
  assert.deepEqual(matchKeywords(j, ["서울", "it", "경력"]), ["서울", "it"]);
  assert.deepEqual(matchKeywords(j, []), []);
});

test("employmentType from employment field", () => {
  assert.equal(employmentType({ employment: "정규직" }), "regular");
  assert.equal(employmentType({ employment: "정규직 외 1" }), "regular");
  assert.equal(employmentType({ employment: "비정규직" }), "nonregular");
  assert.equal(employmentType({ employment: "무기계약직 외 2" }), "nonregular");
});

test("employmentType: title saying 정규직 wins over mixed employment field", () => {
  assert.equal(employmentType({ employment: "비정규직 외 1", title: "2026년도 한국자산관리공사 정규직 및 전문계약직 채용공고" }), "regular");
  assert.equal(employmentType({ employment: "비정규직", title: "한전KDN(주) 충북사업처 배전자동화 비정규직 모집공고" }), "nonregular");
});

test("employmentType inferred from title when no employment field", () => {
  assert.equal(employmentType({ title: "2026년도 충북대학교 국가공무원 경력경쟁채용(전산9급) 공고" }), "regular");
  assert.equal(employmentType({ title: "2026년 제5회 국립부경대학교 한시임기제 공무원(6호, 전산) 경력경쟁채용 공고" }), "nonregular");
  assert.equal(employmentType({ title: "고용노동부 기간제 직업상담원 채용 공고" }), "nonregular");
  assert.equal(employmentType({ title: "직원 채용 공고" }), null);
});

test("sortJobs: regular first, then unknown, then non-regular; deadline within", () => {
  const r = sortJobs([
    { id: "n1", employment: "비정규직", deadline: "2026-12-09" },
    { id: "r2", employment: "정규직", deadline: "2026-12-20" },
    { id: "u", title: "직원 채용", deadline: "2026-12-10" },
    { id: "r1", employment: "정규직", deadline: "2026-12-12" },
  ]);
  assert.deepEqual(r.map(j => j.id), ["r1", "r2", "u", "n1"]);
});

test("splitJobs employment filter: all / regular / contract", () => {
  const items = [
    { id: "r", kind: "job", employment: "정규직", deadline: "2026-12-20", source: "alio", title: "x" },
    { id: "n", kind: "job", employment: "비정규직", deadline: "2026-12-20", source: "alio", title: "x" },
    { id: "u", kind: "job", deadline: "2026-12-20", source: "gojobs", title: "직원 채용" },
    { id: "e", kind: "exam", posted_at: "2026-11-01", source: "gosi_local", title: "x" },
  ];
  const run = employment => splitJobs(items, { showClosed: false, category: "all", query: "", employment }, "2026-12-08");
  assert.deepEqual(run("all").jobs.map(j => j.id), ["r", "u", "n"]);
  assert.deepEqual(run("regular").jobs.map(j => j.id), ["r"]);
  assert.deepEqual(run("contract").jobs.map(j => j.id), ["n"]);
  assert.deepEqual(run("regular").exams.map(j => j.id), ["e"]); // 시험 공고는 고용형태 필터 대상 아님
  assert.deepEqual(splitJobs(items, { showClosed: false, category: "all", query: "" }, "2026-12-08").jobs.length, 3); // 기본값 전체
});

test("sortJobs: deadline ascending, null last", () => {
  const r = sortJobs([{ id: "a", deadline: null }, { id: "b", deadline: "2026-12-20" }, { id: "c", deadline: "2026-12-10" }]);
  assert.deepEqual(r.map(j => j.id), ["c", "b", "a"]);
});

const all = [
  { id: "a", kind: "job", deadline: "2026-12-07", source: "alio", title: "x" },
  { id: "b", kind: "job", deadline: "2026-12-10", source: "alio", title: "x" },
  { id: "c", kind: "job", deadline: null, source: "gojobs", title: "전산 y" },
  { id: "d", kind: "exam", deadline: null, posted_at: "2026-11-05", source: "gosi_national", title: "x" },
  { id: "e", kind: "exam", deadline: null, posted_at: "2026-11-30", source: "gosi_local", title: "x" },
];

test("splitJobs hides closed by default and separates exams", () => {
  const r = splitJobs(all, { showClosed: false, category: "all", query: "" }, "2026-12-08");
  assert.deepEqual(r.jobs.map(j => j.id), ["b", "c"]);
  assert.deepEqual(r.exams.map(j => j.id), ["e", "d"]);
});

test("splitJobs showClosed, category and query filters", () => {
  assert.deepEqual(splitJobs(all, { showClosed: true, category: "corp", query: "" }, "2026-12-08").jobs.map(j => j.id), ["a", "b"]);
  const civil = splitJobs(all, { showClosed: false, category: "civil", query: "" }, "2026-12-08");
  assert.deepEqual([civil.jobs.map(j => j.id), civil.exams.length], [["c"], 2]); // 공무원 = 나라일터 + 공채 시험
  assert.deepEqual(splitJobs(all, { showClosed: false, category: "all", query: "전산" }, "2026-12-08").jobs.map(j => j.id), ["c"]);
});

test("staleSources flags sources not updated within hours", () => {
  const s = {
    alio: { ok: true, last_success: "2026-12-08T07:00:00+09:00" },
    gosi_local: { ok: true, last_success: "2026-12-06T07:30:00+09:00" },
    gojobs: { ok: false, last_success: null },
  };
  assert.deepEqual(staleSources(s, "2026-12-08T09:00:00+09:00", 36).sort(), ["gojobs", "gosi_local"]);
});

const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1";
const ANDROID = "Mozilla/5.0 (Linux; Android 15; SM-S928N) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36";
const MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";

test("linkFor: 잡알리오는 휴대폰에서 모바일 상세 주소로(PC 주소는 필터 없는 모바일 목록으로 튕김)", () => {
  const job = { source: "alio", url: "https://job.alio.go.kr/recruitview.do?idx=307322" };
  assert.equal(linkFor(job, IPHONE), "https://job.alio.go.kr/mobile2021/recruit/recruitView.do?idx=307322");
  assert.equal(linkFor(job, ANDROID), "https://job.alio.go.kr/mobile2021/recruit/recruitView.do?idx=307322");
  assert.equal(linkFor(job, MAC), "https://job.alio.go.kr/recruitview.do?idx=307322");
});

test("linkFor: 다른 출처는 그대로, http(s)가 아니면 #", () => {
  assert.equal(linkFor({ source: "gojobs", url: "https://www.gojobs.go.kr/apmView.do?empmnsn=1" }, IPHONE), "https://www.gojobs.go.kr/apmView.do?empmnsn=1");
  assert.equal(linkFor({ source: "alio", url: "javascript:alert(1)" }, IPHONE), "#");
});

test("IT 분야도 강조·검색 대상", () => {
  const j = { title: "2026년 채용", org: "o", it_fields: ["(기간제계약직) 정보보안"] };
  assert.deepEqual(matchKeywords(j, ["정보보안"]), ["정보보안"]);
  const { jobs } = splitJobs([{ ...j, id: "a", kind: "job", deadline: null }], { query: "정보보안" }, "2026-12-07");
  assert.equal(jobs.length, 1);
});

test("구분: 사기업은 점핏만, 공기업·공무원에는 점핏 없음, 시험은 전체·공무원에서만", () => {
  const items = [...all, { id: "p", kind: "job", deadline: null, source: "jumpit", title: "백엔드" }];
  const ids = category => splitJobs(items, { showClosed: true, category, query: "" }, "2026-12-08");
  assert.deepEqual(ids("private").jobs.map(j => j.id), ["p"]);
  assert.equal(ids("private").exams.length, 0);
  assert.ok(!ids("corp").jobs.some(j => j.id === "p") && !ids("civil").jobs.some(j => j.id === "p"));
  assert.equal(ids("all").jobs.length, 4);
  assert.equal(ids("corp").exams.length, 0);
});

test("회사 태그·근무제도 강조·검색 대상", () => {
  const j = { title: "백엔드", org: "o", perks: ["4.5일제"], company_tags: ["대기업"] };
  assert.deepEqual(matchKeywords(j, ["4.5일제", "대기업"]), ["4.5일제", "대기업"]);
});

test("companyBadges: 직원 수·추정 연봉·태그·근무제", () => {
  assert.deepEqual(companyBadges({ employees: 1200, avg_salary: 6100, company_tags: ["대기업"], perks: ["4.5일제"] }),
    ["직원 1,200명", "평균 6,100만(추정)", "대기업", "4.5일제"]);
  assert.deepEqual(companyBadges({ source: "alio" }), []);
});

test("점핏은 고용형태 칸이 없어 제목에 계약직 단어가 없으면 정규직으로 본다", () => {
  assert.equal(employmentType({ source: "jumpit", title: "백엔드 개발자" }), "regular");
  assert.equal(employmentType({ source: "jumpit", title: "백엔드 개발자(계약직)" }), "nonregular");
});

test("정렬: 마감 임박순은 고용형태와 무관하게 마감일만, 상시는 맨 뒤", () => {
  const items = [
    { id: "r", kind: "job", employment: "정규직", deadline: "2026-12-20", source: "alio", title: "x" },
    { id: "n", kind: "job", employment: "비정규직", deadline: "2026-12-09", source: "alio", title: "x" },
    { id: "s", kind: "job", deadline: null, source: "jumpit", title: "x" },
    { id: "u", kind: "job", deadline: "2026-12-15", source: "gojobs", title: "직원 채용" },
  ];
  const run = sort => splitJobs(items, { showClosed: false, query: "", sort }, "2026-12-08").jobs.map(j => j.id);
  assert.deepEqual(run("deadline"), ["n", "u", "r", "s"]);
  assert.deepEqual(run("default"), ["r", "s", "u", "n"]); // 기본은 정규직 우선
  assert.deepEqual(run(undefined), run("default"));
});

test("출처 필터: 고른 출처의 공고·시험만", () => {
  const items = [...all, { id: "p", kind: "job", deadline: null, source: "jumpit", title: "백엔드" }];
  const run = source => splitJobs(items, { showClosed: true, category: SOURCE_CATEGORY[source], query: "", source }, "2026-12-08");
  assert.deepEqual(run("alio").jobs.map(j => j.id), ["a", "b"]);
  assert.deepEqual(run("alio").exams, []);
  assert.deepEqual(run("gojobs").jobs.map(j => j.id), ["c"]);
  assert.deepEqual(run("gojobs").exams, []);
  assert.deepEqual([run("gosi_local").jobs, run("gosi_local").exams.map(j => j.id)], [[], ["e"]]);
  assert.deepEqual(run("jumpit").jobs.map(j => j.id), ["p"]);
  assert.ok(EXAM_SOURCES.includes("gosi_national") && !EXAM_SOURCES.includes("gojobs"));
});

test("isInternalOnly: 현직 공무원만 지원하는 전입·전출·인사교류 공고", () => {
  const t = title => isInternalOnly({ title });
  assert.equal(t("2026년도 공주교육대학교 전산8급 전입 희망자 모집 공고"), true);
  assert.equal(t("○○시 전산직 전출 희망자 모집"), true);
  assert.equal(t("2027년 상반기 전산직 인사교류 희망자 모집"), true);
  assert.equal(t("충북대학교 국가공무원 경력경쟁채용(전산9급) 공고"), false);
  assert.equal(t("국립공주대학교 산학협력단 기간제계약직(전산직) 신규 채용 공고"), false);
});

test("splitJobs hides internal-only jobs unless showInternal", () => {
  const items = [
    { id: "t", kind: "job", deadline: "2026-12-20", source: "gojobs", title: "전산8급 전입 희망자 모집 공고" },
    { id: "o", kind: "job", deadline: "2026-12-20", source: "gojobs", title: "전산9급 경력경쟁채용 공고" },
  ];
  const run = opts => splitJobs(items, { showClosed: false, category: "all", query: "", ...opts }, "2026-12-08").jobs.map(j => j.id);
  assert.deepEqual(run({}), ["o"]);
  assert.deepEqual(run({ showInternal: true }).sort(), ["o", "t"]);
});

test("employmentType: IT 분야에 적힌 고용형태가 공고 전체의 고용형태 칸보다 우선", () => {
  const mixed = { source: "alio", title: "제5차 공개채용", employment: "비정규직 외 1" };
  assert.equal(employmentType({ ...mixed, it_fields: ["전산직(정규직6급/서울)"] }), "regular");
  assert.equal(employmentType({ ...mixed, it_fields: ["전산직(정규직) 4급(A13)", "전산직(계약직) 5급(B19)"] }), "regular");
  assert.equal(employmentType({ ...mixed, title: "정규직 및 계약직 채용", it_fields: ["전산(기간제)"] }), "nonregular");
  assert.equal(employmentType({ ...mixed, it_fields: ["전산직"] }), "nonregular");
});

test("employmentType: 특정직 공무원은 정규직", () => {
  assert.equal(employmentType({ source: "gojobs", title: "2026년도 국가정보원 AI경력직(특정직 5~7급) 채용 공고" }), "regular");
});

test("openCounts: 기본 화면에 보이는 공고만 출처별로 센다", () => {
  const items = [
    { id: "a", kind: "job", source: "alio", title: "x", deadline: "2026-12-24" },
    { id: "b", kind: "job", source: "alio", title: "x", deadline: "2026-12-23" },
    { id: "c", kind: "job", source: "gojobs", title: "전산8급 전입 희망자 모집", deadline: "2026-12-30" },
    { id: "d", kind: "exam", source: "gosi_local", title: "x", posted_at: "2026-12-01" },
  ];
  assert.deepEqual(openCounts(items, "2026-12-24"), { alio: 1, gosi_local: 1 });
});

test("splitJobs: 잡알리오와 나라일터에 같이 올라온 공고는 하나만, 나라일터만 볼 때는 그대로", () => {
  const items = [
    { id: "alio:1", kind: "job", source: "alio", org: "한국식품안전관리인증원", title: "2026년 IT/전산분야 신규직원 채용 공고", deadline: "2026-12-31" },
    { id: "gojobs:1", kind: "job", source: "gojobs", org: "한국식품안전관리인증원", title: "2026년 IT/전산분야  신규직원 채용 공고", deadline: "2026-12-31" },
    { id: "gojobs:2", kind: "job", source: "gojobs", org: "한국식품안전관리인증원", title: "다른 공고", deadline: "2026-12-31" },
  ];
  const ids = opts => splitJobs(items, opts, "2026-12-24").jobs.map(j => j.id).sort();
  assert.deepEqual(ids({}), ["alio:1", "gojobs:2"]);
  assert.deepEqual(ids({ category: "civil" }), ["gojobs:1", "gojobs:2"]);
});

test("지방공기업(cleaneye): 공기업 구분에 넣고, 나라일터와 겹치면 하나만 보인다", () => {
  const base = { kind: "job", deadline: "2026-12-30", org: "가나시설공단", title: "전산직 채용" };
  const items = [{ ...base, id: "c", source: "cleaneye" }, { ...base, id: "g", source: "gojobs", title: "전산직  채용" }];
  const run = category => splitJobs(items, { showClosed: false, category, query: "" }, "2026-12-27").jobs.map(j => j.id);
  assert.deepEqual([run("all"), run("corp"), SOURCE_CATEGORY.cleaneye], [["c"], ["c"], "corp"]);
});
