// MSW 핸들러 — 명세 1부(화면 01~05) 경로 전부 + /health + 2부 진행(이수 · 진행률 · 내 자격증, FE-10) · 포트폴리오 PDF(FE-11). 오류 코드·상태는 명세 표 그대로.
import { delay, http, HttpResponse, type JsonBodyType } from "msw";
import {
  buildRoadmap, catalog, certDetail, certRounds, certBrief, courseExists, dayLoads, daysBetween, deptCertCards, getDept, gradProgress, jobKey,
  listDepts, listJobs, MOCK_TODAY, resolveEntryYear, searchCerts,
} from "./catalog";
import { mockChat } from "./chat";
import { currentUser, db, meOf, MOCK_CODE, NO_VERIFICATION, session, type MockCert, type MockUser, type MockVerification } from "./state";
import type { SignupBody } from "@/api/queries";
import type { CalendarEvent, ChatIn, DateRange, Dept, DocType, EventInput, EventPatch, PortfolioBody, UserCert, UserCourse } from "@/api/types";
import { gradesOf } from "@/lib/grades";
import { isStrongPassword, PW_RULE } from "@/lib/password";

const P = (p: string) => `*/api/v1${p}`;
const ok = (body: JsonBodyType, status = 200) => HttpResponse.json(body, { status });
const noContent = () => new HttpResponse(null, { status: 204 });
const err = (status: number, code: string, message: string, extra: { fields?: Record<string, string>; details?: Record<string, unknown> } = {}) =>
  HttpResponse.json({ error: { code, message, ...extra } }, { status });
const unauth = () => err(401, "UNAUTHENTICATED", "로그인이 필요해요.");
const notFound = () => err(404, "NOT_FOUND", "찾을 수 없습니다.");
const body = async <T,>(req: Request): Promise<Partial<T>> => ((await req.json().catch(() => ({}))) ?? {}) as Partial<T>;
const num = (v: string | null) => (v === null || v === "" ? undefined : Number(v));
/** C31 — 지금 학년이 그 학과·입학년도 교육과정의 학년 수를 넘으면 400 (가입 · PATCH /me). 자동으로 지우지 않는다. */
const curYearOver = (dept: Dept, entryYear: number, curYear: number | null | undefined) => {
  const max = gradesOf(dept, entryYear);
  return curYear != null && curYear > max
    ? err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields: { cur_year: `그 입학년도 교육과정은 ${max}학년까지예요.` } })
    : null;
};

const SCHOOL = { school_id: catalog.school.school_id, name: catalog.school.name };
// 학생 인증 승인 전(관리자 제외)이면 학교 자료 · 내 자료는 403 — 서버 deps.approved_user와 같은 기준 (C40, 명세 VerificationRequired)
const canUse = (u: MockUser) => !!u.is_admin || u.verification.status === "approved";
const GATED = ["/depts", "/depts/*", "/me/events", "/me/events/*", "/me/courses", "/me/progress", "/me/recommendations", "/me/todo", "/me/certs", "/me/certs/*", "/me/activities", "/me/activities/*", "/me/portfolio.pdf", "/chat"];
const verificationGate = GATED.map((p) =>
  http.all(P(p), () => {
    const u = currentUser();
    // 로그인 전(401)과 승인 뒤는 다음 핸들러가 그대로 처리한다
    if (u && !canUse(u)) return err(403, "VERIFICATION_REQUIRED", "학생 인증이 승인된 뒤에 쓸 수 있어요.");
  }),
);
const DOC_TYPES: DocType[] = ["student_card", "enrollment_cert", "admission_letter"];
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const verifyToken = (purpose: string, email: string) => `mock-verify:${purpose}:${email.toLowerCase()}`;
const parseVerify = (t: string | undefined, purpose: string) => {
  const m = t?.match(/^mock-verify:(signup|reset_password):(.+)$/);
  return m && m[1] === purpose ? m[2] : null;
};

