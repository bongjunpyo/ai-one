// @vitest-environment node
// 목 서버를 실제 HTTP처럼 불러 본다 — 화면이 쓰는 흐름(로그인 → 로드맵 → 일정)이 명세 오류 코드대로 도는지.
import { afterAll, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { server } from "./server";
import { ADMIN, db, DEMO, MOCK_CODE, resetMockDb } from "./state";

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

describe("자격증 공통 자료는 로그인 없이 (C24)", () => {
  test("검색 · 상세 · 회차 200 — 로그인 전 상세는 학교 자료(연결 과목)를 빼고 준다", async () => {
    expect((await call("/certs?q=정보처리")).status).toBe(200);
    expect((await call("/certs/qnet-2290/rounds?year=2026")).status).toBe(200);
    const anon = await call("/certs/qnet-2290?dept_id=mjc-itc&entry_year=2026");
    expect(anon.status).toBe(200);
    expect(anon.body.subjects.written.every((s: { linked_courses: unknown[] }) => s.linked_courses.length === 0)).toBe(true);
    await login();
    const mine = await call("/certs/qnet-2290?dept_id=mjc-itc&entry_year=2026");
    expect(mine.body.subjects.written.some((s: { linked_courses: unknown[] }) => s.linked_courses.length > 0)).toBe(true);
  });
});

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
    expect(me.body).toMatchObject({
      email: DEMO.email, name: "홍길동", verification: { status: "approved" }, dept: { dept_id: "mjc-itc", years: 3 }, target_job: { job_key: "시스템응용SW개발엔지니어" },
    });
    expect((await call("/auth/logout", { method: "POST" })).status).toBe(204);
    expect((await call("/me")).status).toBe(401);
  });

  test("가입(C32): 아무 이메일 → 코드 틀림 → 남은 시도, 맞으면 학교별 학과 목록과 토큰 → school_id 필수 → 201 · 인증 none", async () => {
    expect((await call("/auth/email/code", { method: "POST", body: { email: DEMO.email, purpose: "signup" } })).status).toBe(409);
    const email = "kim@gmail.com";
    const code = await call("/auth/email/code", { method: "POST", body: { email, purpose: "signup" } });
    expect(code.body).toEqual({ expires_in: 180, resend_after: 60 });
    expect((await call("/auth/email/code", { method: "POST", body: { email, purpose: "signup" } })).body.error.code).toBe("RESEND_TOO_SOON");
    const bad = await call("/auth/email/verify", { method: "POST", body: { email, purpose: "signup", code: "000000" } });
    expect(bad.body.error).toMatchObject({ code: "CODE_INVALID", details: { attempts_left: 4 } });
    const v = await call("/auth/email/verify", { method: "POST", body: { email, purpose: "signup", code: MOCK_CODE } });
    expect(v.body.schools).toHaveLength(1);
    expect(v.body.schools[0]).toMatchObject({ school_id: "mjc", name: "명지전문대학", entry_years: [2024, 2025, 2026] });
    expect(v.body.schools[0].departments.map((d: { dept_id: string }) => d.dept_id)).toContain("mjc-electrical");
    const form = { verify_token: v.body.verify_token, password: "abcd1234!", school_id: "mjc", dept_id: "mjc-electrical", entry_year: 2026, consent_privacy: true };
    expect((await call("/auth/signup", { method: "POST", body: { ...form, password: "short" } })).body.error.code).toBe("WEAK_PASSWORD");
    expect((await call("/auth/signup", { method: "POST", body: { ...form, school_id: "nowhere" } })).body.error.code).toBe("INVALID_SCHOOL");
    const s = await call("/auth/signup", { method: "POST", body: form });
    expect(s).toMatchObject({ status: 201, body: { email, name: null, dept: { dept_id: "mjc-electrical" }, target_job: null, verification: { status: "none", doc_type: null } } });
  });

  test("가입: 학과마다 입학년도별 학년 수를 주고, 넘는 학년은 400 VALIDATION_FAILED(fields.cur_year) (C31)", async () => {
    const email = "new2@mjc.ac.kr";
    await call("/auth/email/code", { method: "POST", body: { email, purpose: "signup" } });
    const v = await call("/auth/email/verify", { method: "POST", body: { email, purpose: "signup", code: MOCK_CODE } });
    const elec = v.body.schools[0].departments.find((d: { dept_id: string }) => d.dept_id === "mjc-electrical");
    expect(elec.years_by_entry_year).toEqual({ "2024": 2, "2025": 2, "2026": 2 });
    const form = { verify_token: v.body.verify_token, password: "abcd1234!", school_id: "mjc", dept_id: "mjc-electrical", entry_year: 2026, consent_privacy: true };
    const over = await call("/auth/signup", { method: "POST", body: { ...form, cur_year: 3, cur_semester: 1 } });
    expect(over).toMatchObject({ status: 400, body: { error: { code: "VALIDATION_FAILED", fields: { cur_year: expect.any(String) } } } });
    expect((await call("/auth/signup", { method: "POST", body: { ...form, cur_year: 2, cur_semester: 1 } })).status).toBe(201);
  });
});

