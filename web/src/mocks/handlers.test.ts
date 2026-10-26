// @vitest-environment node
// 목 서버를 실제 HTTP처럼 불러 본다 — 화면이 쓰는 흐름(로그인 → 로드맵 → 일정)이 명세 오류 코드대로 도는지.
import { afterAll, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { server } from "./server";
import { DEMO, MOCK_CODE, resetMockDb } from "./state";

const BASE = "http://localhost/api/v1";
const call = async (path: string, init: { method?: string; body?: unknown } = {}) => {
  const res = await fetch(BASE + path, {
    method: init.method ?? "GET",
    headers: init.body ? { "Content-Type": "application/json" } : undefined,
    body: init.body ? JSON.stringify(init.body) : undefined,
  });
  return { status: res.status, body: res.status === 204 ? null : await res.json() };
};
const login = () => call("/auth/login", { method: "POST", body: DEMO });

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterAll(() => server.close());
beforeEach(() => resetMockDb());

describe("인증", () => {
  test("로그인 전 /me → 401 UNAUTHENTICATED", async () => {
    expect(await call("/me")).toMatchObject({ status: 401, body: { error: { code: "UNAUTHENTICATED" } } });
  });

  test("틀린 비밀번호 5번 → 6번째는 429 LOGIN_LOCKED", async () => {
    for (let i = 0; i < 5; i++) expect((await call("/auth/login", { method: "POST", body: { ...DEMO, password: "wrong1234" } })).body.error.code).toBe("INVALID_CREDENTIALS");
    const r = await login();
    expect(r).toMatchObject({ status: 429, body: { error: { code: "LOGIN_LOCKED", details: { retry_after: 900 } } } });
  });

  test("로그인 → /me에 학과·직무 · 로그아웃 → 다시 401", async () => {
    expect((await login()).status).toBe(200);
    const me = await call("/me");
    expect(me.body).toMatchObject({ email: DEMO.email, dept: { dept_id: "mjc-itc", years: 3 }, target_job: { job_key: "시스템응용SW개발엔지니어" } });
    expect((await call("/auth/logout", { method: "POST" })).status).toBe(204);
    expect((await call("/me")).status).toBe(401);
  });

  test("가입: 학교 메일 아님 → SCHOOL_NOT_SUPPORTED, 코드 틀림 → 남은 시도, 맞으면 학과 목록과 함께 토큰 → 201", async () => {
    expect((await call("/auth/email/code", { method: "POST", body: { email: "kim@gmail.com", purpose: "signup" } })).body.error.code).toBe("SCHOOL_NOT_SUPPORTED");
    expect((await call("/auth/email/code", { method: "POST", body: { email: DEMO.email, purpose: "signup" } })).status).toBe(409);
    const email = "new1@mjc.ac.kr";
    expect((await call("/auth/email/code", { method: "POST", body: { email, purpose: "signup" } })).body).toMatchObject({ resend_after: 60 });
    expect((await call("/auth/email/code", { method: "POST", body: { email, purpose: "signup" } })).body.error.code).toBe("RESEND_TOO_SOON");
    const bad = await call("/auth/email/verify", { method: "POST", body: { email, purpose: "signup", code: "000000" } });
    expect(bad.body.error).toMatchObject({ code: "CODE_INVALID", details: { attempts_left: 4 } });
    const v = await call("/auth/email/verify", { method: "POST", body: { email, purpose: "signup", code: MOCK_CODE } });
    expect(v.body.departments.map((d: { dept_id: string }) => d.dept_id)).toContain("mjc-electrical");
    expect(v.body.entry_years).toEqual([2024, 2025, 2026]);
    const weak = await call("/auth/signup", { method: "POST", body: { verify_token: v.body.verify_token, password: "short", dept_id: "mjc-electrical", entry_year: 2026, consent_privacy: true } });
    expect(weak.body.error.code).toBe("WEAK_PASSWORD");
    const s = await call("/auth/signup", { method: "POST", body: { verify_token: v.body.verify_token, password: "abcd1234!", dept_id: "mjc-electrical", entry_year: 2026, consent_privacy: true } });
    expect(s).toMatchObject({ status: 201, body: { email, dept: { dept_id: "mjc-electrical" }, target_job: null } });
  });

  test("가입: 학과마다 입학년도별 학년 수를 주고, 넘는 학년은 400 VALIDATION_FAILED(fields.cur_year) (C31)", async () => {
    const email = "new2@mjc.ac.kr";
    await call("/auth/email/code", { method: "POST", body: { email, purpose: "signup" } });
    const v = await call("/auth/email/verify", { method: "POST", body: { email, purpose: "signup", code: MOCK_CODE } });
    const elec = v.body.departments.find((d: { dept_id: string }) => d.dept_id === "mjc-electrical");
    expect(elec.years_by_entry_year).toEqual({ "2024": 2, "2025": 2, "2026": 2 });
    const form = { verify_token: v.body.verify_token, password: "abcd1234!", dept_id: "mjc-electrical", entry_year: 2026, consent_privacy: true };
    const over = await call("/auth/signup", { method: "POST", body: { ...form, cur_year: 3, cur_semester: 1 } });
    expect(over).toMatchObject({ status: 400, body: { error: { code: "VALIDATION_FAILED", fields: { cur_year: expect.any(String) } } } });
    expect((await call("/auth/signup", { method: "POST", body: { ...form, cur_year: 2, cur_semester: 1 } })).status).toBe(201);
  });
});

describe("카탈로그 · 캘린더", () => {
  beforeEach(async () => void (await login()));

  test("로드맵: 없는 직무 → 400 INVALID_JOB, 내 학과는 이수 표시", async () => {
    expect((await call("/depts/mjc-itc/roadmap?job=없는직무")).body.error.code).toBe("INVALID_JOB");
    const r = await call("/depts/mjc-itc/roadmap?job=시스템응용SW개발엔지니어");
    const t11 = r.body.terms[0];
    expect(t11.term).toBe("1-1");
    expect(t11.courses.every((c: { my_status: string }) => c.my_status === "completed")).toBe(true);
    const other = await call("/depts/mjc-electrical/roadmap");
    expect(other.body.terms.flatMap((t: { courses: { my_status: string | null }[] }) => t.courses).every((c: { my_status: string | null }) => c.my_status === null)).toBe(true);
  });

  test("PATCH /me 학과를 바꾸면 없는 직무는 비워진다", async () => {
    const r = await call("/me", { method: "PATCH", body: { dept_id: "mjc-electrical" } });
    expect(r.body).toMatchObject({ dept: { dept_id: "mjc-electrical" }, target_job: null });
  });

  test("PATCH /me 바꾼 학과에서 지금 학년이 범위를 넘으면 400 — 자동으로 지우지 않는다 (C31)", async () => {
    // 데모 계정은 2학년 → 전공심화(1년)로만 바꾸면 범위 밖
    const over = await call("/me", { method: "PATCH", body: { dept_id: "mjc-adv-itc" } });
    expect(over).toMatchObject({ status: 400, body: { error: { code: "VALIDATION_FAILED", fields: { cur_year: expect.any(String) } } } });
    expect((await call("/me")).body).toMatchObject({ dept: { dept_id: "mjc-itc" }, cur_year: 2 });
    const ok = await call("/me", { method: "PATCH", body: { dept_id: "mjc-adv-itc", cur_year: 1 } });
    expect(ok).toMatchObject({ status: 200, body: { dept: { dept_id: "mjc-adv-itc" }, cur_year: 1 } });
  });

  test("자격증 일정: 회차만 고르면 응시일 = 시험 시작일, 기간 밖 응시일은 400", async () => {
    const rounds = await call("/certs/qnet-2290/rounds?year=2026");
    const r3 = rounds.body.items.find((r: { impl_seq: number }) => r.impl_seq === 3);
    const ok = await call("/me/events", { method: "POST", body: { kind: "cert", cert_id: "qnet-2290", round_id: r3.round_id, round_phase: "practical", period: { start: "2026-10-19", end: "2026-11-13" } } });
    expect(ok).toMatchObject({ status: 201, body: { title: "정보처리산업기사 준비", key_date: "2026-10-24", round: { phase: "practical" } } });
    const out = await call("/me/events", { method: "POST", body: { kind: "cert", cert_id: "qnet-2290", round_id: r3.round_id, round_phase: "practical", key_date: "2026-12-01" } });
    expect(out.body.error.code).toBe("DATE_OUTSIDE_ROUND");
  });

  test("프로젝트 일정 오류는 fields로, 조회 92일 초과는 RANGE_TOO_LONG", async () => {
    const bad = await call("/me/events", { method: "POST", body: { kind: "project", period: { start: "2026-11-10", end: "2026-11-01" } } });
    expect(bad.body.error).toMatchObject({ code: "VALIDATION_FAILED", fields: { title: expect.any(String), "period.end": "종료일이 시작일보다 빠릅니다." } });
    expect((await call("/me/events?from=2026-01-01&to=2026-06-01")).body.error.code).toBe("RANGE_TOO_LONG");
  });

  test("11월 조회: 6주 42일 · 11-16~20은 겹침 4", async () => {
    const r = await call("/me/events?from=2026-11-01&to=2026-12-12");
    expect(r.body.days).toHaveLength(42);
    expect(r.body.days.find((d: { date: string }) => d.date === "2026-11-18")).toMatchObject({ level: 4 });
    expect(r.body.events.map((e: { title: string }) => e.title)).toContain("캡스톤디자인II 최종 발표");
  });
});
