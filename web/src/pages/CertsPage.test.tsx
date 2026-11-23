import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { server } from "@/mocks/server";
import { db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 04 — 자격증 화면. 시연 계정(정보통신공학과 2026 · 시스템응용SW개발엔지니어)으로 목 백엔드에 실제로 요청한다.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  resetMockDb();
  session.set(1);
});
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

const open = async (path = "/certs") => {
  const user = userEvent.setup();
  const view = renderRoute(path, { me: meOf(db.users[0]) });
  await screen.findByRole("heading", { name: /추천 자격증/ });
  return { user, ...view };
};
const card = (name: string) => screen.getAllByRole("button", { pressed: undefined }).find((b) => b.querySelector("[data-name]")?.textContent === name)!;
const detailTitle = () => screen.findByRole("heading", { level: 2, name: /산업기사|기능사|기사|관리사|마스터/ });

describe("자격증 (04)", () => {
  test("처음엔 내 학과 · 직무의 추천 자격증 5개, 첫 카드(정보처리산업기사) 상세 — 필기 3과목 · 이 학과 연결 과목", async () => {
    await open();
    expect(screen.getByRole("heading", { name: /추천 자격증 총 5개/ })).toBeInTheDocument();
    expect(card("정보처리산업기사")).toHaveAttribute("aria-pressed", "true");
    expect(await detailTitle()).toHaveTextContent("정보처리산업기사");
    const subjects = within(screen.getByRole("region", { name: "시험 과목" }));
    expect(within(subjects.getByRole("list", { name: "필기" })).getAllByRole("listitem")).toHaveLength(3);
    expect(subjects.getAllByTitle(/· (핵심|보조)$/).length).toBeGreaterThan(0);
  });

  test("카드를 누르면 그 자격 상세 · 주소에 ?cert", async () => {
    const { user, router } = await open();
    await detailTitle();
    await user.click(card("네트워크관리사"));
    await waitFor(() => expect(screen.getByRole("heading", { level: 2, name: "네트워크관리사" })).toBeInTheDocument());
    expect(card("네트워크관리사")).toHaveAttribute("aria-pressed", "true");
    expect(new URLSearchParams(router.state.location.search).get("cert")).toBe("icqa-network");
  });

  test("상세 정보가 없는 자격(ESDP 등)은 누를 수 없는 목록으로", async () => {
    await open();
    const list = screen.getByRole("list", { name: "상세 정보 준비 중인 자격증" });
    expect(within(list).getByText("ESDP")).toBeInTheDocument();
    expect(within(list).queryByRole("button")).toBeNull();
  });

  test("자격 단계를 누르면 그 자격으로 — 학과 목록에 없는 자격(정보처리기사)도 상세를 본다", async () => {
    const { user, router } = await open();
    await detailTitle();
    await user.click(within(screen.getByRole("list", { name: "자격 단계" })).getByRole("button", { name: /기사 · 정보처리기사/ }));
    await waitFor(() => expect(screen.getByRole("heading", { level: 2, name: "정보처리기사" })).toBeInTheDocument());
    expect(new URLSearchParams(router.state.location.search).get("cert")).toBe("qnet-1320");
    expect(screen.queryAllByRole("button", { pressed: true }).filter((b) => b.querySelector("[data-name]"))).toHaveLength(0);
  });

  test("주소로 바로 열기 — ?cert=qnet-6921", async () => {
    await open("/certs?cert=qnet-6921");
    await waitFor(() => expect(screen.getByRole("heading", { level: 2, name: "프로그래밍기능사" })).toBeInTheDocument());
    expect(card("프로그래밍기능사")).toHaveAttribute("aria-pressed", "true");
  });

  test("다른 학과를 보면 안내 배너 · 그 학과 자격증", async () => {
    const { user } = await open();
    await user.selectOptions(screen.getByLabelText("학과"), "mjc-electrical");
    expect(await screen.findByText("다른 학과를 보는 중이에요. 내 정보에는 저장되지 않아요.")).toBeInTheDocument();
    await waitFor(() => expect(card("전기기사")).toBeDefined());
    expect(screen.queryByRole("heading", { level: 2, name: "정보처리산업기사" })).toBeNull();
  });
});