describe("학생 인증 (C32~C34)", () => {
  const upload = async (f: { doc_type?: string; name?: string; file?: File }) => {
    const fd = new FormData();
    if (f.doc_type) fd.append("doc_type", f.doc_type);
    if (f.name !== undefined) fd.append("name", f.name);
    if (f.file) fd.append("file", f.file);
    const res = await fetch(BASE + "/me/verification", { method: "POST", body: fd });
    return { status: res.status, body: await res.json() };
  };
  const img = (name = "card.jpg", type = "image/jpeg", size = 2048) => new File([new Uint8Array(size)], name, { type });
  const ok = { doc_type: "student_card", name: "홍길동", file: img() };

  beforeEach(async () => {
    const email = "kim@gmail.com";
    await call("/auth/email/code", { method: "POST", body: { email, purpose: "signup" } });
    const v = await call("/auth/email/verify", { method: "POST", body: { email, purpose: "signup", code: MOCK_CODE } });
    await call("/auth/signup", { method: "POST", body: { verify_token: v.body.verify_token, password: "abcd1234!", school_id: "mjc", dept_id: "mjc-itc", entry_year: 2026, consent_privacy: true } });
  });

  test("제출 → 201 인증 대기 · /me에 반영 · 대기 중에 또 내면 409", async () => {
    expect((await call("/me/verification")).body).toMatchObject({ status: "none" });
    const r = await upload(ok);
    expect(r).toMatchObject({ status: 201, body: { status: "pending", doc_type: "student_card", decided_at: null, reject_reason: null } });
    expect(r.body.submitted_at).toEqual(expect.any(String));
    expect((await call("/me")).body.verification.status).toBe("pending");
    expect((await upload(ok)).body.error.code).toBe("VERIFICATION_EXISTS");
  });

  test("JPEG · PNG만 · 10MB 초과 413 · 얼굴 못 찾음 · 글자 못 읽음 → 저장 안 됨", async () => {
    expect((await upload({ ...ok, file: img("card.gif", "image/gif") })).body.error.code).toBe("FILE_TYPE");
    expect((await upload({ ...ok, file: img("big.jpg", "image/jpeg", 10 * 1024 * 1024 + 1) })).status).toBe(413);
    // 목은 파일 이름으로 OCR 결과를 흉내 낸다 (noface · blur)
    expect((await upload({ ...ok, file: img("noface.jpg") })).body.error.code).toBe("DOC_FACE_NOT_FOUND");
    expect((await upload({ ...ok, doc_type: "enrollment_cert", file: img("blur.png", "image/png") })).body.error.code).toBe("DOC_UNREADABLE");
    expect((await upload({ ...ok, name: "" })).body.error).toMatchObject({ code: "VALIDATION_FAILED", fields: { name: expect.any(String) } });
    expect((await call("/me/verification")).body.status).toBe("none");
  });

  test("하루 5번(실패 포함)을 넘으면 429 VERIFY_LIMIT", async () => {
    for (let i = 0; i < 5; i++) await upload({ ...ok, file: img("blur.jpg") });
    expect((await upload(ok)).body.error).toMatchObject({ code: "VERIFY_LIMIT", details: { retry_after: expect.any(Number) } });
  });

  test("반려된 뒤에는 다시 낼 수 있다", async () => {
    await upload(ok);
    const u = db.users.find((x) => x.email === "kim@gmail.com")!;
    u.verification = { ...u.verification, status: "rejected", decided_at: "2026-10-27T16:05:00+09:00", reject_reason: "사진이 흐려요." };
    expect((await upload(ok)).body.status).toBe("pending");
  });
});

