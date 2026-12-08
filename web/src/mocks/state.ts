// 목 서버의 메모리 DB. 브라우저에서는 로그인 상태만 sessionStorage에 남겨 새로고침해도 유지한다.
// 시연 계정: hong@mjc.ac.kr / aion1234 (목 전용 — 실제 서버와 무관). 인증번호는 항상 123456.
import { catalog, certBrief, getDept, listJobs } from "./catalog";
import type { CalendarEvent, DocType, Me, MyVerification } from "@/api/types";

export type MockUser = {
  user_id: number;
  email: string;
  password: string;
  /** 학생 인증이 승인되면 채워진다 (C34) */
  name: string | null;
  verification: MyVerification;
  /** 관리자(users.is_admin, C41) — 학생 인증 없이 다 쓴다. 지정은 서버 명령어 grant뿐이라 목에서는 직접 켠다 */
  is_admin?: boolean;
  /** 오늘 서류를 낸 횟수 — 실패 포함 하루 5회 (명세 VERIFY_LIMIT) */
  verifyTries: number;
  dept_id: string;
  entry_year: number;
  cur_year: number | null;
  cur_semester: 1 | 2 | null;
  target_job: string | null;
  consent_ai: boolean;
  created_at: string;
  completed: string[];
  /** 계획 과목(PUT /me/courses status=planned) — 화면은 아직 안 쓰지만 보낸 그대로 돌려준다 */
  planned: string[];
  /** 내 자격증 상태(명세 UserCert) — 필기 합격(written_passed)도 여기서 본다(C19). FE-10 화면은 취득만 쓴다 */
  certs: MockCert[];
};
export type MockCert = { cert_id: string; status: "interested" | "preparing" | "registered" | "written_passed" | "acquired"; target_round_id: number | null; acquired_on: string | null; score: number | null; score_expires_on: string | null; updated_at: string };

/** 학생 인증 요청 1건 (student_verifications, C32~C35) — 관리자 학교 인증 승인 탭(FE-14)이 본다. 사진은 목 그림 */
export type MockVerification = {
  verification_id: number; user_id: number; doc_type: DocType; claimed_name: string; school_match: boolean; name_match: boolean;
  status: "pending" | "approved" | "rejected"; reject_reason: string | null; created_at: string; decided_at: string | null; has_image: boolean;
};

export const MOCK_CODE = "123456";
export const NO_VERIFICATION: MyVerification = { status: "none", doc_type: null, submitted_at: null, decided_at: null, reject_reason: null };
export const DEMO = { email: "hong@mjc.ac.kr", password: "aion1234" };
/** 목 관리자 계정 (C41) — 실제로는 학생 가입 계정에 grant. 이메일은 가짜 */
export const ADMIN = { email: "admin@example.com", password: "admin1234" };

const itc2026 = catalog.curricula["mjc-itc"]["2026"].courses;
const r2290 = catalog.certs["qnet-2290"].rounds.find((r) => r.impl_year === 2026 && r.impl_seq === 3)!;

