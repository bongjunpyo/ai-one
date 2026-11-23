import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { db, meOf, resetMockDb } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

resetMockDb();
const me = meOf(db.users[0]);
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

/** 모달 안 — 헤더에도 "로그인" 버튼이 있다. */
const dlg = () => within(screen.getByRole("dialog"));
const fill = async (user: ReturnType<typeof userEvent.setup>, email: string, pw: string) => {
  await user.type(screen.getByLabelText("이메일"), email);
  await user.type(screen.getByLabelText("비밀번호"), pw);
  await user.click(dlg().getByRole("button", { name: "로그인" }));
};

describe("로그인 모달", () => {
  test("?login=1이면 열리고 이메일 칸에 포커스", async () => {
    renderRoute("/?login=1");
    expect(await screen.findByRole("dialog", { name: "로그인" })).toBeInTheDocument();
    expect(screen.getByLabelText("이메일")).toHaveFocus();
  });

  test("빈 칸으로 제출하면 칸마다 안내 · 요청 안 보냄", async () => {
    const user = userEvent.setup();
    renderRoute("/?login=1");
    await screen.findByRole("dialog");
    await user.click(dlg().getByRole("button", { name: "로그인" }));
    expect(screen.getByText("이메일을 입력해 주세요.")).toBeInTheDocument();
    expect(screen.getByText("비밀번호를 입력해 주세요.")).toBeInTheDocument();
    expect(screen.getByLabelText("이메일")).toHaveAttribute("aria-invalid", "true");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test("제출 body = {email(앞뒤 공백 제거), password} → 성공하면 /roadmap", async () => {
    fetchMock.mockResolvedValueOnce(json(200, me));
    const user = userEvent.setup();
    const { router } = renderRoute("/?login=1");
    await screen.findByRole("dialog");
    await fill(user, "  hong@mjc.ac.kr ", "aion1234");
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(/\/api\/v1\/auth\/login$/);
    expect(JSON.parse(init.body)).toEqual({ email: "hong@mjc.ac.kr", password: "aion1234" });
    await waitFor(() => expect(router.state.location.pathname).toBe("/roadmap"));
  });

  test("?next가 있으면 로그인 뒤 그 화면으로", async () => {
    fetchMock.mockResolvedValueOnce(json(200, me));
    const user = userEvent.setup();
    const { router } = renderRoute("/?login=1&next=%2Fcalendar%3Fmonth%3D2026-11");
    await screen.findByRole("dialog");
    await fill(user, "hong@mjc.ac.kr", "aion1234");
    await waitFor(() => expect(router.state.location.pathname + router.state.location.search).toBe("/calendar?month=2026-11"));
  });

  test("401 INVALID_CREDENTIALS → 어느 쪽이 틀렸는지 말하지 않는 안내", async () => {
    fetchMock.mockResolvedValueOnce(json(401, { error: { code: "INVALID_CREDENTIALS", message: "x" } }));
    const user = userEvent.setup();
    renderRoute("/?login=1");
    await screen.findByRole("dialog");
    await fill(user, "hong@mjc.ac.kr", "wrong1234");
    expect(await screen.findByRole("alert")).toHaveTextContent("이메일 또는 비밀번호가 맞지 않아요.");
  });

  test("429 LOGIN_LOCKED → 남은 시간 표시 · 버튼 잠김 · 시간이 지나면 풀림", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    fetchMock.mockResolvedValueOnce(json(429, { error: { code: "LOGIN_LOCKED", message: "x", details: { retry_after: 61 } } }));
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderRoute("/?login=1");
    await screen.findByRole("dialog");
    await fill(user, "hong@mjc.ac.kr", "wrong1234");
    expect(await screen.findByRole("alert")).toHaveTextContent("1분 1초 뒤에");
    expect(dlg().getByRole("button", { name: "로그인" })).toBeDisabled();
    await act(async () => void vi.advanceTimersByTime(62_000));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(dlg().getByRole("button", { name: "로그인" })).toBeEnabled();
  });

  test("네트워크 오류 → 연결 확인 안내", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    const user = userEvent.setup();
    renderRoute("/?login=1");
    await screen.findByRole("dialog");
    await fill(user, "hong@mjc.ac.kr", "aion1234");
    expect(await screen.findByRole("alert")).toHaveTextContent("연결을 확인해 주세요.");
  });

  test("닫으면 ?login만 빠지고 ?next는 남는다", async () => {
    const user = userEvent.setup();
    const { router } = renderRoute("/?login=1&next=%2Fcerts");
    await screen.findByRole("dialog");
    await user.click(screen.getByRole("button", { name: "닫기" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(router.state.location.search).toBe("?next=%2Fcerts");
  });

  test("가입 · 비밀번호 찾기 링크", async () => {
    renderRoute("/?login=1");
    await screen.findByRole("dialog");
    expect(screen.getByRole("link", { name: "회원가입하러가기 →" })).toHaveAttribute("href", "/signup");
    expect(screen.getByRole("link", { name: "비밀번호를 잊으셨나요?" })).toHaveAttribute("href", "/reset-password");
  });
});

describe("소개 페이지", () => {
  test("헤더 회원가입 → /signup, 지원 학교·공식 아님 안내(로그인 전 푸터), 헤더 로그인 → 모달", async () => {
    const user = userEvent.setup();
    const { router } = renderRoute("/");
    expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent("학과와 직무만 고르면졸업까지의 길이 보여요");
    expect(screen.getByText(/이메일로 가입하고, 학생증 같은 서류로 학교를 확인해요/)).toBeInTheDocument();
    expect(screen.getByText(/학교 공식 서비스가 아니에요/)).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "로그인" })[0]);
    expect(await screen.findByRole("dialog", { name: "로그인" })).toBeInTheDocument();
    expect(router.state.location.search).toBe("?login=1");
    await user.click(screen.getByRole("button", { name: "닫기" }));
    await user.click(within(screen.getByRole("banner")).getByRole("button", { name: "회원가입" }));
    expect(router.state.location.pathname).toBe("/signup");
  });
});
