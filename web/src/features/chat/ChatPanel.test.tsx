import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import type { ChatIn } from "@/api/types";
import { NOT_FOUND } from "@/mocks/chat";
import { server } from "@/mocks/server";
import { db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";
import { recentHistory } from "./ChatPanel";
import { type ChatMessage, SLOW_MS } from "./MessageList";

// FE-12 (시안 12a ~ 12e · 명세 POST /chat) — 시연 계정으로 목 백엔드에 실제로 묻는다. 목은 서버와 같은 순서(찾기 → 동의 없음 → 찾은 글 없음 → AI 답).
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  resetMockDb();
  session.set(1);
});
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

const open = async ({ consent = true } = {}) => {
  db.users[0].consent_ai = consent;
  const user = userEvent.setup();
  const view = renderRoute("/roadmap", { me: meOf(db.users[0]) });
  await user.click(await screen.findByRole("button", { name: "AI 챗봇" }));
  const panel = () => within(screen.getByRole("dialog", { name: "학교 공지 도우미" }));
  return { user, panel, ...view };
};
const input = () => screen.getByRole("textbox", { name: "질문" });

describe("챗봇 패널", () => {
  test("추천 질문 → 내 질문 · AI 답 · 출처([1]부터, 새 탭), 머리 배지 「AI 답변」", async () => {
    const { user, panel } = await open();
    expect(panel().getByText("AI 답변")).toBeInTheDocument();
    await user.click(panel().getByRole("button", { name: "수강신청 기간이 언제야?" }));
    expect(panel().getByText("수강신청 기간이 언제야?")).toBeInTheDocument();
    const sources = await panel().findByRole("list", { name: "출처" });
    const items = within(sources).getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("[1]");
    expect(within(items[0]).getByRole("link")).toHaveAttribute("target", "_blank");
    expect(panel().getByText(/자세한 내용은 아래 출처/)).toBeInTheDocument();
    // 답 속 [1]은 첫 번째 출처로 가는 링크
    expect(panel().getByRole("link", { name: /^출처 1: / })).toHaveAttribute("href", within(items[0]).getByRole("link").getAttribute("href"));
    expect(panel().queryByRole("button", { name: "졸업사정 안내 알려줘" })).toBeNull(); // 추천 질문은 처음에만
  });

  test("Enter로 보내고 Shift+Enter는 줄바꿈, 한글 조합 중 Enter는 보내지 않는다 · 300자 세기", async () => {
    const { user, panel } = await open();
    await user.type(input(), "기말고사");
    expect(panel().getByText(/4 \/ 300/)).toBeInTheDocument();
    await user.type(input(), "{Shift>}{Enter}{/Shift}");
    expect(input()).toHaveValue("기말고사\n");
    input().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, isComposing: true }));
    expect(panel().queryByRole("status")).toBeNull();
    await user.type(input(), "일정{Enter}");
    expect(await panel().findByRole("list", { name: "출처" })).toBeInTheDocument();
    expect(input()).toHaveValue("");
  });

  test("AI 동의가 없으면 처음부터 동의 안내 · 찾은 글만(배지 「검색만」), 「동의하러 가기」는 마이페이지로", async () => {
    const { user, panel, router } = await open({ consent: false });
    expect(panel().getByText("검색만")).toBeInTheDocument();
    expect(panel().getByText(/AI 챗봇 답변 동의/)).toBeInTheDocument();
    await user.click(panel().getByRole("button", { name: "졸업사정 안내 알려줘" }));
    expect(await panel().findByText(/관련 글 \d+건을 찾았어요/)).toBeInTheDocument();
    await user.click(panel().getByRole("link", { name: "동의하러 가기" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/me"));
  });

  test("맥 Gemma가 꺼져 있으면(search_only · ai_unavailable) 안내 줄과 찾은 글", async () => {
    db.aiUp = false;
    const { user, panel } = await open();
    await user.click(panel().getByRole("button", { name: "이번 학기 학사일정" }));
    expect(await panel().findByText("지금은 AI 답변을 쓸 수 없어요. 관련 공지를 찾아 드려요.")).toBeInTheDocument();
    expect(panel().getByText("검색만")).toBeInTheDocument();
    expect(panel().getByRole("list", { name: "출처" })).toBeInTheDocument();
  });

  test("찾은 글이 없으면 서버의 고정 문구만, 출처 없음", async () => {
    const { user, panel } = await open();
    await user.type(input(), "쿼카체육대회 뭐야{Enter}");
    expect(await panel().findByText(NOT_FOUND)).toBeInTheDocument();
    expect(panel().queryByRole("list", { name: "출처" })).toBeNull();
  });

  test("1분에 10번을 넘기면(429) 몇 초 뒤에 다시 물어보라고 · 대화는 그대로", async () => {
    db.chatHits.set(1, Array.from({ length: 10 }, () => Date.now()));
    const { user, panel } = await open();
    await user.type(input(), "기말고사 언제야{Enter}");
    expect(await panel().findByRole("alert")).toHaveTextContent(/질문이 많아요\. \d+초 뒤에 다시 물어봐 주세요 \(1분에 10번까지\)/);
    expect(panel().getByText("기말고사 언제야")).toBeInTheDocument();
  });

  test("요청에 최근 대화 4개까지(오래된 것부터) · 질문은 앞뒤 공백 없이", async () => {
    const bodies: ChatIn[] = [];
    server.events.on("request:start", async ({ request }) => {
      if (request.method === "POST" && request.url.endsWith("/api/v1/chat")) bodies.push(await request.clone().json());
    });
    const { user } = await open();
    for (const q of ["기말고사 언제야", "휴학 신청 방법", "  장학금 신청  "]) {
      await user.type(input(), `${q}{Enter}`);
      await waitFor(() => expect(input()).toBeEnabled());
    }
    server.events.removeAllListeners();
    expect(bodies.map((b) => b.question)).toEqual(["기말고사 언제야", "휴학 신청 방법", "장학금 신청"]);
    expect(bodies[0].history).toEqual([]);
    expect(bodies[2].history).toHaveLength(4);
    expect(bodies[2].history?.[0]).toEqual({ role: "user", content: "기말고사 언제야" });
    expect(bodies[2].history?.[1].role).toBe("assistant");
  });

  test("닫으면(Esc · 닫기) 버튼으로 돌아가고, 다시 열어도 대화는 남는다", async () => {
    const { user, panel } = await open();
    await user.type(input(), "기말고사 언제야{Enter}");
    await panel().findByRole("list", { name: "출처" });
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "학교 공지 도우미" })).toBeNull();
    expect(screen.getByRole("button", { name: "AI 챗봇" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "AI 챗봇" }));
    expect(panel().getByText("기말고사 언제야")).toBeInTheDocument();
    await user.click(panel().getByRole("button", { name: "챗봇 닫기" }));
    expect(screen.queryByRole("dialog", { name: "학교 공지 도우미" })).toBeNull();
  });

  test("승인 전 학생 · 로그인 전에는 버튼이 없다 (C40)", async () => {
    const pending = { ...meOf(db.users[0]), verification: { status: "pending" as const, doc_type: "student_card" as const, submitted_at: "2026-11-20T10:00:00+09:00", decided_at: null, reject_reason: null } };
    const v = renderRoute("/verify", { me: pending });
    await screen.findByRole("heading", { name: "서류를 확인하고 있어요" });
    expect(screen.queryByRole("button", { name: "AI 챗봇" })).toBeNull();
    v.unmount();
    renderRoute("/", { me: null });
    await screen.findByRole("button", { name: "로그인" });
    expect(screen.queryByRole("button", { name: "AI 챗봇" })).toBeNull();
  });

  test("서버 오류면 다시 물어보라고 한다", async () => {
    server.use(http.post("*/api/v1/chat", () => HttpResponse.json({ error: { code: "INTERNAL", message: "x" } }, { status: 500 })));
    const { user, panel } = await open();
    await user.type(input(), "기말고사{Enter}");
    expect(await panel().findByRole("alert")).toHaveTextContent("답을 받지 못했어요. 잠시 후 다시 물어봐 주세요.");
  });
});