function seed() {
  const users: MockUser[] = [{
    user_id: 1, email: DEMO.email, password: DEMO.password, dept_id: "mjc-itc", entry_year: 2026, cur_year: 2, cur_semester: 1,
    // 시연 계정은 인증 완료 — 로드맵부터 바로 보이게
    name: "홍길동", verifyTries: 0,
    verification: { status: "approved", doc_type: "student_card", submitted_at: "2026-10-26T09:10:00+09:00", decided_at: "2026-10-26T13:00:00+09:00", reject_reason: null },
    target_job: "시스템응용SW개발엔지니어", consent_ai: false, created_at: "2026-10-26T09:00:00+09:00",
    completed: itc2026.filter((c) => c.year === 1).map((c) => c.course_id), planned: [],
    certs: [{ cert_id: "qnet-6921", status: "acquired", target_round_id: null, acquired_on: "2026-06-12", score: null, score_expires_on: null, updated_at: "2026-10-26T09:00:00+09:00" }],
  }];
  const base = { dept_id: "mjc-itc", entry_year: 2026, cur_year: 1, cur_semester: 2 as const, verifyTries: 1, target_job: null, consent_ai: false, completed: [], planned: [], certs: [] };
  // 관리자는 학생 가입 계정에 grant한 것(C41) — 자기 인증은 승인된 상태로 둔다. 회원 목록에서는 명세대로 이름 null · 상태 none
  users.push({ ...base, user_id: 2, email: ADMIN.email, password: ADMIN.password, name: "관리자", is_admin: true, verifyTries: 0, created_at: "2026-10-20T09:00:00+09:00",
    verification: { status: "approved", doc_type: "student_card", submitted_at: "2026-10-20T09:05:00+09:00", decided_at: "2026-10-20T10:00:00+09:00", reject_reason: null } });
  // 승인 탭 예시 — 가짜 학생(example.com, 가입 테스트의 t1@mjc.ac.kr와 겹치지 않게). 서류 확인 결과는 목이 정한다
  const req: [number, string, string, DocType, boolean, boolean, MockVerification["status"], string, string | null][] = [
    [3, "s1@example.com", "이서준", "student_card", false, true, "pending", "2026-11-01T18:05:00+09:00", null],
    [4, "s2@example.com", "김하늘", "enrollment_cert", true, false, "pending", "2026-11-01T22:40:00+09:00", null],
    [5, "s3@example.com", "박지우", "admission_letter", true, true, "pending", "2026-11-02T09:12:00+09:00", null],
    [6, "s4@example.com", "최유나", "student_card", false, false, "rejected", "2026-10-30T11:20:00+09:00", "학교 이름이 보이지 않아요. 서류 전체가 나오게 다시 찍어 주세요."],
  ];
  const verifications: MockVerification[] = [
    { verification_id: 1, user_id: 1, doc_type: "student_card", claimed_name: "홍길동", school_match: true, name_match: true, status: "approved", reject_reason: null, created_at: "2026-10-26T09:10:00+09:00", decided_at: "2026-10-26T13:00:00+09:00", has_image: false },
  ];
  for (const [id, email, name, doc, sm, nm, st, at, reason] of req) {
    const decided = st === "rejected" ? "2026-10-30T15:00:00+09:00" : null;
    verifications.push({ verification_id: verifications.length + 1, user_id: id, doc_type: doc, claimed_name: name, school_match: sm, name_match: nm, status: st, reject_reason: reason, created_at: at, decided_at: decided, has_image: st === "pending" });
    users.push({ ...base, user_id: id, email, password: "test1234", name: null, created_at: at,
      verification: { status: st, doc_type: doc, submitted_at: at, decided_at: decided, reject_reason: reason } });
  }
  const ev = (id: number, e: Omit<CalendarEvent, "event_id" | "created_at" | "updated_at" | "memo"> & { memo?: string | null }): CalendarEvent & { user_id: number } => ({
    event_id: id, memo: e.memo ?? null, created_at: "2026-10-18T10:00:00+09:00", updated_at: "2026-10-18T10:00:00+09:00", user_id: 1, ...e,
  });
  // Figma 05 캘린더 예시와 같은 일정 (2026-11)
  const events = [
    ev(1, { kind: "cert", title: "정보처리산업기사 실기", cert: certBrief("qnet-2290"), round: { round_id: r2290.round_id, label: r2290.label, phase: "practical" }, period: { start: "2026-10-19", end: "2026-11-06" }, key_date: "2026-11-07", memo: "실기 기출 3회독" }),
    ev(2, { kind: "cert", title: "네트워크관리사 2급", cert: certBrief("icqa-network"), round: null, period: { start: "2026-11-09", end: "2026-11-27" }, key_date: "2026-11-28" }),
    ev(3, { kind: "project", title: "웹프로그래밍실습 팀과제", cert: null, round: null, period: { start: "2026-11-10", end: "2026-11-20" }, key_date: "2026-11-20" }),
    ev(4, { kind: "project", title: "캡스톤디자인II 최종 발표", cert: null, round: null, period: { start: "2026-11-16", end: "2026-12-04" }, key_date: "2026-12-04" }),
    ev(5, { kind: "cert", title: "리눅스마스터 2급", cert: certBrief("kait-linux"), round: null, period: { start: "2026-11-16", end: "2026-11-21" }, key_date: "2026-11-22" }),
  ];
  return {
    users, events, verifications, nextUserId: 7, nextEventId: 6, nextVerificationId: verifications.length + 1,
    failedLogins: new Map<string, number>(),
    /** 챗봇 — 사용자별 최근 질문 시각(분당 10회, 명세 CHAT_RATE_LIMITED) · 맥 Gemma가 켜져 있는지(끄면 search_only / ai_unavailable) */
    chatHits: new Map<number, number[]>(),
    aiUp: true,
    codes: new Map<string, { attempts: number; sentAt: number }>(),
  };
}

export let db = seed();

const KEY = "aion-mock-session";
let memorySession: number | null = null;
export const session = {
  get(): number | null {
    try {
      const v = sessionStorage.getItem(KEY);
      return v ? Number(v) : null;
    } catch {
      return memorySession;
    }
  },
  set(userId: number | null) {
    memorySession = userId;
    try {
      if (userId === null) sessionStorage.removeItem(KEY);
      else sessionStorage.setItem(KEY, String(userId));
    } catch {
      /* 저장소를 못 쓰면 메모리만 */
    }
  },
};

/** 테스트용 — DB와 로그인 상태를 처음으로. */
export function resetMockDb() {
  db = seed();
  session.set(null);
}

export const currentUser = () => {
  const id = session.get();
  return id === null ? null : db.users.find((u) => u.user_id === id) ?? null;
};

export function meOf(u: MockUser): Me {
  const dept = getDept(u.dept_id)!;
  const job = u.target_job ? listJobs(u.dept_id, u.entry_year).find((j) => j.job_key === u.target_job) ?? null : null;
  return {
    user_id: u.user_id, email: u.email, name: u.name, verification: u.verification, is_admin: u.is_admin ?? false,
    school: { school_id: catalog.school.school_id, name: catalog.school.name }, dept,
    entry_year: u.entry_year, cur_year: u.cur_year, cur_semester: u.cur_semester, target_job: job, consent_ai: u.consent_ai,
    created_at: u.created_at,
  };
}