describe("관리자 (C35 · C41, FE-14)", () => {
  test("관리자가 아니면 403 FORBIDDEN, 로그인 전 401", async () => {
    expect((await call("/admin/users")).status).toBe(401);
    await login();
    for (const p of ["/admin/verifications", "/admin/users"]) expect((await call(p)).body.error.code).toBe("FORBIDDEN");
    expect((await call("/admin/verifications/2/approve", { method: "POST" })).status).toBe(403);
  });

  test("요청 목록(오래된 것부터) · 승인 → 사진 지움 · 다시 승인 409 · 반려 사유 필수", async () => {
    await call("/auth/login", { method: "POST", body: ADMIN });
    const list = (await call("/admin/verifications")).body.items;
    expect(list.map((v: { claimed_name: string }) => v.claimed_name)).toEqual(["이서준", "김하늘", "박지우"]);
    expect(list[0]).toMatchObject({ email: "s1@example.com", school_match: false, name_match: true, status: "pending", has_image: true });
    const ok = await call(`/admin/verifications/${list[0].verification_id}/approve`, { method: "POST" });
    expect(ok.body).toMatchObject({ status: "approved", has_image: false, decided_at: expect.any(String) });
    expect((await call(`/admin/verifications/${list[0].verification_id}/approve`, { method: "POST" })).body.error.code).toBe("ALREADY_DECIDED");
    expect((await call(`/admin/verifications/${list[1].verification_id}/reject`, { method: "POST", body: { reason: "  " } })).body.error.code).toBe("VALIDATION_FAILED");
    expect((await call(`/admin/verifications/${list[1].verification_id}/reject`, { method: "POST", body: { reason: "사진이 흐려요." } })).body).toMatchObject({ status: "rejected", reject_reason: "사진이 흐려요." });
    expect((await call("/admin/verifications?status=rejected")).body.items).toHaveLength(2);
  });

  test("회원 목록(최근 가입부터 · q) · 관리자 줄은 이름 null · 상태 none · 관리자 탈퇴 처리 409 · 없는 번호 404", async () => {
    await call("/auth/login", { method: "POST", body: ADMIN });
    const users = (await call("/admin/users")).body.items;
    expect(users[0].created_at >= users[1].created_at).toBe(true);
    const me = users.find((u: { email: string }) => u.email === ADMIN.email);
    expect(me).toMatchObject({ is_admin: true, name: null, verification_status: "none" });
    expect((await call("/admin/users?q=S4@EXAMPLE")).body.items.map((u: { email: string }) => u.email)).toEqual(["s4@example.com"]);
    expect((await call(`/admin/users/${me.user_id}`, { method: "DELETE" })).body.error.code).toBe("CANNOT_DELETE_ADMIN");
    expect((await call("/admin/users/999", { method: "DELETE" })).status).toBe(404);
    const s4 = users.find((u: { email: string }) => u.email === "s4@example.com");
    expect((await call(`/admin/users/${s4.user_id}`, { method: "DELETE" })).status).toBe(204);
    expect(db.users.some((u) => u.email === "s4@example.com")).toBe(false);
  });
});

