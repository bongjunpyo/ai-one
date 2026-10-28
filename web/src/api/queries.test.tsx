import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { useCert } from "./queries";

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn((url: string) => Promise.resolve(String(url).endsWith("/me") ? json(200, { user_id: 1 }) : json(200, { cert_id: "qnet-2290" })));
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{children}</QueryClientProvider>
);
const paths = () => fetchMock.mock.calls.map(([u]) => new URL(String(u)).pathname);

describe("useCert — 로그인 상태면 상세 전에 세션 확인 (#57)", () => {
  test("로그인 상태: /me로 세션을 먼저 확인(만료면 클라이언트가 갱신)한 뒤 상세", async () => {
    const { result } = renderHook(() => useCert("qnet-2290", { deptId: "mjc-itc" }, { ensureSession: true }), { wrapper });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(paths()).toEqual(["/api/v1/me", "/api/v1/certs/qnet-2290"]);
  });

  test("로그인 전: 세션 확인 없이 상세만", async () => {
    const { result } = renderHook(() => useCert("qnet-2290", {}), { wrapper });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(paths()).toEqual(["/api/v1/certs/qnet-2290"]);
  });
});
