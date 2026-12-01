// TanStack Query 훅. 경로·모양은 docs/api/openapi.yaml(→ schema.d.ts)이 정본이다.
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, qs } from "./client";
import type {
  ChatIn,
  ChatOut,
  AdminUser, AdminVerification, CalendarEvent, CertBrief, CertCard, CertDetail, DayLoad, Dept, EventInput, EventPatch, Job, Me, MyVerification, Progress, Roadmap, Round, UserCert,
  UserCourse, operations,
} from "./types";

/** 명세 operationId의 JSON 요청 본문 타입. */
type Body<O extends keyof operations> = operations[O] extends { requestBody?: { content: { "application/json": infer B } } } ? B : never;
/** 명세 operationId의 200 응답 본문 타입. */
type Ok<O extends keyof operations> = operations[O] extends { responses: { 200: { content: { "application/json": infer R } } } } ? R : never;

export type SendCodeBody = Body<"sendEmailCode">;
export type SendCodeResult = Ok<"sendEmailCode">;
export type VerifyCodeBody = Body<"verifyEmailCode">;
export type VerifyCodeResult = Ok<"verifyEmailCode">;
export type LoginBody = Body<"login">;
export type SignupBody = Body<"signup">;
export type MePatch = Body<"updateMe">;

export type RoadmapParams = { deptId: string; entryYear?: number; job?: string | null };
export type CertParams = { deptId?: string; entryYear?: number; job?: string | null; year?: number };
export type EventsParams = { from: string; to: string; kind?: "cert" | "project" };
export type EventsResponse = { from: string; to: string; events: CalendarEvent[]; days: DayLoad[] };

export const qk = {
  me: ["me"] as const,
  depts: (program?: string) => ["depts", program ?? "all"] as const,
  jobs: (deptId: string, entryYear?: number) => ["jobs", deptId, entryYear ?? null] as const,
  roadmap: (p: RoadmapParams) => ["roadmap", p.deptId, p.entryYear ?? null, p.job ?? null] as const,
  deptCerts: (p: RoadmapParams) => ["deptCerts", p.deptId, p.entryYear ?? null, p.job ?? null] as const,
  cert: (certId: string, p: CertParams) => ["cert", certId, p.deptId ?? null, p.entryYear ?? null, p.job ?? null, p.year ?? null] as const,
  rounds: (certId: string, p: { year?: number; upcoming?: boolean }) => ["rounds", certId, p.year ?? null, !!p.upcoming] as const,
  certSearch: (q: string) => ["certSearch", q] as const,
  events: (p: EventsParams) => ["events", p.from, p.to, p.kind ?? null] as const,
  myCourses: ["myCourses"] as const,
  progress: ["progress"] as const,
  myCerts: ["myCerts"] as const,
  adminVerifications: (status: AdminVerification["status"]) => ["admin", "verifications", status] as const,
  adminUsers: (q: string) => ["admin", "users", q] as const,
};

