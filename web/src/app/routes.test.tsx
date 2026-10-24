import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { db, meOf, resetMockDb } from "@/mocks/state";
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
