// 목 서버 계산이 명세 예시·백엔드 카드(BE-05·06·07·08)의 숫자와 같은지 — 다르면 목으로 만든 화면이 실제 API에서 깨진다.
import { describe, expect, test } from "vitest";
import { buildRoadmap, catalog, certDetail, dayLoads, deptCertCards, getDept, listJobs, nextRound, resolveEntryYear, roundStatus, searchCerts } from "./catalog";

const itc = getDept("mjc-itc")!;

describe("직무 · 로드맵", () => {
  test("정보통신공학과 2026 직무 2개 — 14과목 42학점 · 12과목 36학점 (명세 §5 · BE-05)", () => {
    const jobs = listJobs("mjc-itc", 2026);
    expect(jobs.map((j) => [j.job_key, j.name, j.course_count, j.credits])).toEqual([
      ["시스템응용SW개발엔지니어", "시스템 응용 SW개발 엔지니어", 14, 42],
      ["시스템관리·운용엔지니어", "시스템 관리·운용 엔지니어", 12, 36],
    ]);
    expect(jobs[0].ncs_job).toBe("응용소프트웨어 엔지니어링");
  });

  test("입학년도 B5: 2027 → 2026, 2023 → null, 없으면 내 입학년도", () => {
    expect(resolveEntryYear(itc, 2027)).toBe(2026);
    expect(resolveEntryYear(itc, 2023)).toBeNull();
    expect(resolveEntryYear(itc, null, 2025)).toBe(2025);
    expect(resolveEntryYear(itc)).toBe(2026);
  });

  test("학기 칩 B6: 3년제 6개 · 2년제 4개 · 전공심화 2개", () => {
    const terms = (id: string) => buildRoadmap(getDept(id)!, 2026, null, () => null).terms.map((t) => t.term);
    expect(terms("mjc-itc")).toEqual(["1-1", "1-2", "2-1", "2-2", "3-1", "3-2"]);
    expect(terms("mjc-electrical")).toEqual(["1-1", "1-2", "2-1", "2-2"]);
    expect(terms("mjc-adv-itc")).toEqual(["1-1", "1-2"]);
  });

  // 학과 교양(C42)이 그 학년 · 학기에 들어가 1-2는 교과과정표 15학점 + 기술변화대응력 2학점 (실제 서버와 같다)
  test("1-2학기 17학점 · SW개발 직무 6학점, C언어I job_match + 정보처리산업기사 연결", () => {
    const job = listJobs("mjc-itc", 2026)[0];
    const t = buildRoadmap(itc, 2026, job, () => null).terms.find((x) => x.term === "1-2")!;
    expect([t.credits, t.job_credits]).toEqual([17, 6]);
    const c = t.courses.find((x) => x.name === "C언어I")!;
    expect(c.job_match).toBe(true);
    expect(c.helps).toContainEqual({ cert_id: "qnet-2290", cert_name: "정보처리산업기사", phase: "written", subject_name: "프로그래밍언어 활용", strength: "core", confidence: "estimated" });
    expect(t.courses.find((x) => x.name === "데이터통신")!.job_match).toBe(false);
  });
});

