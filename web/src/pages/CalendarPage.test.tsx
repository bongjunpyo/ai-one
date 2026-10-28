import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { server } from "@/mocks/server";
import { db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 05 — 캘린더. 시연 계정 일정 5개(목 state.ts)로 목 백엔드에 실제로 요청한다. 오늘은 2026-10-28로 고정.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 9, 28, 12));
  resetMockDb();
  session.set(1);
});
afterEach(() => {
  server.resetHandlers();
  vi.useRealTimers();
});
afterAll(() => server.close());

const open = async (path = "/calendar?month=2026-11") => {
  const user = userEvent.setup();
  const view = renderRoute(path, { me: meOf(db.users[0]) });
  await screen.findByRole("group", { name: /달력$/ });
  return { user, ...view };
};
const cell = (name: RegExp) => screen.getByRole("button", { name });
const panel = () => within(screen.getByRole("heading", { level: 2, name: /^\d+월 \d+일 \(.\)$/ }).closest("section")!);
const search = (router: { state: { location: { search: string } } }) => new URLSearchParams(router.state.location.search);

describe("캘린더 (05)", () => {
  test("11월 — 6주 42칸, 겹침 · 마감 칩, 날짜를 누르면 그날 일정", async () => {
    const { user } = await open();
    expect(within(screen.getByRole("group", { name: "2026년 11월 달력" })).getAllByRole("button")).toHaveLength(42);
    expect(cell(/^11월 20일/)).toHaveAccessibleName("11월 20일 금요일, 겹친 기간 4개, 웹프로그래밍실습 팀과제 마감일");
    expect(within(cell(/^11월 20일/)).getByText("웹프로그래밍실습 팀과제")).toBeInTheDocument();
    // 오늘(10-28)이 이 달이 아니면 1일
    expect(panel().getByRole("heading")).toHaveTextContent("11월 1일 (일)");

    await user.click(cell(/^11월 20일/));
    expect(cell(/^11월 20일/)).toHaveAttribute("aria-pressed", "true");
    expect(panel().getByText("겹친 기간 4개 · 응시일·마감일 1개")).toBeInTheDocument();
    expect(panel().getAllByRole("listitem")).toHaveLength(4);
  });

  test("기간이 끝난 뒤의 응시일도 그날 목록에 — 회차 · D-n · 메모", async () => {
    const { user } = await open();
    await user.click(cell(/^11월 7일/));
    const item = panel().getByRole("listitem");
    expect(item).toHaveTextContent("정보처리산업기사 실기응시일");
    expect(item).toHaveTextContent("공부 10.19 ~ 11.06 · 응시일 11.07D-10");
    expect(item).toHaveTextContent("2026년도 제3회 · 실기");
    expect(item).toHaveTextContent("메모 · 실기 기출 3회독");
  });

  test("종류 필터 — 프로젝트만 보면 겹침도 프로젝트로만", async () => {
    const { user, router } = await open();
    await user.click(screen.getByRole("radio", { name: "프로젝트" }));
    await waitFor(() => expect(cell(/^11월 20일/)).toHaveAccessibleName("11월 20일 금요일, 겹친 기간 2개, 웹프로그래밍실습 팀과제 마감일"));
    expect(search(router).get("kind")).toBe("project");
    // 네트워크관리사(자격증) 응시일 칩은 빠지고, 캡스톤(프로젝트) 기간만 남는다
    expect(cell(/^11월 28일/)).toHaveAccessibleName("11월 28일 토요일, 겹친 기간 1개");
    expect(screen.getByRole("radio", { name: "프로젝트" })).toHaveAttribute("aria-checked", "true");
  });

  test("달 넘기기 · 다른 달 날짜 · 오늘", async () => {
    const { user, router } = await open();
    await user.click(screen.getByRole("button", { name: "다음 달" }));
    expect(await screen.findByRole("group", { name: "2026년 12월 달력" })).toBeInTheDocument();
    expect(search(router).get("month")).toBe("2026-12");

    await user.click(screen.getByRole("button", { name: "이전 달" }));
    await screen.findByRole("group", { name: "2026년 11월 달력" });
    await user.click(cell(/^12월 4일/));
    expect(await screen.findByRole("group", { name: "2026년 12월 달력" })).toBeInTheDocument();
    expect(panel().getByRole("heading")).toHaveTextContent("12월 4일 (금)");

    await user.click(screen.getByRole("button", { name: "오늘" }));
    expect(await screen.findByRole("group", { name: "2026년 10월 달력" })).toBeInTheDocument();
    expect(search(router).has("month")).toBe(false);
    expect(cell(/^10월 28일/)).toHaveAttribute("aria-current", "date");
    expect(panel().getByRole("heading")).toHaveTextContent("10월 28일 (수)");
  });

  test("삭제는 한 번 더 묻는다 — 취소하면 그대로, 삭제하면 목록에서 빠짐", async () => {
    const { user } = await open();
    await user.click(cell(/^11월 22일/));
    await user.click(panel().getByRole("button", { name: "리눅스마스터 2급 삭제" }));
    expect(panel().getByText(/일정을 삭제할까요\?/)).toBeInTheDocument();
    await user.click(panel().getByRole("button", { name: "취소" }));
    expect(panel().getByRole("button", { name: "리눅스마스터 2급 삭제" })).toBeInTheDocument();

    await user.click(panel().getByRole("button", { name: "리눅스마스터 2급 삭제" }));
    await user.click(panel().getByRole("button", { name: "삭제" }));
    await waitFor(() => expect(panel().queryByRole("button", { name: "리눅스마스터 2급 삭제" })).toBeNull());
    expect(panel().getAllByRole("listitem")).toHaveLength(2);
    expect(db.events.map((e) => e.event_id)).not.toContain(5);
  });

  test("일정 추가 · 수정은 주소로 창을 연다 (?add · ?edit — 창 내용은 FE-09)", async () => {
    const { user, router } = await open();
    await user.click(screen.getByRole("button", { name: "+ 일정 추가" }));
    expect(screen.getByRole("dialog", { name: "일정 추가" })).toBeInTheDocument();
    expect(search(router).get("add")).toBe("cert");
    await user.click(screen.getByRole("button", { name: "닫기" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(search(router).has("add")).toBe(false);

    await user.click(cell(/^11월 20일/));
    await user.click(panel().getByRole("button", { name: "+ 이 날에 일정 추가" }));
    expect(search(router).get("date")).toBe("2026-11-20");
    await user.click(screen.getByRole("button", { name: "닫기" }));
    await user.click(panel().getByRole("button", { name: "웹프로그래밍실습 팀과제 수정" }));
    expect(screen.getByRole("dialog", { name: "일정 수정" })).toBeInTheDocument();
    expect(search(router).get("edit")).toBe("3");
  });

  test("일정이 없으면 고른 날에 안내", async () => {
    db.events = [];
    await open();
    expect(panel().getByText("이 날 일정이 없어요.")).toBeInTheDocument();
    expect(cell(/^11월 20일/)).toHaveAccessibleName("11월 20일 금요일");
  });
});