/** 로그인한 사용자. 로그아웃 상태면 null (401은 오류가 아니라 상태). */
export function useMe() {
  return useQuery({
    queryKey: qk.me,
    queryFn: async () => {
      try {
        return await api<Me>("/me");
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    staleTime: 5 * 60_000,
  });
}

export function useDepts(program?: Dept["program"]) {
  return useQuery({
    queryKey: qk.depts(program),
    queryFn: () => api<{ items: Dept[] }>(`/depts${qs({ program })}`).then((r) => r.items),
  });
}

export function useJobs(deptId: string | undefined, entryYear?: number) {
  return useQuery({
    queryKey: qk.jobs(deptId ?? "", entryYear),
    queryFn: () =>
      api<{ dept_id: string; entry_year: number; items: Job[] }>(`/depts/${encodeURIComponent(deptId!)}/jobs${qs({ entry_year: entryYear })}`),
    enabled: !!deptId,
  });
}

export function useRoadmap(p: RoadmapParams | null) {
  return useQuery({
    queryKey: p ? qk.roadmap(p) : ["roadmap", "off"],
    queryFn: () => api<Roadmap>(`/depts/${encodeURIComponent(p!.deptId)}/roadmap${qs({ entry_year: p!.entryYear, job: p!.job })}`),
    enabled: !!p,
  });
}

export function useDeptCerts(p: RoadmapParams | null) {
  return useQuery({
    queryKey: p ? qk.deptCerts(p) : ["deptCerts", "off"],
    queryFn: () =>
      api<{ dept_id: string; entry_year: number; job: Job | null; note?: string | null; items: CertCard[] }>(
        `/depts/${encodeURIComponent(p!.deptId)}/certs${qs({ entry_year: p!.entryYear, job: p!.job })}`,
      ),
    enabled: !!p,
  });
}

/**
 * 자격증 상세. /certs*는 쿠키가 없거나 만료돼도 401이 아니라 비로그인으로 답해서(C24 · BE-07) 학교 자료(연결 과목)가 빈 채로 온다.
 * 로그인 상태(ensureSession)면 먼저 /me를 불러 — 만료됐으면 클라이언트가 갱신한다 — 쿠키를 살린 뒤 상세를 부른다(이슈 #57).
 */
export function useCert(certId: string | null | undefined, p: CertParams = {}, { ensureSession = false } = {}) {
  return useQuery({
    queryKey: qk.cert(certId ?? "", p),
    queryFn: async () => {
      if (ensureSession) await api<Me>("/me").catch(() => null);
      return api<CertDetail>(`/certs/${encodeURIComponent(certId!)}${qs({ dept_id: p.deptId, entry_year: p.entryYear, job: p.job, year: p.year })}`);
    },
    enabled: !!certId,
  });
}

export function useRounds(certId: string | null | undefined, p: { year?: number; upcoming?: boolean } = {}) {
  return useQuery({
    queryKey: qk.rounds(certId ?? "", p),
    queryFn: () => api<{ cert_id: string; items: Round[] }>(`/certs/${encodeURIComponent(certId!)}/rounds${qs({ year: p.year, upcoming: p.upcoming })}`).then((r) => r.items),
    enabled: !!certId,
  });
}

export function useCertSearch(q: string) {
  const term = q.trim();
  return useQuery({
    queryKey: qk.certSearch(term),
    queryFn: () => api<{ items: CertBrief[] }>(`/certs${qs({ q: term })}`).then((r) => r.items),
    enabled: term.length >= 1,
    staleTime: 60_000,
  });
}

/** 월 화면 일정 + 날짜별 겹침. 달을 넘기는 동안 이전 달을 그대로 보여 준다(깜빡임 없이). */
export function useEvents(p: EventsParams) {
  return useQuery({
    queryKey: qk.events(p),
    queryFn: () => api<EventsResponse>(`/me/events${qs({ from: p.from, to: p.to, kind: p.kind })}`),
    placeholderData: keepPreviousData,
  });
}

/** 내 이수 · 계획 과목 (2부 · FE-10). */
export function useMyCourses() {
  return useQuery({ queryKey: qk.myCourses, queryFn: () => api<{ items: UserCourse[] }>("/me/courses").then((r) => r.items) });
}

/** 졸업요건 진행률 — 판정 항목만 items, 나머지는 advisory (제품 원칙 §2). */
export function useProgress() {
  return useQuery({ queryKey: qk.progress, queryFn: () => api<Progress>("/me/progress") });
}

/** 내 자격증 상태 — FE-10은 취득(acquired)만 보여 준다. */
export function useMyCerts() {
  return useQuery({ queryKey: qk.myCerts, queryFn: () => api<{ items: UserCert[] }>("/me/certs").then((r) => r.items) });
}

// ── 관리자 (C35 · C41, FE-14) ───────────────────────────

/** 학생 인증 요청 — 오래된 것부터 (명세 listVerifications). */
export function useAdminVerifications(status: AdminVerification["status"], enabled = true) {
  return useQuery({
    queryKey: qk.adminVerifications(status),
    queryFn: () => api<{ items: AdminVerification[] }>(`/admin/verifications${qs({ status })}`).then((r) => r.items),
    enabled,
  });
}

/** 회원 목록 — 최근 가입부터, q는 이메일 일부 (명세 listUsers). */
export function useAdminUsers(q: string) {
  return useQuery({
    queryKey: qk.adminUsers(q),
    queryFn: () => api<{ items: AdminUser[] }>(`/admin/users${qs({ q: q || null })}`).then((r) => r.items),
    placeholderData: keepPreviousData,
  });
}

/** 승인 · 반려 — 요청 목록(세 상태)과 회원 목록의 인증 상태가 바뀐다. */
const invalidateAdmin = (qc: ReturnType<typeof useQueryClient>) => void qc.invalidateQueries({ queryKey: ["admin"] });

export function useApproveVerification() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<AdminVerification>(`/admin/verifications/${id}/approve`, { method: "POST" }),
    onSettled: () => invalidateAdmin(qc),
  });
}