describe("학생 인증 승인 전 막기 (C40 · 서버 approved_user와 같음)", () => {
  beforeEach(async () => void (await login()));
  const demo = () => db.users.find((u) => u.email === DEMO.email)!;
  const pending = () => void (demo().verification = { status: "pending", doc_type: "student_card", submitted_at: "2026-11-03T09:00:00+09:00", decided_at: null, reject_reason: null });

  test("승인 전이면 학교 자료 · 내 자료 403 VERIFICATION_REQUIRED, 계정 · 서류 인증 · 공개 자격증은 그대로", async () => {
    pending();
    for (const p of ["/depts", "/depts/mjc-itc/roadmap", "/me/events?from=2026-11-01&to=2026-11-30", "/me/courses", "/me/progress", "/me/certs"]) {
      const r = await call(p);
      expect([p, r.status, r.body.error?.code]).toEqual([p, 403, "VERIFICATION_REQUIRED"]);
    }
    expect((await call("/me/courses", { method: "PUT", body: { items: [] } })).status).toBe(403);
    expect((await call("/me")).status).toBe(200);
    expect((await call("/me/verification")).status).toBe(200);
    expect((await call("/certs?q=정보처리")).status).toBe(200);
    // 공개 자격증 상세는 되지만 학교 자료(연결 과목)는 로그인 전처럼 빈다
    const d = await call("/certs/qnet-2290?dept_id=mjc-itc");
    expect(d.status).toBe(200);
    expect(d.body.subjects.written.every((s: { linked_courses: unknown[] }) => s.linked_courses.length === 0)).toBe(true);
  });

  test("승인됐거나 관리자면 그대로 200", async () => {
    expect((await call("/depts")).status).toBe(200);
    pending();
    demo().is_admin = true;
    expect((await call("/depts")).status).toBe(200);
    expect((await call("/me")).body.is_admin).toBe(true);
  });

  test("로그인 전에는 막기보다 401이 먼저", async () => {
    await call("/auth/logout", { method: "POST" });
    expect((await call("/depts")).status).toBe(401);
  });
});

