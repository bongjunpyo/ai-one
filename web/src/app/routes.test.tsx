import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import type { Me } from "@/api/types";
import { db, meOf, NO_VERIFICATION, resetMockDb } from "@/mocks/state";
import { renderRoute } from "@/test/utils";
import { safeNext } from "./guards";

resetMockDb();
const me = meOf(db.users[0]);

describe("로그인 가드", () => {
  test("로그아웃 상태로 /roadmap → /?login=1&next=/roadmap (로그인 모달이 열림)", async () => {
    const { router } = renderRoute("/roadmap?dept=mjc-itc");
    await waitFor(() => expect(router.state.location.pathname).toBe("/"));
    const sp = new URLSearchParams(router.state.location.search);
    expect(sp.get("next")).toBe("/roadmap?dept=mjc-itc");
    expect(sp.get("login")).toBe("1");
    expect(await screen.findByRole("dialog", { name: "로그인" })).toBeInTheDocument();
  });

  test("로그인 상태로 / → /roadmap (C4: 홈 없음)", async () => {
    const { router } = renderRoute("/", { me });
    await waitFor(() => expect(router.state.location.pathname).toBe("/roadmap"));
  });

  test("로그인 상태로 /?next=/calendar → /calendar", async () => {
    const { router } = renderRoute("/?next=%2Fcalendar", { me });
    await waitFor(() => expect(router.state.location.pathname).toBe("/calendar"));
  });

  test("next가 외부 주소면 무시하고 /roadmap", async () => {
    const { router } = renderRoute("/?next=%2F%2Fevil.example", { me });
    await waitFor(() => expect(router.state.location.pathname).toBe("/roadmap"));
  });

  test("safeNext", () => {
    expect(safeNext("/certs?cert=qnet-2290")).toBe("/certs?cert=qnet-2290");
    expect(safeNext("//evil.example")).toBeNull();
    expect(safeNext("/\\evil.example")).toBeNull();
    expect(safeNext("https://evil.example")).toBeNull();
    expect(safeNext(null)).toBeNull();
  });
});

describe("헤더", () => {
  test("로그아웃: 로그인 버튼만, 탭 없음", async () => {
    renderRoute("/");
    const header = await screen.findByRole("banner");
    expect(within(header).getByRole("button", { name: "로그인" })).toBeInTheDocument();
    expect(within(header).queryByRole("link", { name: "로드맵" })).toBeNull();
    // 탭이 없으면 메뉴 줄 자체를 만들지 않는다 — 좁은 화면에서 빈 둘째 줄이 생기지 않게
    expect(within(header).queryByRole("navigation", { name: "주요 메뉴" })).toBeNull();
  });

  test("로그인: 로드맵·자격증·캘린더 탭 + 마이페이지 + 로그아웃, 지금 탭에 aria-current", async () => {
    renderRoute("/certs", { me });
    const header = await screen.findByRole("banner");
    const nav = within(header).getByRole("navigation", { name: "주요 메뉴" });
    expect(within(nav).getAllByRole("link").map((a) => a.textContent)).toEqual(["로드맵", "자격증", "캘린더"]);
    expect(within(nav).getByRole("link", { name: "자격증" })).toHaveAttribute("aria-current", "page");
    expect(within(header).getByRole("link", { name: "마이페이지" })).toBeInTheDocument();
    expect(within(header).getByRole("button", { name: "로그아웃" })).toBeInTheDocument();
  });

  test("로고: 로그인 상태면 /roadmap으로", async () => {
    renderRoute("/certs", { me });
    expect(await screen.findByRole("link", { name: "AI:ON 처음으로" })).toHaveAttribute("href", "/roadmap");
  });
});

describe("학생 인증 가드 · 상태 표시 (C33 · Figma 10e)", () => {
  const withV = (verification: Me["verification"]) => ({ ...me, name: null, verification });
  const NONE = withV(NO_VERIFICATION);
  const PENDING = withV({ status: "pending", doc_type: "student_card", submitted_at: "2026-10-27T14:20:00+09:00", decided_at: null, reject_reason: null });
  const REJECTED = withV({ status: "rejected", doc_type: "student_card", submitted_at: "2026-10-27T14:20:00+09:00", decided_at: "2026-10-27T16:05:00+09:00", reject_reason: "사진이 흐려요." });

  test.each(["/roadmap", "/certs", "/calendar", "/me"])("서류를 아직 안 냈으면 %s → /verify", async (path) => {
    const { router } = renderRoute(path, { me: NONE });
    await waitFor(() => expect(router.state.location.pathname).toBe("/verify"));
  });

  test("서류를 아직 안 냈으면 헤더에 탭 · 마이페이지 없이 로그아웃만", async () => {
    renderRoute("/verify", { me: NONE });
    await screen.findByRole("heading", { name: "다니는 학교를 서류로 확인해요" });
    const header = within(screen.getByRole("banner"));
    expect(header.queryByRole("link", { name: "로드맵" })).toBeNull();
    expect(header.queryByRole("link", { name: "마이페이지" })).toBeNull();
    expect(header.getByRole("button", { name: "로그아웃" })).toBeInTheDocument();
  });

  test("인증 대기면 다른 화면은 그대로 쓰고, 헤더 아래에 대기 배너 · 자세히 → /verify", async () => {
    const { router } = renderRoute("/roadmap", { me: PENDING });
    const banner = await screen.findByRole("status");
    expect(router.state.location.pathname).toBe("/roadmap");
    expect(banner).toHaveTextContent("학교 인증 대기 중");
    expect(within(banner).getByRole("link", { name: "자세히" })).toHaveAttribute("href", "/verify");
    expect(within(screen.getByRole("banner")).getByRole("link", { name: "로드맵" })).toBeInTheDocument();
  });

  test("반려면 배너에 다시 내기 → /verify", async () => {
    renderRoute("/calendar", { me: REJECTED });
    const banner = await screen.findByRole("status");
    expect(banner).toHaveTextContent("학교 인증이 반려됐어요");
    expect(within(banner).getByRole("link", { name: "다시 내기 →" })).toHaveAttribute("href", "/verify");
  });

  test("/verify 화면 자신과 인증 완료면 배너 없음", async () => {
    renderRoute("/verify", { me: PENDING });
    await screen.findByRole("heading", { name: "서류를 확인하고 있어요" });
    expect(screen.queryByRole("status")).toBeNull();
    renderRoute("/roadmap", { me });
    expect(screen.queryByText(/학교 인증 대기 중|학교 인증이 반려됐어요/)).toBeNull();
  });
});