/** 관리자만 — 아니면 401 · 403 응답을 돌려준다 */
function adminOr(): MockUser | Response {
  const a = currentUser();
  if (!a) return unauth();
  if (!a.is_admin) return err(403, "FORBIDDEN", "관리자만 쓸 수 있어요.");
  return a;
}
const adminVerification = (v: MockVerification) => {
  const u = db.users.find((x) => x.user_id === v.user_id);
  return { verification_id: v.verification_id, user_id: v.user_id, email: u?.email ?? "", school: SCHOOL, doc_type: v.doc_type, claimed_name: v.claimed_name, school_match: v.school_match, name_match: v.name_match, status: v.status, reject_reason: v.reject_reason, created_at: v.created_at, decided_at: v.decided_at, has_image: v.has_image };
};
const adminUser = (u: MockUser) => {
  const dept = getDept(u.dept_id)!;
  // 관리자 줄은 이름 null · 상태 none (명세 AdminUser, 서버 BE-13과 같음)
  return { user_id: u.user_id, email: u.email, name: u.is_admin ? null : u.verification.status === "approved" ? u.name : null, school: SCHOOL, dept: { dept_id: dept.dept_id, name: dept.name }, entry_year: u.entry_year, verification_status: u.is_admin ? "none" : u.verification.status, is_admin: !!u.is_admin, created_at: u.created_at };
};
/** 승인 · 반려 — 사진을 지우고(C34) 사용자 상태를 바꾼다. 승인이면 이름을 남긴다. */
function decide(id: number, status: "approved" | "rejected", reason: string | null) {
  const a = adminOr();
  if (a instanceof Response) return a;
  const v = db.verifications.find((x) => x.verification_id === id);
  if (!v) return notFound();
  if (v.status !== "pending") return err(409, "ALREADY_DECIDED", "이미 승인 · 반려한 요청이에요.");
  const at = new Date().toISOString();
  Object.assign(v, { status, reject_reason: reason, decided_at: at, has_image: false });
  const u = db.users.find((x) => x.user_id === v.user_id);
  if (u) {
    u.verification = { ...u.verification, status, decided_at: at, reject_reason: reason };
    if (status === "approved") u.name = v.claimed_name;
  }
  return ok(adminVerification(v));
}
/** 목 가린 사진 — 학생증 모양 그림에 얼굴 · 학번 · 생년월일 자리를 검게 */
function maskedCardSvg(name: string) {
  const esc = name.replace(/[<&>]/g, "");
  return `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="404" viewBox="0 0 640 404"><rect width="640" height="404" rx="24" fill="#eef1ee"/><rect width="640" height="88" rx="24" fill="#2c5a4e"/><rect y="64" width="640" height="24" fill="#2c5a4e"/><text x="36" y="56" font-size="28" font-weight="700" fill="#fff" font-family="sans-serif">명지전문대학</text><text x="604" y="54" font-size="18" font-weight="700" fill="#fff" text-anchor="end" font-family="sans-serif">STUDENT ID</text><rect x="36" y="124" width="170" height="224" rx="8" fill="#222"/><text x="121" y="242" font-size="18" fill="#fff" text-anchor="middle" font-family="sans-serif">얼굴 가림</text><text x="250" y="160" font-size="24" fill="#222" font-family="sans-serif">이름 ${esc}</text><text x="250" y="212" font-size="22" fill="#222" font-family="sans-serif">학번</text><rect x="310" y="190" width="180" height="28" rx="4" fill="#222"/><text x="250" y="264" font-size="22" fill="#222" font-family="sans-serif">생년월일</text><rect x="350" y="242" width="160" height="28" rx="4" fill="#222"/><text x="250" y="316" font-size="22" fill="#222" font-family="sans-serif">정보통신공학과</text><text x="604" y="384" font-size="14" fill="#888" text-anchor="end" font-family="sans-serif">목 · 가린 사진 예시</text></svg>`;
}

/** 학과·연도·직무 쿼리를 해석한다. 잘못된 직무면 INVALID_JOB 응답. */
function catalogQuery(url: URL, deptId: string, u: MockUser) {
  const dept = getDept(deptId);
  if (!dept) return { error: notFound() } as const;
  const entryYear = resolveEntryYear(dept, num(url.searchParams.get("entry_year")), u.dept_id === deptId ? u.entry_year : null);
  if (entryYear === null) return { error: err(400, "INVALID_ENTRY_YEAR", "그 입학년도의 교육과정이 없어요.") } as const;
  const jobParam = url.searchParams.get("job");
  const job = jobParam ? listJobs(deptId, entryYear).find((j) => j.job_key === jobKey(jobParam)) ?? null : null;
  if (jobParam && !job) return { error: err(400, "INVALID_JOB", "이 학과에 없는 직무예요.") } as const;
  return { dept, entryYear, job } as const;
}

const coursesOut = (u: MockUser): UserCourse[] => [
  ...u.completed.map((course_id) => ({ course_id, status: "completed" as const, taken_year: null, taken_semester: null })),
  ...u.planned.map((course_id) => ({ course_id, status: "planned" as const, taken_year: null, taken_semester: null })),
];
const certOut = (c: MockCert): UserCert => ({
  cert: certBrief(c.cert_id)!, status: c.status, target_round: null, acquired_on: c.acquired_on, score: c.score, score_expires_on: c.score_expires_on,
  self_reported: true, updated_at: c.updated_at,
});
const CERT_STATUS = ["interested", "preparing", "registered", "written_passed", "acquired"];
const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

const range = (r: DateRange | null | undefined) => (r ? { start: r.start, end: r.end } : null);
const eventsOf = (u: MockUser) => db.events.filter((e) => e.user_id === u.user_id);

