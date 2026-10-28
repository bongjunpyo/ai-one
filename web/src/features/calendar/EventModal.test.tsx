import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { server } from "@/mocks/server";
import { db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 09a · 09b — 일정 추가 · 수정 창. 캘린더 주소(?add · ?edit)로 열고 목 백엔드에 실제로 저장한다. 오늘은 2026-10-28.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 9, 28, 12));
  resetMockDb();
  session.set(1);
});
afterEach(() => {
  server.resetHandlers();
  server.events.removeAllListeners();
  vi.useRealTimers();
});
afterAll(() => server.close());

const open = async (query: string) => {
  const user = userEvent.setup();
  const view = renderRoute(`/calendar?month=2026-11&${query}`, { me: meOf(db.users[0]) });
  const dialog = await screen.findByRole("dialog");
  return { user, dialog: within(dialog), ...view };
};
const value = (d: ReturnType<typeof within>, label: string) => (d.getByLabelText(label) as HTMLInputElement).value;
const setDate = (d: ReturnType<typeof within>, label: string, v: string) => fireEvent.change(d.getByLabelText(label), { target: { value: v } });
const last = () => db.events[db.events.length - 1];

describe("일정 추가 · 자격증 (09a)", () => {
  test("자격증 화면에서 오면 자격증 · 회차가 채워지고, 응시일 = 시험 시작일 · 공부 기간 = 30일 전 ~ 응시일로 저장", async () => {
    const { user, dialog, router } = await open("add=cert&cert_id=qnet-2290&round_id=1036");
    expect(await dialog.findByRole("radio", { name: /2026년도 제3회 · 실기/ })).toBeChecked();
    expect(dialog.getByText("정보처리산업기사")).toBeInTheDocument();
    expect(value(dialog, "응시일")).toBe("2026-10-24");
    expect([value(dialog, "공부 기간 시작"), value(dialog, "공부 기간 끝")]).toEqual(["2026-09-24", "2026-10-24"]);

    await user.click(dialog.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(last()).toMatchObject({
      title: "정보처리산업기사 실기", cert: { cert_id: "qnet-2290" }, round: { round_id: 1036, phase: "practical" },
      period: { start: "2026-09-24", end: "2026-10-24" }, key_date: "2026-10-24",
    });
    expect(new URLSearchParams(router.state.location.search).has("add")).toBe(false);
  });

  // 실제 서버 10-28: 정보처리산업기사 3회 실기는 접수(~10-19)가 끝나 upcoming 목록에 없지만 자격증 화면은 그 회차를 넘긴다(jp #66 리뷰).
  // 목은 MOCK_TODAY(10-18)라 접수가 열려 있어서 회차 응답을 바꿔 끼운다.
  const rounds = (items: unknown[]) => server.use(http.get("*/api/v1/certs/:certId/rounds", ({ params }) => HttpResponse.json({ cert_id: params.certId, items })));

  test("접수가 끝난 회차로 오면 — 회차가 사라졌다고 하지 않고 접수가 끝났다고 안내", async () => {
    rounds([]);
    const { dialog } = await open("add=cert&cert_id=qnet-2290&round_id=1036");
    expect(await dialog.findByText("접수가 끝난 회차예요. 응시일을 직접 입력해 주세요.")).toBeInTheDocument();
    expect(dialog.queryByText(/접수가 남은 회차가 없어요/)).toBeNull();
    expect(dialog.getByText("정보처리산업기사")).toBeInTheDocument();
    expect(value(dialog, "응시일")).toBe("");
  });

  test("접수가 끝난 회차로 왔는데 다른 회차가 있으면 — 안내 + 그 회차들, 직접 입력이 골라진 채로", async () => {
    rounds([{ round_id: 2001, impl_year: 2027, impl_seq: 1, label: "국가기술자격 기사 (2027년도 제1회)", status: "upcoming", written_reg: { start: "2027-01-12", end: "2027-01-15" }, written_exam: { start: "2027-02-07", end: "2027-03-04" } }]);
    const { dialog } = await open("add=cert&cert_id=qnet-2290&round_id=1036");
    expect(await dialog.findByText("자격증 화면에서 고른 회차는 접수가 끝났어요. 다른 회차를 고르거나 응시일을 직접 입력해 주세요.")).toBeInTheDocument();
    expect(dialog.getByRole("radio", { name: /2027년도 제1회 · 필기/ })).not.toBeChecked();
    expect(dialog.getByRole("radio", { name: /회차 없이 날짜 직접 입력/ })).toBeChecked();
  });

  test("채워진 자격증도 지우고 다시 고를 수 있다", async () => {
    const { user, dialog } = await open("add=cert&cert_id=qnet-2290&round_id=1036");
    await dialog.findByRole("radio", { name: /2026년도 제3회 · 실기/ });
    await user.click(dialog.getByRole("button", { name: "자격증 다시 고르기" }));
    await waitFor(() => expect(dialog.getByRole("combobox", { name: "자격증" })).toHaveFocus());
    expect(dialog.getByText("자격증을 고르면 회차가 나와요.")).toBeInTheDocument();
  });

  test("검색해서 고르기 → 응시일을 바꾸면 공부 기간이 따라가고, 기간을 직접 고치면 그 뒤로는 그대로", async () => {
    const { user, dialog } = await open("add=cert");
    await user.type(dialog.getByRole("combobox", { name: "자격증" }), "정보처");
    await user.click(await screen.findByRole("option", { name: /^정보처리산업기사/ }));
    await user.click(await dialog.findByRole("radio", { name: /2026년도 제3회 · 실기/ }));
    setDate(dialog, "응시일", "2026-11-05");
    expect([value(dialog, "공부 기간 시작"), value(dialog, "공부 기간 끝")]).toEqual(["2026-10-06", "2026-11-05"]);

    setDate(dialog, "공부 기간 시작", "2026-10-20");
    setDate(dialog, "응시일", "2026-11-10");
    expect([value(dialog, "공부 기간 시작"), value(dialog, "공부 기간 끝")]).toEqual(["2026-10-20", "2026-11-05"]);

    // 회차 시험 기간(10.24 ~ 11.13) 밖이면 저장하지 않는다
    const before = db.events.length;
    setDate(dialog, "응시일", "2026-11-20");
    await user.click(dialog.getByRole("button", { name: "저장" }));
    expect(dialog.getByText("시험 기간 10.24 ~ 11.13 안에서 골라 주세요.")).toBeInTheDocument();
    expect(db.events).toHaveLength(before);
  });

  test("회차 자료가 없는 자격증은 안내 → 응시일 직접, 이름은 \"{자격증} 준비\"", async () => {
    const { user, dialog } = await open("add=cert");
    await user.type(dialog.getByRole("combobox", { name: "자격증" }), "네트워크관리");
    await user.click(await screen.findByRole("option", { name: /^네트워크관리사/ }));
    expect(await dialog.findByText("접수가 남은 회차가 없어요. 응시일을 직접 입력해 주세요.")).toBeInTheDocument();
    setDate(dialog, "응시일", "2026-12-05");
    await user.click(dialog.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(last()).toMatchObject({ title: "네트워크관리사 준비", round: null, period: { start: "2026-11-05", end: "2026-12-05" }, key_date: "2026-12-05" });
  });

  test("목록에 없으면 적은 이름 그대로(cert 없이 title)", async () => {
    const { user, dialog } = await open("add=cert");
    await user.type(dialog.getByRole("combobox", { name: "자격증" }), "SQLD");
    await user.click(await screen.findByRole("option", { name: /‘SQLD’로 직접 입력/ }));
    expect(dialog.getByText("직접 입력")).toBeInTheDocument();
    expect(dialog.queryByRole("radio", { name: /회차 없이/ })).toBeNull();
    setDate(dialog, "응시일", "2026-11-29");
    await user.click(dialog.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(last()).toMatchObject({ kind: "cert", title: "SQLD", cert: null, key_date: "2026-11-29" });
  });

  test("\"+ 이 날에 일정 추가\"(?date=)는 응시일에 그 날짜", async () => {
    const { dialog } = await open("add=cert&date=2026-11-20");
    expect(value(dialog, "응시일")).toBe("2026-11-20");
    expect([value(dialog, "공부 기간 시작"), value(dialog, "공부 기간 끝")]).toEqual(["2026-10-21", "2026-11-20"]);
  });
});

describe("일정 추가 · 프로젝트 (09b)", () => {
  test("이름이 없으면 저장하지 않는다 · 마감일은 기간 끝을 따라간다", async () => {
    const { user, dialog } = await open("add=cert");
    await user.click(dialog.getByRole("radio", { name: "프로젝트" }));
    setDate(dialog, "프로젝트 기간 시작", "2026-11-23");
    setDate(dialog, "프로젝트 기간 끝", "2026-12-01");
    expect(value(dialog, "마감일")).toBe("2026-12-01");

    const before = db.events.length;
    await user.click(dialog.getByRole("button", { name: "저장" }));
    expect(dialog.getByText("프로젝트 이름을 적어 주세요.")).toBeInTheDocument();
    expect(db.events).toHaveLength(before);

    await user.type(dialog.getByLabelText("프로젝트 이름"), "모바일앱 기말 과제");
    await user.click(dialog.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(last()).toMatchObject({ kind: "project", title: "모바일앱 기말 과제", period: { start: "2026-11-23", end: "2026-12-01" }, key_date: "2026-12-01" });
  });

  test("서버가 fields로 돌려준 오류는 그 입력 아래에", async () => {
    server.use(http.post("*/api/v1/me/events", () => HttpResponse.json({ error: { code: "VALIDATION_FAILED", message: "입력값을 확인해 주세요.", fields: { "period.end": "기간이 너무 길어요." } } }, { status: 400 })));
    const { user, dialog } = await open("add=project");
    await user.type(dialog.getByLabelText("프로젝트 이름"), "팀과제");
    setDate(dialog, "프로젝트 기간 시작", "2026-11-23");
    setDate(dialog, "프로젝트 기간 끝", "2026-12-01");
    await user.click(dialog.getByRole("button", { name: "저장" }));
    expect(await dialog.findByText("기간이 너무 길어요.")).toBeInTheDocument();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
});

describe("일정 수정", () => {
  test("바뀐 칸만 보낸다 — 사용자가 붙인 이름은 그대로 · 종류는 못 바꿈", async () => {
    const bodies: unknown[] = [];
    server.events.on("request:start", async ({ request }) => {
      if (request.method === "PATCH") bodies.push(await request.clone().json());
    });
    const { user, dialog } = await open("edit=2");
    expect(screen.getByRole("dialog", { name: "일정 수정" })).toBeInTheDocument();
    expect(dialog.queryByRole("radio", { name: "프로젝트" })).toBeNull();
    expect(dialog.getByText("네트워크관리사")).toBeInTheDocument();
    await user.type(dialog.getByLabelText(/메모/), "기출 2회");
    await user.click(dialog.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(bodies).toEqual([{ memo: "기출 2회" }]);
    expect(db.events.find((e) => e.event_id === 2)).toMatchObject({ title: "네트워크관리사 2급", memo: "기출 2회" });
  });

  test("프로젝트 — 원래 마감일이 기간 끝과 같았으면 수정에서도 따라가고, 달랐으면 그대로", async () => {
    const { dialog, unmount } = await open("edit=3");
    setDate(dialog, "프로젝트 기간 끝", "2026-11-25");
    expect(value(dialog, "마감일")).toBe("2026-11-25");
    unmount();

    db.events.find((e) => e.event_id === 3)!.key_date = "2026-11-18";
    const second = await open("edit=3");
    setDate(second.dialog, "프로젝트 기간 끝", "2026-11-25");
    expect(value(second.dialog, "마감일")).toBe("2026-11-18");
  });

  test("삭제는 창 안에서 한 번 더 묻는다", async () => {
    const { user, dialog } = await open("edit=3");
    await user.click(dialog.getByRole("button", { name: "삭제" }));
    expect(dialog.getByText(/일정을 삭제할까요\? 되돌릴 수 없어요\./)).toBeInTheDocument();
    expect(dialog.queryByRole("button", { name: "저장" })).toBeNull();
    await user.click(dialog.getByRole("button", { name: "취소" }));
    expect(dialog.getByRole("button", { name: "저장" })).toBeInTheDocument();

    await user.click(dialog.getByRole("button", { name: "삭제" }));
    await user.click(dialog.getByRole("button", { name: "삭제" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(db.events.map((e) => e.event_id)).not.toContain(3);
  });
});