export function useRejectVerification() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: string }) => api<AdminVerification>(`/admin/verifications/${id}/reject`, { method: "POST", body: { reason } }),
    onSettled: () => invalidateAdmin(qc),
  });
}

/** 회원 탈퇴 처리 — DELETE /me와 같이 전부 지운다(결정 41). 관리자 계정은 409 CANNOT_DELETE_ADMIN. */
export function useDeleteUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (userId: number) => api<void>(`/admin/users/${userId}`, { method: "DELETE" }),
    onSettled: () => invalidateAdmin(qc),
  });
}

// ── 변경 ────────────────────────────────────────────────

/** 이수 · 계획 과목 통째로 교체. 로드맵의 '이수' 칩과 진행률이 바뀌므로 같이 다시 읽는다. */
export function useReplaceMyCourses() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (items: UserCourse[]) => api<{ items: UserCourse[] }>("/me/courses", { method: "PUT", body: { items } }).then((r) => r.items),
    onSuccess: (items) => {
      qc.setQueryData(qk.myCourses, items);
      for (const key of [qk.me, qk.progress, ["roadmap"]]) qc.invalidateQueries({ queryKey: key });
    },
  });
}

/** 내 자격증 상태가 바뀌면 자격증 카드 · 상세의 다음 회차(필기 합격 여부를 본다, C19)도 다시 읽는다. */
const invalidateMyCerts = (qc: ReturnType<typeof useQueryClient>) => {
  for (const key of [qk.myCerts, ["deptCerts"], ["cert"]]) qc.invalidateQueries({ queryKey: key });
};

export function usePutMyCert() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ certId, body }: { certId: string; body: Body<"putMyCert"> }) => api<UserCert>(`/me/certs/${encodeURIComponent(certId)}`, { method: "PUT", body }),
    onSuccess: () => invalidateMyCerts(qc),
  });
}

export function useDeleteMyCert() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (certId: string) => api<void>(`/me/certs/${encodeURIComponent(certId)}`, { method: "DELETE" }),
    onSuccess: () => invalidateMyCerts(qc),
  });
}

/** 이메일로 인증번호 보내기 (가입 · 비밀번호 재설정). */
export function useSendEmailCode() {
  return useMutation({
    mutationFn: (body: SendCodeBody) => api<SendCodeResult>("/auth/email/code", { method: "POST", body }),
  });
}

/** 인증번호 확인 → verify_token. signup이면 가입 폼의 학과·입학년도 목록도 같이 온다. */
export function useVerifyEmailCode() {
  return useMutation({
    mutationFn: (body: VerifyCodeBody) => api<VerifyCodeResult>("/auth/email/verify", { method: "POST", body }),
  });
}