/** 일정 검증 (명세 POST /me/events · B9). 성공하면 저장할 필드를 돌려준다. */
function validateEvent(kind: "cert" | "project", b: Partial<EventInput>) {
  const fields: Record<string, string> = {};
  if (kind === "project" && !b.title?.trim()) fields.title = "프로젝트 이름을 적어 주세요.";
  if (b.period && b.period.end < b.period.start) fields["period.end"] = "종료일이 시작일보다 빠릅니다.";
  if (b.round_id != null && !b.round_phase) fields.round_phase = "회차를 고르면 필기/실기를 정해 주세요.";
  let keyDate = b.key_date ?? null;
  let round: CalendarEvent["round"] = null;
  let cert = null;
  if (kind === "cert") {
    if (b.cert_id) {
      cert = certBrief(b.cert_id);
      if (!cert) return { error: err(400, "INVALID_CERT", "없는 자격증이에요.") };
    }
    if (b.round_id != null && b.round_phase && b.cert_id) {
      const r = certRounds(b.cert_id, {}).find((x) => x.round_id === b.round_id);
      if (!r) return { error: err(400, "INVALID_ROUND", "그 자격증의 회차가 아니에요.") };
      const exam = b.round_phase === "written" ? r.written_exam : r.practical_exam;
      if (!keyDate) keyDate = exam?.start ?? null;
      else if (exam && (keyDate < exam.start || keyDate > exam.end)) return { error: err(400, "DATE_OUTSIDE_ROUND", "응시일이 회차 시험 기간 밖이에요.") };
      round = { round_id: r.round_id, label: r.label, phase: b.round_phase };
    }
  } else if (b.cert_id || b.round_id) return { error: err(400, "VALIDATION_FAILED", "프로젝트에는 자격증 · 회차를 넣을 수 없어요.") };
  if (!b.period && !keyDate) fields.period = "기간이나 날짜 중 하나는 필요해요.";
  if (Object.keys(fields).length) return { error: err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields }) };
  const title = b.title?.trim() || (cert ? `${cert.name} 준비` : "");
  return { value: { title, cert, round, period: range(b.period), key_date: keyDate, memo: b.memo ?? null } };
}

