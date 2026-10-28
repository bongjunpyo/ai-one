// @vitest-environment node
import { afterEach, describe, expect, test, vi } from "vitest";
import { onRequest } from "../../functions/api/[[path]]";

// Cloudflare Pages Functions /api/* 전달(OPS-03 · C26). fetch를 바꿔 끼워 숨은 주소로 무엇이 가고 무엇이 돌아오는지 본다.
const env = { API_ORIGIN: "https://origin.test" };
let calls: { url: string; init: RequestInit }[] = [];
const upstream = (res: Response) => {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: URL | string, init: RequestInit) => (calls.push({ url: String(url), init }), res)));
};
afterEach(() => vi.unstubAllGlobals());

const req = (path: string, init: RequestInit = {}) => new Request(`https://fde.stdrd.store${path}`, init);

describe("Pages Functions /api/* → 숨은 주소", () => {
  test("숨은 주소가 없으면 502 — 엉뚱한 곳으로 보내지 않는다", async () => {
    const res = await onRequest({ request: req("/api/v1/me"), env: {} });
    expect(res.status).toBe(502);
  });

  test("경로 · 쿼리 · 메서드 · 쿠키를 그대로, Host · cf-* 는 빼고 원래 주소는 x-forwarded-* 로", async () => {
    upstream(new Response("{}", { status: 200 }));
    await onRequest({
      request: req("/api/v1/me/events?from=2026-11-01&to=2026-12-12", {
        headers: { cookie: "access_token=abc", host: "fde.stdrd.store", "cf-connecting-ip": "203.0.113.7", "cf-ray": "x", accept: "application/json" },
      }),
      env,
    });
    const [{ url, init }] = calls;
    expect(url).toBe("https://origin.test/api/v1/me/events?from=2026-11-01&to=2026-12-12");
    expect(init).toMatchObject({ method: "GET", redirect: "manual", body: undefined });
    const h = init.headers as Headers;
    expect(h.get("cookie")).toBe("access_token=abc");
    expect(h.get("accept")).toBe("application/json");
    expect([h.get("host"), h.get("cf-ray"), h.get("cf-connecting-ip")]).toEqual([null, null, null]);
    expect([h.get("x-forwarded-host"), h.get("x-forwarded-proto"), h.get("x-forwarded-for")]).toEqual(["fde.stdrd.store", "https", "203.0.113.7"]);
  });

  test("POST 본문을 넘기고, 응답의 Set-Cookie 두 개(access · refresh)와 상태를 그대로 돌려준다", async () => {
    const headers = new Headers({ "content-type": "application/json" });
    headers.append("set-cookie", "access_token=a; Path=/api; HttpOnly; Secure; SameSite=Lax");
    headers.append("set-cookie", "refresh_token=r; Path=/api/v1/auth; HttpOnly; Secure; SameSite=Lax");
    upstream(new Response('{"user_id":1}', { status: 200, headers }));
    const res = await onRequest({
      request: req("/api/v1/auth/login", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ email: "t1@mjc.ac.kr", password: "x" }) }),
      env,
    });
    expect(new TextDecoder().decode(calls[0].init.body as ArrayBuffer)).toBe('{"email":"t1@mjc.ac.kr","password":"x"}');
    expect(res.status).toBe(200);
    expect(res.headers.getSetCookie()).toEqual([
      "access_token=a; Path=/api; HttpOnly; Secure; SameSite=Lax",
      "refresh_token=r; Path=/api/v1/auth; HttpOnly; Secure; SameSite=Lax",
    ]);
    expect(await res.json()).toEqual({ user_id: 1 });
  });

  test("바이너리(PDF) 본문 · 오류 상태 · 리다이렉트는 손대지 않는다", async () => {
    const pdf = new Uint8Array([0x25, 0x50, 0x44, 0x46, 0x2d, 0x00, 0xff]);
    upstream(new Response(pdf, { status: 200, headers: { "content-type": "application/pdf", "content-disposition": 'attachment; filename="portfolio.pdf"' } }));
    const res = await onRequest({ request: req("/api/v1/me/portfolio.pdf"), env });
    expect(res.headers.get("content-type")).toBe("application/pdf");
    expect(new Uint8Array(await res.arrayBuffer())).toEqual(pdf);

    upstream(new Response('{"error":{"code":"UNAUTHENTICATED"}}', { status: 401 }));
    expect((await onRequest({ request: req("/api/v1/me"), env })).status).toBe(401);

    upstream(new Response(null, { status: 302, headers: { location: "/api/v1/x" } }));
    const r = await onRequest({ request: req("/api/v1/y"), env });
    expect([r.status, r.headers.get("location")]).toEqual([302, "/api/v1/x"]);
  });
});
