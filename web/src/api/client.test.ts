import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { api, ApiError, qs, setSessionLostHandler } from "./client";

const json = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const envelope = (code: string, extra: Record<string, unknown> = {}) => ({ error: { code, message: "m", ...extra } });

let fetchMock: ReturnType<typeof vi.fn>;
const lost = vi.fn();
/** 실패해야 하는 호출의 오류. 성공하면 테스트를 깨뜨린다. */
const rejects = async (p: Promise<unknown>): Promise<ApiError> => {
  try {
    await p;
  } catch (e) {
    return e as ApiError;
  }
  throw new Error("성공하면 안 되는 호출");
};
const calls = (suffix: string) => fetchMock.mock.calls.filter(([url]) => String(url).endsWith(suffix)).length;

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  lost.mockReset();
  setSessionLostHandler(lost);
});
afterEach(() => vi.unstubAllGlobals());

describe("api()", () => {
  test("400 봉투 → ApiError(code · fields)", async () => {
    fetchMock.mockResolvedValueOnce(json(400, envelope("VALIDATION_FAILED", { fields: { "period.end": "종료일이 시작일보다 빠릅니다." } })));
    const e = await rejects(api("/me/events", { method: "POST", body: {} }));
    expect(e).toBeInstanceOf(ApiError);
    expect(e.status).toBe(400);
    expect(e.code).toBe("VALIDATION_FAILED");
    expect(e.fields).toEqual({ "period.end": "종료일이 시작일보다 빠릅니다." });
  });

  test("요청은 /api/v1 아래 · 쿠키 포함 · JSON 본문", async () => {
    fetchMock.mockResolvedValueOnce(json(200, { ok: true }));
    await api("/auth/login", { method: "POST", body: { email: "a@mjc.ac.kr", password: "x" } });
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(/\/api\/v1\/auth\/login$/);
    expect(init.credentials).toBe("include");
    expect(init.headers).toEqual({ "Content-Type": "application/json" });
    expect(JSON.parse(init.body)).toEqual({ email: "a@mjc.ac.kr", password: "x" });
  });

  test("204 → undefined", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(api("/me/events/1", { method: "DELETE" })).resolves.toBeUndefined();
  });

  test("401 TOKEN_EXPIRED → refresh 1회 → 원래 요청 재시도 성공", async () => {
    fetchMock
      .mockResolvedValueOnce(json(401, envelope("TOKEN_EXPIRED")))
      .mockResolvedValueOnce(new Response(null, { status: 204 })) // refresh
      .mockResolvedValueOnce(json(200, { user_id: 1 }));
    await expect(api("/me")).resolves.toEqual({ user_id: 1 });
    expect(calls("/auth/refresh")).toBe(1);
    expect(calls("/me")).toBe(2);
    expect(lost).not.toHaveBeenCalled();
  });

  test("401 UNAUTHENTICATED도 refresh를 시도한다 (access 쿠키가 만료로 지워진 경우)", async () => {
    fetchMock
      .mockResolvedValueOnce(json(401, envelope("UNAUTHENTICATED")))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(json(200, { items: [] }));
    await expect(api("/depts")).resolves.toEqual({ items: [] });
    expect(calls("/auth/refresh")).toBe(1);
  });

  test("동시에 401 두 개 → refresh는 1번만 (C15)", async () => {
    let releaseRefresh!: (r: Response) => void;
    fetchMock.mockImplementation((url: string) => {
      if (url.endsWith("/auth/refresh")) return new Promise<Response>((res) => (releaseRefresh = res));
      const retried = fetchMock.mock.calls.filter(([u]) => u === url).length > 1;
      return Promise.resolve(retried ? json(200, { url }) : json(401, envelope("TOKEN_EXPIRED")));
    });
    const a = api("/me");
    const b = api("/depts");
    await vi.waitFor(() => expect(calls("/auth/refresh")).toBe(1));
    releaseRefresh(new Response(null, { status: 204 }));
    await Promise.all([a, b]);
    expect(calls("/auth/refresh")).toBe(1);
  });

  test("refresh도 실패 → onSessionLost 1회 · 원래 오류를 던짐", async () => {
    fetchMock
      .mockResolvedValueOnce(json(401, envelope("TOKEN_EXPIRED")))
      .mockResolvedValueOnce(json(401, envelope("REFRESH_INVALID")));
    const e = await rejects(api("/me"));
    expect(e.code).toBe("TOKEN_EXPIRED");
    expect(lost).toHaveBeenCalledTimes(1);
  });

  test("/auth/* 의 401은 갱신하지 않는다 (비밀번호 틀림)", async () => {
    fetchMock.mockResolvedValueOnce(json(401, envelope("INVALID_CREDENTIALS")));
    const e = await rejects(api("/auth/login", { method: "POST", body: {} }));
    expect(e.code).toBe("INVALID_CREDENTIALS");
    expect(calls("/auth/refresh")).toBe(0);
    expect(lost).not.toHaveBeenCalled();
  });

  test("로그인 상태의 비밀번호 틀림(401 INVALID_CREDENTIALS)도 갱신 · 재시도하지 않는다 — 틀린 비밀번호를 두 번 보내지 않게", async () => {
    fetchMock.mockResolvedValueOnce(json(401, envelope("INVALID_CREDENTIALS")));
    const e = await rejects(api("/me/password", { method: "PUT", body: { current_password: "x", new_password: "y" } }));
    expect(e.code).toBe("INVALID_CREDENTIALS");
    expect(calls("/me/password")).toBe(1);
    expect(calls("/auth/refresh")).toBe(0);
    expect(lost).not.toHaveBeenCalled();
  });

  test("네트워크 오류 → ApiError(status 0 · NETWORK)", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    const e = await rejects(api("/me"));
    expect(e).toBeInstanceOf(ApiError);
    expect(e.status).toBe(0);
    expect(e.code).toBe("NETWORK");
  });

  test("본문이 JSON이 아닌 5xx도 ApiError", async () => {
    fetchMock.mockResolvedValueOnce(new Response("<html>bad gateway</html>", { status: 502 }));
    const e = await rejects(api("/me"));
    expect(e.status).toBe(502);
    expect(e.code).toBe("UNKNOWN");
  });
});

test("qs()는 빈 값을 뺀다", () => {
  expect(qs({ entry_year: 2026, job: null, q: "", upcoming: true })).toBe("?entry_year=2026&upcoming=true");
  expect(qs({ job: undefined })).toBe("");
});