/** 서류 사진 제출 (multipart: doc_type · name · file) → 인증 대기. 성공하면 me의 verification만 바꾼다. */
export function useSubmitVerification() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (form: FormData) => api<MyVerification>("/me/verification", { method: "POST", body: form }),
    onSuccess: (v) => qc.setQueryData<Me | null>(qk.me, (me) => (me ? { ...me, verification: v } : me)),
  });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: LoginBody) => api<Me>("/auth/login", { method: "POST", body }),
    onSuccess: (me) => qc.setQueryData(qk.me, me),
  });
}

export function useSignup() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: SignupBody) => api<Me>("/auth/signup", { method: "POST", body }),
    onSuccess: (me) => qc.setQueryData(qk.me, me),
  });
}

/**
 * 세션을 비운다(로그아웃 · 탈퇴). me 쿼리는 지우지 않고 null로 바꾼 뒤 나머지만 지운다 —
 * qc.clear()로 me까지 지우면 머리글처럼 다시 그려지는 곳만 새 값을 보고, 바닥글 · AppShell(챗봇 버튼)은
 * 지워진 옛 쿼리를 계속 붙잡아 로그인 상태로 남는다(점검표 #03, 12-01).
 */
function clearSession(qc: ReturnType<typeof useQueryClient>) {
  qc.setQueryData(qk.me, null);
  qc.removeQueries({ predicate: (q) => JSON.stringify(q.queryKey) !== JSON.stringify(qk.me) });
  qc.getMutationCache().clear();
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/auth/logout", { method: "POST" }),
    // 서버가 실패해도 화면의 세션은 비운다 — 남의 캐시가 다음 사용자에게 보이지 않게
    onSettled: () => clearSession(qc),
  });
}

/** 비밀번호 재설정 (로그인 전, purpose=reset_password의 verify_token). 서버가 다른 기기 세션도 끊는다. */
export function useResetPassword() {
  return useMutation({
    mutationFn: (body: Body<"resetPassword">) => api<void>("/auth/password/reset", { method: "POST", body }),
  });
}

/** 비밀번호 변경 (로그인 상태). 현재 비밀번호가 틀리면 401 INVALID_CREDENTIALS — 세션은 그대로다. */
export function useChangePassword() {
  return useMutation({
    mutationFn: (body: Body<"changePassword">) => api<void>("/me/password", { method: "PUT", body }),
  });
}

/** 탈퇴 — 내 데이터 전부 삭제(결정 41). 성공하면 화면의 세션과 캐시를 비운다. */
export function useDeleteMe() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Body<"deleteMe">) => api<void>("/me", { method: "DELETE", body }),
    onSuccess: () => clearSession(qc),
  });
}

export function usePatchMe() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: MePatch) => api<Me>("/me", { method: "PATCH", body }),
    onSuccess: (me, body) => {
      qc.setQueryData(qk.me, me);
      if (body.dept_id !== undefined || body.entry_year !== undefined) {
        // 학과 · 입학년도가 바뀌면 교과과정 · 졸업요건이 달라진다
        for (const key of [["roadmap"], ["deptCerts"], qk.progress, qk.myCourses]) qc.invalidateQueries({ queryKey: key });
      }
    },
  });
}

export function useCreateEvent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: EventInput) => api<CalendarEvent>("/me/events", { method: "POST", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["events"] }),
  });
}

export function useUpdateEvent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: EventPatch }) => api<CalendarEvent>(`/me/events/${id}`, { method: "PATCH", body: patch }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["events"] }),
  });
}

export function useDeleteEvent() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/me/events/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["events"] }),
  });
}

/** 챗봇 질문 (FE-12 · 명세 POST /chat) — 대화는 화면 상태에만 두고 서버는 저장하지 않는다(C8). 캐시할 것이 없어 mutation */
export function useAskChat() {
  return useMutation({ mutationFn: (body: ChatIn) => api<ChatOut>("/chat", { method: "POST", body }) });
}