export const handlers = [
  ...verificationGate,
  http.get(P("/health"), () => ok({ status: "ok", db: true })),

  // ── auth ──
  http.post(P("/auth/email/code"), async ({ request }) => {
    const b = await body<{ email: string; purpose: string }>(request);
    const email = (b.email ?? "").trim().toLowerCase();
    // C32 — 아무 이메일(로그인 아이디). 학교는 이메일로 판별하지 않고 가입 폼에서 고른다
    if (!EMAIL_RE.test(email)) return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields: { email: "이메일 형식이 아니에요." } });
    if (b.purpose === "signup" && db.users.some((u) => u.email === email)) return err(409, "EMAIL_TAKEN", "이미 가입한 이메일이에요.");
    const key = `${b.purpose}:${email}`;
    const prev = db.codes.get(key);
    const wait = prev ? 60 - Math.floor((Date.now() - prev.sentAt) / 1000) : 0;
    if (wait > 0) return err(429, "RESEND_TOO_SOON", "잠시 후 다시 받을 수 있어요.", { details: { retry_after: wait } });
    db.codes.set(key, { attempts: 0, sentAt: Date.now() });
    return ok({ expires_in: 180, resend_after: 60 });
  }),
  http.post(P("/auth/email/verify"), async ({ request }) => {
    const b = await body<{ email: string; purpose: string; code: string }>(request);
    const email = (b.email ?? "").trim().toLowerCase();
    const rec = db.codes.get(`${b.purpose}:${email}`);
    if (!rec) return err(410, "CODE_EXPIRED", "인증번호가 만료됐어요. 다시 받아 주세요.");
    if (rec.attempts >= 5) return err(429, "CODE_LOCKED", "잠시 후 다시 시도해 주세요.", { details: { retry_after: 900 } });
    if (b.code !== MOCK_CODE) {
      rec.attempts += 1;
      return err(400, "CODE_INVALID", "인증번호가 맞지 않아요.", { details: { attempts_left: Math.max(0, 5 - rec.attempts) } });
    }
    const res: Record<string, unknown> = { verify_token: verifyToken(b.purpose ?? "", email), expires_in: 1800 };
    if (b.purpose === "signup") {
      // 준비된 학교만 — 11-06까지는 명지전문대학 하나 (C32)
      res.schools = [{ ...SCHOOL, departments: listDepts(), entry_years: [...new Set(catalog.depts.flatMap((d) => d.entry_years))].sort() }];
    }
    return ok(res as JsonBodyType);
  }),
  http.post(P("/auth/signup"), async ({ request }) => {
    const b = await body<SignupBody>(request);
    const email = parseVerify(b.verify_token, "signup");
    if (!email) return err(401, "VERIFY_TOKEN_INVALID", "인증이 만료됐어요. 처음부터 다시 해 주세요.");
    if (b.consent_privacy !== true) return err(400, "CONSENT_REQUIRED", "개인정보 수집 · 이용에 동의해 주세요.");
    if (!isStrongPassword(b.password ?? "")) return err(400, "WEAK_PASSWORD", `비밀번호는 ${PW_RULE}`);
    if (b.school_id !== SCHOOL.school_id) return err(400, "INVALID_SCHOOL", "가입할 수 있는 학교를 다시 골라 주세요.");
    const dept = getDept(b.dept_id ?? "");
    if (!dept) return err(400, "INVALID_DEPT", "학과를 다시 골라 주세요.");
    const entryYear = b.entry_year ?? Math.max(...dept.entry_years);
    const over = curYearOver(dept, entryYear, b.cur_year);
    if (over) return over;
    if (db.users.some((u) => u.email === email)) return err(409, "EMAIL_TAKEN", "이미 가입한 이메일이에요.");
    const u: MockUser = {
      user_id: db.nextUserId++, email, password: b.password!, name: null, verification: NO_VERIFICATION, verifyTries: 0, dept_id: dept.dept_id, entry_year: entryYear,
      cur_year: b.cur_year ?? null, cur_semester: b.cur_semester ?? null, target_job: null, consent_ai: !!b.consent_ai,
      created_at: new Date().toISOString(), completed: [], planned: [], certs: [],
    };
    db.users.push(u);
    session.set(u.user_id);
    return ok(meOf(u), 201);
  }),
  http.post(P("/auth/login"), async ({ request }) => {
    const b = await body<{ email: string; password: string }>(request);
    const fields: Record<string, string> = {};
    if (!b.email) fields.email = "이메일을 입력해 주세요.";
    if (!b.password) fields.password = "비밀번호를 입력해 주세요.";
    if (Object.keys(fields).length) return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields });
    const email = b.email!.trim().toLowerCase();
    const fails = db.failedLogins.get(email) ?? 0;
    if (fails >= 5) return err(429, "LOGIN_LOCKED", "로그인을 여러 번 실패했어요. 15분 뒤 다시 시도해 주세요.", { details: { retry_after: 900 } });
    const u = db.users.find((x) => x.email === email);
    if (!u || u.password !== b.password) {
      db.failedLogins.set(email, fails + 1);
      return err(401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 맞지 않아요.");
    }
    db.failedLogins.delete(email);
    session.set(u.user_id);
    return ok(meOf(u));
  }),
  http.post(P("/auth/refresh"), () => (currentUser() ? noContent() : err(401, "REFRESH_INVALID", "다시 로그인해 주세요."))),
  http.post(P("/auth/logout"), () => {
    session.set(null);
    return noContent();
  }),
  http.post(P("/auth/password/reset"), async ({ request }) => {
    const b = await body<{ verify_token: string; new_password: string }>(request);
    const email = parseVerify(b.verify_token, "reset_password");
    const u = email ? db.users.find((x) => x.email === email) : undefined;
    if (!u) return err(401, "VERIFY_TOKEN_INVALID", "인증이 만료됐어요. 처음부터 다시 해 주세요.");
    if (!isStrongPassword(b.new_password ?? "")) return err(400, "WEAK_PASSWORD", `비밀번호는 ${PW_RULE}`);
    u.password = b.new_password!;
    session.set(null);
    return noContent();
  }),

  // ── 학생 인증 (C32~C34) ──
  http.get(P("/me/verification"), () => {
    const u = currentUser();
    return u ? ok(u.verification) : unauth();
  }),
  http.post(P("/me/verification"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    if (u.verification.status === "pending" || u.verification.status === "approved") return err(409, "VERIFICATION_EXISTS", "이미 낸 서류가 있어요.");
    if (u.verifyTries >= 5) return err(429, "VERIFY_LIMIT", "오늘은 더 낼 수 없어요. 내일 다시 내 주세요.", { details: { retry_after: 3600 } });
    const form = await request.formData().catch(() => null);
    const docType = String(form?.get("doc_type") ?? "") as DocType;
    const name = String(form?.get("name") ?? "").trim();
    const file = form?.get("file");
    const isFile = (v: unknown): v is File => typeof v === "object" && v !== null && "size" in v && "type" in v; // 환경마다 File 클래스가 달라 instanceof를 쓰지 않는다
    const fields: Record<string, string> = {};
    if (!DOC_TYPES.includes(docType)) fields.doc_type = "서류 종류를 골라 주세요.";
    if (!name || name.length > 30) fields.name = "서류에 적힌 이름을 적어 주세요.";
    if (!isFile(file)) fields.file = "서류 사진을 골라 주세요.";
    if (Object.keys(fields).length || !isFile(file)) return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields });
    if (!["image/jpeg", "image/png"].includes(file.type)) return err(400, "FILE_TYPE", "JPEG · PNG 사진만 낼 수 있어요.");
    if (file.size > 10 * 1024 * 1024) return err(413, "FILE_TOO_LARGE", "10MB 이하 사진만 낼 수 있어요.");
    u.verifyTries += 1;
    // 목은 파일 이름으로 OCR 결과를 흉내 낸다(blur · noface) — 화면 오류 문구 확인용
    if (/blur/i.test(file.name)) return err(400, "DOC_UNREADABLE", "서류 글자를 읽지 못했어요.");
    if (docType === "student_card" && /noface/i.test(file.name)) return err(400, "DOC_FACE_NOT_FOUND", "학생증에서 얼굴 사진을 찾지 못했어요.");
    const at = new Date().toISOString();
    // 관리자 승인 탭이 보는 기록 — 서류 글자 확인 결과는 파일 이름으로 흉내 낸다(otherschool → 학교 불일치, othername → 이름 불일치)
    db.verifications.push({ verification_id: db.nextVerificationId++, user_id: u.user_id, doc_type: docType, claimed_name: name, school_match: !/otherschool/i.test(file.name), name_match: !/othername/i.test(file.name), status: "pending", reject_reason: null, created_at: at, decided_at: null, has_image: true });
    u.verification = { status: "pending", doc_type: docType, submitted_at: at, decided_at: null, reject_reason: null };
    return ok(u.verification, 201);
  }),

  // ── admin (C35 · C41, FE-14) — 관리자가 아니면 403 FORBIDDEN ──
  http.get(P("/admin/verifications"), ({ request }) => {
    const a = adminOr();
    if (a instanceof Response) return a;
    const status = new URL(request.url).searchParams.get("status") ?? "pending";
    if (!["pending", "approved", "rejected"].includes(status)) return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.");
    // 오래된 것부터 (명세)
    const items = db.verifications.filter((v) => v.status === status).sort((x, y) => x.created_at.localeCompare(y.created_at)).map(adminVerification);
    return ok({ items });
  }),
  http.get(P("/admin/verifications/:id/image"), ({ params }) => {
    const a = adminOr();
    if (a instanceof Response) return a;
    const v = db.verifications.find((x) => x.verification_id === Number(params.id));
    if (!v?.has_image) return notFound(); // 승인 · 반려하면 지워진다 (C34)
    return new HttpResponse(maskedCardSvg(v.claimed_name), { headers: { "Content-Type": "image/svg+xml", "Cache-Control": "no-store" } });
  }),
  http.post(P("/admin/verifications/:id/approve"), ({ params }) => decide(Number(params.id), "approved", null)),
  http.post(P("/admin/verifications/:id/reject"), async ({ request, params }) => {
    const reason = String((await body<{ reason: string }>(request)).reason ?? "").trim();
    if (!reason || reason.length > 200) {
      const a = adminOr();
      if (a instanceof Response) return a;
      return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields: { reason: "반려 사유를 200자 안으로 적어 주세요." } });
    }
    return decide(Number(params.id), "rejected", reason);
  }),
  http.get(P("/admin/users"), ({ request }) => {
    const a = adminOr();
    if (a instanceof Response) return a;
    const q = new URL(request.url).searchParams.get("q")?.toLowerCase() ?? "";
    const items = db.users.filter((u) => !q || u.email.toLowerCase().includes(q)).sort((x, y) => y.created_at.localeCompare(x.created_at)).map(adminUser);
    return ok({ items });
  }),
  http.delete(P("/admin/users/:id"), ({ params }) => {
    const a = adminOr();
    if (a instanceof Response) return a;
    const id = Number(params.id);
    const u = db.users.find((x) => x.user_id === id);
    if (!u) return notFound();
    if (u.is_admin) return err(409, "CANNOT_DELETE_ADMIN", "관리자 계정은 탈퇴 처리할 수 없어요.");
    // DELETE /me와 같이 전부 지운다 (결정 41)
    db.users = db.users.filter((x) => x.user_id !== id);
    db.events = db.events.filter((e) => e.user_id !== id);
    db.verifications = db.verifications.filter((v) => v.user_id !== id);
    return noContent();
  }),

  // ── me ──
  http.get(P("/me"), () => {
    const u = currentUser();
    return u ? ok(meOf(u)) : unauth();
  }),
  http.patch(P("/me"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const b = await body<{ dept_id: string; entry_year: number; cur_year: number | null; cur_semester: 1 | 2 | null; target_job: string | null; consent_ai: boolean }>(request);
    const deptId = b.dept_id ?? u.dept_id;
    const dept = getDept(deptId);
    if (!dept) return err(400, "INVALID_DEPT", "학과를 다시 골라 주세요.");
    const entryYear = b.entry_year ?? u.entry_year;
    if (!dept.entry_years.includes(entryYear)) return err(400, "INVALID_ENTRY_YEAR", "그 입학년도의 교육과정이 없어요.");
    const over = curYearOver(dept, entryYear, b.cur_year !== undefined ? b.cur_year : u.cur_year);
    if (over) return over;
    const jobs = listJobs(deptId, entryYear);
    if (b.target_job != null && !jobs.some((j) => j.job_key === jobKey(b.target_job!))) return err(400, "INVALID_JOB", "이 학과에 없는 직무예요.");
    Object.assign(u, {
      dept_id: deptId, entry_year: entryYear,
      ...(b.cur_year !== undefined && { cur_year: b.cur_year }),
      ...(b.cur_semester !== undefined && { cur_semester: b.cur_semester }),
      ...(b.consent_ai !== undefined && { consent_ai: b.consent_ai }),
    });
    if (b.target_job !== undefined) u.target_job = b.target_job === null ? null : jobKey(b.target_job);
    else if (u.target_job && !jobs.some((j) => j.job_key === u.target_job)) u.target_job = null; // 학과를 바꾸면 없는 직무는 비운다
    return ok(meOf(u));
  }),
  http.delete(P("/me"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const b = await body<{ password: string }>(request);
    if (b.password !== u.password) return err(401, "INVALID_CREDENTIALS", "비밀번호가 맞지 않아요.");
    db.users = db.users.filter((x) => x.user_id !== u.user_id);
    db.events = db.events.filter((e) => e.user_id !== u.user_id);
    session.set(null);
    return noContent();
  }),
  http.put(P("/me/password"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const b = await body<{ current_password: string; new_password: string }>(request);
    if (b.current_password !== u.password) return err(401, "INVALID_CREDENTIALS", "현재 비밀번호가 맞지 않아요.");
    if (!isStrongPassword(b.new_password ?? "")) return err(400, "WEAK_PASSWORD", `비밀번호는 ${PW_RULE}`);
    u.password = b.new_password!;
    return noContent();
  }),

  // ── catalog ──
  http.get(P("/depts"), ({ request }) => (currentUser() ? ok({ items: listDepts(new URL(request.url).searchParams.get("program") ?? undefined) }) : unauth())),
  http.get(P("/depts/:deptId/jobs"), ({ request, params }) => {
    const u = currentUser();
    if (!u) return unauth();
    const q = catalogQuery(new URL(request.url), String(params.deptId), u);
    if ("error" in q) return q.error;
    return ok({ dept_id: q.dept.dept_id, entry_year: q.entryYear, items: listJobs(q.dept.dept_id, q.entryYear) });
  }),
  http.get(P("/depts/:deptId/roadmap"), ({ request, params }) => {
    const u = currentUser();
    if (!u) return unauth();
    const q = catalogQuery(new URL(request.url), String(params.deptId), u);
    if ("error" in q) return q.error;
    const mine = u.dept_id === q.dept.dept_id;
    return ok(buildRoadmap(q.dept, q.entryYear, q.job, (id) => (!mine ? null : u.completed.includes(id) ? "completed" : u.planned.includes(id) ? "planned" : null)));
  }),
  http.get(P("/depts/:deptId/certs"), ({ request, params }) => {
    const u = currentUser();
    if (!u) return unauth();
    const q = catalogQuery(new URL(request.url), String(params.deptId), u);
    if ("error" in q) return q.error;
    // 필기 합격 여부는 내 자격증 상태(PUT /me/certs)에서 — 실제 서버(user_certs)와 같은 출처
    const { items, note } = deptCertCards(q.dept, q.entryYear, q.job, (id) => u.certs.some((c) => c.cert_id === id && c.status === "written_passed"));
    return ok({ dept_id: q.dept.dept_id, entry_year: q.entryYear, job: q.job, note, items });
  }),
  // 자격증 공통 자료는 로그인 없이(C24 · 서버 deps.optional_user). 로그인 전이면 학교 자료(dept · job → 연결 과목)는 무시한다
  http.get(P("/certs"), ({ request }) => ok({ items: searchCerts(new URL(request.url).searchParams.get("q") ?? "") })),
  http.get(P("/certs/:certId"), ({ request, params }) => {
    // 승인 전이면 로그인 전처럼 학교 자료(연결 과목)를 주지 않는다 (C40 · 서버 optional_approved_user)
    const me = currentUser();
    const u = me && canUse(me) ? me : null;
    const url = new URL(request.url);
    const deptId = url.searchParams.get("dept_id");
    let ctx: { dept: ReturnType<typeof getDept>; entryYear: number | null; job: ReturnType<typeof listJobs>[number] | null } = { dept: null, entryYear: null, job: null };
    if (deptId && u) {
      const q = catalogQuery(url, deptId, u);
      if ("error" in q) return q.error;
      ctx = q;
    }
    const d = certDetail(String(params.certId), { ...ctx, year: num(url.searchParams.get("year")) });
    return d ? ok(d) : notFound();
  }),
  http.get(P("/certs/:certId/rounds"), ({ request, params }) => {
    const id = String(params.certId);
    if (!catalog.certs[id]) return notFound();
    const url = new URL(request.url);
    return ok({ cert_id: id, items: certRounds(id, { year: num(url.searchParams.get("year")), upcoming: url.searchParams.get("upcoming") === "true" }, MOCK_TODAY) });
  }),

  // ── calendar ──
  http.get(P("/me/events"), ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const url = new URL(request.url);
    const from = url.searchParams.get("from");
    const to = url.searchParams.get("to");
    const kind = url.searchParams.get("kind");
    if (!from || !to || to < from) return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields: { to: "기간을 확인해 주세요." } });
    if (daysBetween(from, to) > 92) return err(400, "RANGE_TOO_LONG", "한 번에 92일까지 볼 수 있어요.");
    const all = eventsOf(u).filter((e) => !kind || e.kind === kind);
    const events = all
      .filter((e) => (e.period && e.period.start <= to && from <= e.period.end) || (e.key_date && from <= e.key_date && e.key_date <= to))
      .sort((a, b) => (a.period?.start ?? a.key_date ?? "").localeCompare(b.period?.start ?? b.key_date ?? ""))
      .map(({ user_id: _u, ...e }) => e);
    return ok({ from, to, events, days: dayLoads(all, from, to) });
  }),
  http.post(P("/me/events"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const b = await body<EventInput>(request);
    if (b.kind !== "cert" && b.kind !== "project") return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields: { kind: "종류를 골라 주세요." } });
    const v = validateEvent(b.kind, b);
    if ("error" in v) return v.error!;
    const now = new Date().toISOString();
    const e = { event_id: db.nextEventId++, kind: b.kind, ...v.value, created_at: now, updated_at: now, user_id: u.user_id };
    db.events.push(e);
    const { user_id: _u, ...out } = e;
    return ok(out, 201);
  }),
  http.patch(P("/me/events/:eventId"), async ({ request, params }) => {
    const u = currentUser();
    if (!u) return unauth();
    const e = eventsOf(u).find((x) => x.event_id === Number(params.eventId));
    if (!e) return notFound();
    const patch = await body<EventPatch>(request);
    const merged: Partial<EventInput> = {
      title: patch.title ?? e.title, cert_id: patch.cert_id !== undefined ? patch.cert_id : e.cert?.cert_id ?? null,
      round_id: patch.round_id !== undefined ? patch.round_id : e.round?.round_id ?? null,
      round_phase: patch.round_phase !== undefined ? patch.round_phase : e.round?.phase ?? null,
      period: patch.period !== undefined ? patch.period : e.period, key_date: patch.key_date !== undefined ? patch.key_date : e.key_date,
      memo: patch.memo !== undefined ? patch.memo : e.memo,
    };
    const v = validateEvent(e.kind, merged);
    if ("error" in v) return v.error!;
    Object.assign(e, v.value, { updated_at: new Date().toISOString() });
    const { user_id: _u, ...out } = e;
    return ok(out);
  }),
  http.delete(P("/me/events/:eventId"), ({ params }) => {
    const u = currentUser();
    if (!u) return unauth();
    const before = db.events.length;
    db.events = db.events.filter((x) => !(x.user_id === u.user_id && x.event_id === Number(params.eventId)));
    return db.events.length < before ? noContent() : notFound();
  }),

  // ── 2부: 진행 (FE-10) ──
  http.get(P("/me/courses"), () => {
    const u = currentUser();
    return u ? ok({ items: coursesOut(u) }) : unauth();
  }),
  http.put(P("/me/courses"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const b = await body<{ items: UserCourse[] }>(request);
    const items = b.items;
    if (!Array.isArray(items) || items.length > 300 || items.some((i) => typeof i?.course_id !== "string" || (i.status !== "completed" && i.status !== "planned")))
      return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.");
    const unknown = items.map((i) => i.course_id).filter((id) => !courseExists(id));
    if (unknown.length) return err(400, "UNKNOWN_COURSE", "없는 과목이 있어요.", { details: { course_ids: unknown } });
    u.completed = [...new Set(items.filter((i) => i.status === "completed").map((i) => i.course_id))];
    u.planned = [...new Set(items.filter((i) => i.status === "planned" && !u.completed.includes(i.course_id)).map((i) => i.course_id))];
    return ok({ items: coursesOut(u) });
  }),
  http.get(P("/me/progress"), () => {
    const u = currentUser();
    return u ? ok(gradProgress(getDept(u.dept_id)!, u.entry_year, u.completed)) : unauth();
  }),
  http.get(P("/me/certs"), () => {
    const u = currentUser();
    return u ? ok({ items: u.certs.map(certOut) }) : unauth();
  }),
  http.put(P("/me/certs/:certId"), async ({ request, params }) => {
    const u = currentUser();
    if (!u) return unauth();
    const certId = String(params.certId);
    if (!certBrief(certId)) return notFound();
    const b = await body<Omit<MockCert, "cert_id" | "updated_at">>(request);
    if (!CERT_STATUS.includes(b.status ?? "") || (b.acquired_on != null && !DATE_RE.test(b.acquired_on)))
      return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields: b.status ? { acquired_on: "날짜 형식이 아니에요." } : { status: "상태를 골라 주세요." } });
    if (b.target_round_id != null && !certRounds(certId, {}).some((r) => r.round_id === b.target_round_id))
      return err(400, "INVALID_ROUND", "그 자격증의 회차가 아니에요.");
    const rec: MockCert = {
      cert_id: certId, status: b.status!, target_round_id: b.target_round_id ?? null, acquired_on: b.acquired_on ?? null, score: b.score ?? null,
      score_expires_on: b.score_expires_on ?? null, updated_at: new Date().toISOString(),
    };
    u.certs = [...u.certs.filter((c) => c.cert_id !== certId), rec];
    return ok(certOut(rec));
  }),
  http.delete(P("/me/certs/:certId"), ({ params }) => {
    const u = currentUser();
    if (!u) return unauth();
    const before = u.certs.length;
    u.certs = u.certs.filter((c) => c.cert_id !== String(params.certId));
    return u.certs.length < before ? noContent() : notFound();
  }),

  // ── portfolio (2부, FE-11) — 실제 PDF는 서버(BE-10)가 만든다. 목은 내용이 고정된 한 쪽짜리 PDF ──
  http.post(P("/me/portfolio.pdf"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const b = await body<PortfolioBody>(request);
    if ((b.display_name?.length ?? 0) > 40) return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields: { display_name: "40자까지 쓸 수 있어요." } });
    await delay(import.meta.env.MODE === "test" ? 0 : 1500); // 화면에서 '만드는 중'이 보이게
    return new HttpResponse(MOCK_PDF, { headers: { "Content-Type": "application/pdf" } });
  }),

  // 챗봇 (FE-12 · 명세 POST /chat) — 대화는 저장하지 않는다(C8). 분당 10회, 막힌 요청은 세지 않는다(서버 check_rate와 같게)
  http.post(P("/chat"), async ({ request }) => {
    const u = currentUser();
    if (!u) return unauth();
    const b = await body<ChatIn>(request);
    const q = (b.question ?? "").trim();
    const history = b.history ?? [];
    const fields: Record<string, string> = {};
    if (!q) fields.question = "질문을 입력해 주세요.";
    else if (q.length > 300) fields.question = "300자까지 물어볼 수 있어요.";
    if (history.length > 4) fields.history = "최근 대화는 4개까지 보낼 수 있어요.";
    if (history.some((h) => !h.content?.trim() || h.content.length > 500 || !["user", "assistant"].includes(h.role))) fields.history = "대화 형식을 확인해 주세요.";
    if (Object.keys(fields).length) return err(400, "VALIDATION_FAILED", "입력값을 확인해 주세요.", { fields });
    const now = Date.now();
    const recent = (db.chatHits.get(u.user_id) ?? []).filter((t) => now - t < 60_000);
    if (recent.length >= 10) {
      const retry = Math.max(1, Math.ceil((recent[0] + 60_000 - now) / 1000));
      return HttpResponse.json({ error: { code: "CHAT_RATE_LIMITED", message: "질문이 너무 잦아요. 잠시 후 다시 물어봐 주세요.", details: { retry_after: retry } } }, { status: 429, headers: { "Retry-After": String(retry) } });
    }
    db.chatHits.set(u.user_id, [...recent, now]);
    await delay(import.meta.env.MODE === "test" ? 0 : 1200); // 화면에서 '답을 쓰는 중'이 보이게 (실제 맥 Gemma는 2.5 ~ 9초)
    return ok(mockChat({ question: q, history }, { consentAi: u.consent_ai, aiUp: db.aiUp }));
  }),
];

const MOCK_PDF = [
  "%PDF-1.4",
  "1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj",
  "2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj",
  "3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj",
  "4 0 obj<</Length 52>>stream\nBT /F1 18 Tf 72 760 Td (AI:ON portfolio - mock) Tj ET\nendstream endobj",
  "5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj",
  "trailer<</Root 1 0 R>>",
  "%%EOF",
].join("\n");