describe("회차 · 자격증", () => {
  const rounds = catalog.certs["qnet-2290"].rounds;

  test("정보처리산업기사 2026 회차 3개, 빈자리 추가접수는 한 회차로 합침", () => {
    expect(rounds.map((r) => [r.impl_seq, r.written_reg?.start, r.written_reg_extra?.start])).toEqual([
      [1, "2026-01-12", "2026-01-24"],
      [2, "2026-04-20", "2026-05-03"],
      [3, "2026-07-20", "2026-08-01"],
    ]);
  });

  test("round_status는 필기 접수 기준 — 10-18에 1~3회 모두 closed", () => {
    expect(rounds.map((r) => roundStatus(r, "2026-10-18"))).toEqual(["closed", "closed", "closed"]);
  });

  test("빈자리 추가접수도 접수 중 (jp 결정 10-22) — 3회: 정기 07-20~23 · 추가 08-01~02", () => {
    const r3 = rounds[2];
    expect(["2026-07-21", "2026-07-27", "2026-08-01", "2026-08-03"].map((d) => roundStatus(r3, d))).toEqual(["open", "upcoming", "open", "closed"]);
    expect(nextRound(rounds, false, "2026-08-01")).toMatchObject({ phase: "written", reg: { start: "2026-08-01", end: "2026-08-02" } });
    expect(nextRound(rounds, false, "2026-07-21")).toMatchObject({ phase: "written", reg: { start: "2026-07-20", end: "2026-07-23" } });
  });

  test("next_round C19: 필기 접수 남은 회차 없음 → null, 필기 합격이면 3회 실기", () => {
    expect(nextRound(rounds, false, "2026-10-18")).toBeNull();
    expect(nextRound(rounds, true, "2026-10-18")).toMatchObject({ phase: "practical", reg: { start: "2026-09-21", end: "2026-10-19" }, exam: { start: "2026-10-24" } });
  });

  test("학과 카드 A6: 직무 연결 많은 순, 해석 못 한 표기도 카드로", () => {
    const job = listJobs("mjc-itc", 2026)[0];
    const { items } = deptCertCards(itc, 2026, job, () => false, "2026-10-18");
    expect(items[0].cert_id).toBe("qnet-2290");
    expect(items[0].relevance.job_linked_courses).toBeGreaterThan(0);
    expect(items.find((c) => c.raw_name === "웹 프로그래머")).toMatchObject({ cert_id: null, has_detail: false, next_round: null });
    for (let i = 1; i < items.length; i++) expect(items[i - 1].relevance.job_linked_courses).toBeGreaterThanOrEqual(items[i].relevance.job_linked_courses);
  });

  test("자격 상세: 필기 3 · 실기 1, 응시 요건 산업기사 8경로, 사다리 기능사 → 산업기사 → 기사", () => {
    const d = certDetail("qnet-2290", { dept: itc, entryYear: 2026, job: null }, "2026-10-18")!;
    expect(d.subjects.written.map((s) => s.name)).toEqual(["정보시스템 기반 기술", "프로그래밍언어 활용", "데이터베이스 활용"]);
    expect(d.subjects.practical).toHaveLength(1);
    expect(d.eligibility.paths).toHaveLength(8);
    expect(d.eligibility.judged).toBe(false);
    expect(d.ladder?.map((l) => l.name)).toEqual(["프로그래밍기능사", "정보처리산업기사", "정보처리기사"]);
    expect(d.subjects.written[1].linked_courses.map((c) => c.name)).toContain("C언어I");
  });

  test("검색: 앞글자 일치 먼저", () => {
    expect(searchCerts("정보처리").slice(0, 2).map((c) => c.cert_id).sort()).toEqual(["qnet-1320", "qnet-2290"]);
    expect(searchCerts(" ")).toEqual([]);
  });
});

describe("캘린더 B3", () => {
  const ev = (start: string, end: string, key: string | null = null) => ({ period: { start, end }, key_date: key });
  test("겹친 기간 수 · 최대 4 · 응시일은 따로 · 양끝 포함", () => {
    const days = dayLoads(
      [ev("2026-11-16", "2026-11-20"), ev("2026-11-16", "2026-11-21"), ev("2026-11-10", "2026-11-20", "2026-11-20"), ev("2026-11-09", "2026-11-27"), ev("2026-11-16", "2026-11-16")],
      "2026-11-15",
      "2026-11-21",
    );
    const at = (d: string) => days.find((x) => x.date === d)!;
    expect(days).toHaveLength(7);
    expect(at("2026-11-16")).toEqual({ date: "2026-11-16", load: 5, level: 4, key_dates: 0 });
    expect(at("2026-11-20")).toMatchObject({ load: 4, level: 4, key_dates: 1 });
    expect(at("2026-11-21")).toMatchObject({ load: 2, level: 2 });
  });
});