describe("카탈로그 · 캘린더", () => {
  beforeEach(async () => void (await login()));

  test("로드맵: 없는 직무 → 400 INVALID_JOB, 내 학과는 이수 표시(시연 계정은 교과과정표 1학년 과목만 이수)", async () => {
    expect((await call("/depts/mjc-itc/roadmap?job=없는직무")).body.error.code).toBe("INVALID_JOB");
    const r = await call("/depts/mjc-itc/roadmap?job=시스템응용SW개발엔지니어");
    const t11 = r.body.terms[0];
    expect(t11.term).toBe("1-1");
    const fromCurriculum = t11.courses.filter((c: { liberal?: unknown }) => !c.liberal);
    expect(fromCurriculum.length).toBeGreaterThan(0);
    expect(fromCurriculum.every((c: { my_status: string }) => c.my_status === "completed")).toBe(true);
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

describe("2부 진행 (FE-10) — 이수 과목 · 진행률 · 내 자격증", () => {
  test("시연 계정은 1학년 9과목 이수 → 전공 27/66 · 교양 0/10(C42) · 교양필수 0/3 · 학기 2/6, 총 졸업학점은 안내만", async () => {
    await login();
    const p = await call("/me/progress");
    expect(p.body.items.map((i: { key: string; done: number; required: number; ok: boolean }) => [i.key, i.done, i.required, i.ok])).toEqual([
      ["major_min", 27, 66, false],
      ["liberal_min", 0, 10, false],
      ["liberal_required_min", 0, 3, false],
      ["min_semesters", 2, 6, false],
    ]);
    expect(p.body.advisory[0].label).toBe("총 졸업학점");
  });

  test("PUT /me/courses는 통째로 교체 · 없는 과목은 UNKNOWN_COURSE(details.course_ids)", async () => {
    await login();
    const bad = await call("/me/courses", { method: "PUT", body: { items: [{ course_id: "mjc-itc-없는과목", status: "completed" }] } });
    expect([bad.status, bad.body.error.code, bad.body.error.details.course_ids]).toEqual([400, "UNKNOWN_COURSE", ["mjc-itc-없는과목"]]);
    const ok = await call("/me/courses", { method: "PUT", body: { items: [{ course_id: "mjc-itc-운영체제", status: "completed" }] } });
    expect(ok.body.items).toEqual([{ course_id: "mjc-itc-운영체제", status: "completed", taken_year: null, taken_semester: null }]);
    expect((await call("/me/progress")).body.items[0]).toMatchObject({ done: 3 });
  });

  test("내 자격증: 덮어쓰기 PUT · 없는 자격증 404 · 삭제 204", async () => {
    await login();
    expect((await call("/me/certs")).body.items.map((c: { cert: { cert_id: string } }) => c.cert.cert_id)).toEqual(["qnet-6921"]);
    const put = await call("/me/certs/kait-linux", { method: "PUT", body: { status: "acquired", acquired_on: "2026-07-20" } });
    expect(put.body).toMatchObject({ cert: { cert_id: "kait-linux" }, status: "acquired", acquired_on: "2026-07-20", self_reported: true });
    expect((await call("/me/certs/nope", { method: "PUT", body: { status: "acquired" } })).status).toBe(404);
    expect((await call("/me/certs/kait-linux", { method: "DELETE" })).status).toBe(204);
    expect((await call("/me/certs/kait-linux", { method: "DELETE" })).status).toBe(404);
  });
});

describe("목 2부 — 실제 서버와 같은 출처 (#71 리뷰)", () => {
  const nextOf = async (certId: string) =>
    (await call("/depts/mjc-itc/certs?entry_year=2026")).body.items.find((c: { cert_id: string | null }) => c.cert_id === certId)?.next_round;

  test("필기 합격은 내 자격증 상태에서 — written_passed를 적으면 실기 회차가 다음 회차로", async () => {
    await login();
    expect(await nextOf("qnet-2290")).toBeNull();
    await call("/me/certs/qnet-2290", { method: "PUT", body: { status: "written_passed" } });
    expect(await nextOf("qnet-2290")).toMatchObject({ phase: "practical" });
  });

  test("계획 과목은 로드맵 my_status=planned · 그 자격증 회차가 아니면 INVALID_ROUND", async () => {
    await login();
    await call("/me/courses", { method: "PUT", body: { items: [{ course_id: "mjc-itc-운영체제", status: "planned" }] } });
    const r = await call("/depts/mjc-itc/roadmap?entry_year=2026");
    const os = r.body.terms.flatMap((t: { courses: { course_id: string; my_status: string | null }[] }) => t.courses).find((c: { course_id: string }) => c.course_id === "mjc-itc-운영체제");
    expect(os.my_status).toBe("planned");
    const bad = await call("/me/certs/qnet-2290", { method: "PUT", body: { status: "registered", target_round_id: 999 } });
    expect([bad.status, bad.body.error.code]).toEqual([400, "INVALID_ROUND"]);
  });
});

describe("챗봇 (FE-12 · 명세 POST /chat)", () => {
  const ask = (body: unknown) => call("/chat", { method: "POST", body });

  test("로그인 전 401 · 승인 전 403 VERIFICATION_REQUIRED", async () => {
    expect((await ask({ question: "기말고사" })).status).toBe(401);
    db.users[0].verification = { ...db.users[0].verification, status: "pending" };
    await login();
    expect((await ask({ question: "기말고사" })).body.error.code).toBe("VERIFICATION_REQUIRED");
  });

  test("빈 질문 · 300자 초과 · 대화 5개는 400 VALIDATION_FAILED(fields)", async () => {
    await login();
    expect((await ask({ question: "  " })).body.error.fields.question).toBeDefined();
    expect((await ask({ question: "가".repeat(301) })).body.error.fields.question).toBeDefined();
    const five = Array.from({ length: 5 }, () => ({ role: "user", content: "q" }));
    expect((await ask({ question: "기말고사", history: five })).body.error.fields.history).toBeDefined();
  });

  test("동의 없음 → search_only · no_consent, 동의하면 ai + [1]부터 출처, 찾은 글 없으면 고정 문구", async () => {
    await login();
    const off = await ask({ question: "기말고사 언제야" });
    expect(off.body).toMatchObject({ mode: "search_only", answer: null, reason: "no_consent" });
    expect(off.body.sources.length).toBeGreaterThan(0);
    db.users[0].consent_ai = true;
    const on = await ask({ question: "기말고사 언제야" });
    expect(on.body).toMatchObject({ mode: "ai", reason: null });
    expect(on.body.answer).toMatch(/\[1\]/);
    expect((await ask({ question: "쿼카체육대회" })).body).toEqual({ mode: "ai", answer: "공지에서 찾지 못했어요. 학사지원팀에 문의해 주세요.", reason: null, sources: [] });
  });
});
