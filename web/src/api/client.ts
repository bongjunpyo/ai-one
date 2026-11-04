// 백엔드 호출 단일 창구. 컴포넌트는 fetch를 직접 부르지 않고 api()·apiBlob()이나 queries.ts의 훅을 쓴다.
// 인증은 httpOnly 쿠키라 JS가 토큰을 만지지 않는다 — credentials: "include"만 붙인다 (명세 공통 규칙).
import type { ApiErrorBody } from "./types";

export const PREFIX = "/api/v1";
// 브라우저는 같은 출처의 상대 경로. jsdom 테스트는 location.origin이 있어 절대 경로가 된다.
const base = () => (typeof window !== "undefined" ? window.location.origin : "") + PREFIX;

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fields?: Record<string, string>;
  readonly details?: Record<string, unknown>;

  constructor(status: number, body: ApiErrorBody | null) {
    super(body?.error?.message ?? (status === 0 ? "연결을 확인해 주세요." : `요청에 실패했어요 (${status})`));
    this.name = "ApiError";
    this.status = status;
    this.code = body?.error?.code ?? (status === 0 ? "NETWORK" : "UNKNOWN");
    this.fields = body?.error?.fields ?? undefined;
    this.details = (body?.error?.details as Record<string, unknown> | undefined) ?? undefined;
  }
}

export type RequestInit2 = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
};

let onSessionLost: () => void = () => {};
/** refresh까지 실패해 세션이 끊겼을 때 부를 함수 (app/session.ts가 me 캐시를 비운다). */
export function setSessionLostHandler(fn: () => void): void {
  onSessionLost = fn;
}

let onVerificationRequired: () => void = () => {};
/** 학생 인증 승인 전이라 서버가 막았을 때(403 VERIFICATION_REQUIRED, C40) 부를 함수 — app/session.ts가 me를 다시 읽게 한다. */
export function setVerificationRequiredHandler(fn: () => void): void {
  onVerificationRequired = fn;
}

// 동시에 여러 요청이 401을 받아도 refresh는 한 번만 (계획 C15)
let refreshing: Promise<boolean> | null = null;
function refreshOnce(): Promise<boolean> {
  refreshing ??= fetch(`${base()}/auth/refresh`, { method: "POST", credentials: "include" })
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

async function send(path: string, init: RequestInit2): Promise<Response> {
  const hasBody = init.body !== undefined;
  // multipart(서류 사진, POST /me/verification)는 브라우저가 경계 문자열을 붙이도록 Content-Type을 넣지 않는다
  const form = init.body instanceof FormData;
  try {
    return await fetch(`${base()}${path}`, {
      method: init.method ?? "GET",
      headers: hasBody && !form ? { "Content-Type": "application/json" } : undefined,
      body: form ? (init.body as FormData) : hasBody ? JSON.stringify(init.body) : undefined,
      credentials: "include",
      signal: init.signal,
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError(0, null);
  }
}

async function toError(res: Response): Promise<ApiError> {
  const body = (await res.json().catch(() => null)) as ApiErrorBody | null;
  return new ApiError(res.status, body);
}

// /auth/* 는 401이 정상 응답(비밀번호 틀림 · refresh 만료)이라 갱신을 시도하지 않는다
const isAuthPath = (path: string) => path.startsWith("/auth/");

/**
 * 401을 받으면 refresh 한 번 → 원래 요청 한 번 다시.
 * TOKEN_EXPIRED뿐 아니라 UNAUTHENTICATED에도 시도한다: access 쿠키 Max-Age가 토큰 수명과 같으면
 * 만료 시점에 브라우저가 쿠키를 지워 서버는 TOKEN_EXPIRED 대신 UNAUTHENTICATED를 본다.
 */
async function request(path: string, init: RequestInit2 = {}, retried = false): Promise<Response> {
  const res = await send(path, init);
  if (res.ok) return res;
  const err = await toError(res);
  // 비밀번호 틀림(INVALID_CREDENTIALS — 비밀번호 변경 · 탈퇴)은 세션 문제가 아니라 갱신 · 재시도하지 않는다
  if (res.status === 401 && !retried && !isAuthPath(path) && err.code !== "INVALID_CREDENTIALS") {
    if (await refreshOnce()) return request(path, init, true);
    onSessionLost();
  }
  // 화면이 들고 있던 me가 오래돼(승인 상태가 바뀜) 막힌 경로를 불렀다 — me를 새로 읽으면 가드가 서류 인증으로 보낸다
  if (res.status === 403 && err.code === "VERIFICATION_REQUIRED") onVerificationRequired();
  throw err;
}

export async function api<T>(path: string, init: RequestInit2 = {}): Promise<T> {
  const res = await request(path, init);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export async function apiBlob(path: string, init: RequestInit2 = {}): Promise<Blob> {
  return (await request(path, init)).blob();
}

/** 쿼리 문자열 — undefined · null · "" 은 뺀다. */
export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}