test("recentHistory — 답 없는 search_only · 오류는 빼고 오래된 것부터 4개", () => {
  const out = (answer: string | null) => ({ mode: answer ? ("ai" as const) : ("search_only" as const), answer, reason: null, sources: [] });
  const msgs: ChatMessage[] = [
    { id: 1, role: "user", text: "q1" },
    { id: 2, role: "bot", out: out("a1") },
    { id: 3, role: "user", text: "q2" },
    { id: 4, role: "bot", out: out(null) },
    { id: 5, role: "user", text: "q3" },
    { id: 6, role: "error", text: "x" },
    { id: 7, role: "user", text: "q4" },
    { id: 8, role: "bot", out: out("a4".repeat(300)) },
  ];
  const h = recentHistory(msgs);
  expect(h.map((x) => x.content.slice(0, 2))).toEqual(["q2", "q3", "q4", "a4"]);
  expect(h[3].content).toHaveLength(500);
});

test("8초가 넘게 기다리면 「조금 오래 걸리고 있어요」를 한 줄 더 (운영 제한 시간 30초 · 첫 질문 15초, #126)", async () => {
  resetMockDb();
  session.set(1);
  db.users[0].consent_ai = true;
  let release: () => void = () => {};
  server.use(http.post("*/api/v1/chat", () => new Promise<Response>((r) => (release = () => r(HttpResponse.json({ mode: "ai", answer: "답이에요 [1]", reason: null, sources: [] }))))));
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderRoute("/roadmap", { me: meOf(db.users[0]) });
    await user.click(await screen.findByRole("button", { name: "AI 챗봇" }));
    await user.type(screen.getByRole("textbox", { name: "질문" }), "기말고사{Enter}");
    expect(await screen.findByText("공지를 찾고 답을 쓰는 중이에요")).toBeInTheDocument();
    expect(screen.queryByText(/조금 오래 걸리고 있어요/)).toBeNull();
    await act(() => vi.advanceTimersByTime(SLOW_MS));
    expect(screen.getByText(/조금 오래 걸리고 있어요/)).toBeInTheDocument();
    await act(async () => release());
    expect(await screen.findByText(/답이에요/)).toBeInTheDocument();
    expect(screen.queryByText(/조금 오래 걸리고 있어요/)).toBeNull();
  } finally {
    vi.useRealTimers();
  }
});

test("로그아웃하면 챗봇 버튼이 사라지고 바닥글의 「학교 공식 서비스가 아니에요」가 돌아온다 (점검표 #03)", async () => {
  resetMockDb();
  session.set(1);
  const user = userEvent.setup();
  renderRoute("/roadmap", { me: meOf(db.users[0]) });
  expect(await screen.findByRole("button", { name: "AI 챗봇" })).toBeInTheDocument();
  expect(screen.queryByText("학교 공식 서비스가 아니에요")).toBeNull();
  await user.click(screen.getByRole("button", { name: "로그아웃" }));
  await waitFor(() => expect(screen.queryByRole("button", { name: "AI 챗봇" })).toBeNull());
  expect(screen.getByText("학교 공식 서비스가 아니에요")).toBeInTheDocument();
});
