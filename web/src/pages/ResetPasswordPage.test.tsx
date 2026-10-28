import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { server } from "@/mocks/server";
import { db, DEMO, MOCK_CODE, resetMockDb } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 07 — 비밀번호 재설정 3단계(이메일 → 인증번호 → 새 비밀번호). 목 백엔드에 실제로 요청을 보낸다.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => resetMockDb());
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

type User = ReturnType<typeof userEvent.setup>;
const P = (p: string) => `*/api/v1${p}`;

async function toNewPassword(user: User, email = DEMO.email) {
  await user.type(await screen.findByLabelText("이메일"), email);
  await user.click(screen.getByRole("button", { name: "인증번호 받기" }));
  await user.type(await screen.findByLabelText("인증번호 6자리"), MOCK_CODE);
  return screen.findByRole("heading", { name: "새 비밀번호" });
}

describe("비밀번호 재설정 (07)", () => {
  test("완주: 새 비밀번호로 바뀌고 로그인 모달이 안내와 함께 열린다 · 이메일은 채워져 있다", async () => {
    const user = userEvent.setup();
    const { router } = renderRoute("/reset-password");
    expect(await screen.findByRole("heading", { name: "비밀번호 재설정" })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "재설정 단계" })).toHaveTextContent(/이메일.*인증번호.*새 비밀번호/);
    await toNewPassword(user);
    await user.type(screen.getByLabelText("새 비밀번호"), "newpass1!");
    await user.type(screen.getByLabelText("새 비밀번호 확인"), "newpass1!");
    await user.click(screen.getByRole("button", { name: "비밀번호 바꾸기" }));
    await waitFor(() => expect(router.state.location.pathname + router.state.location.search).toBe("/?login=1"));
    const dlg = within(await screen.findByRole("dialog", { name: "로그인" }));
    expect(dlg.getByText("비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.")).toBeInTheDocument();
    expect(dlg.getByLabelText("이메일")).toHaveValue(DEMO.email);
    expect(db.users[0].password).toBe("newpass1!");
  });

  test("가입하지 않은 이메일도 같은 안내로 2단계 — 계정이 있는지 알려 주지 않는다", async () => {
    const user = userEvent.setup();
    renderRoute("/reset-password");
    await user.type(await screen.findByLabelText("이메일"), "nobody@example.com");
    await user.click(screen.getByRole("button", { name: "인증번호 받기" }));
    expect(await screen.findByText(/가입한 이메일이면 nobody@example\.com 주소로 6자리 인증번호를 보냈어요/)).toBeInTheDocument();
  });

  test("새 비밀번호 규칙 · 확인 불일치는 칸마다 안내하고 보내지 않는다", async () => {
    const user = userEvent.setup();
    renderRoute("/reset-password");
    await toNewPassword(user);
    await user.type(screen.getByLabelText("새 비밀번호"), "abcdefg1");
    await user.type(screen.getByLabelText("새 비밀번호 확인"), "abcdefg2");
    await user.click(screen.getByRole("button", { name: "비밀번호 바꾸기" }));
    expect(screen.getByLabelText("새 비밀번호")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("비밀번호가 서로 달라요.")).toBeInTheDocument();
    expect(db.users[0].password).toBe(DEMO.password);
  });

  test("인증 시간이 지났으면(401 VERIFY_TOKEN_INVALID) 1단계로 돌아가 안내", async () => {
    server.use(http.post(P("/auth/password/reset"), () => HttpResponse.json({ error: { code: "VERIFY_TOKEN_INVALID", message: "x" } }, { status: 401 })));
    const user = userEvent.setup();
    renderRoute("/reset-password");
    await toNewPassword(user);
    await user.type(screen.getByLabelText("새 비밀번호"), "newpass1!");
    await user.type(screen.getByLabelText("새 비밀번호 확인"), "newpass1!");
    await user.click(screen.getByRole("button", { name: "비밀번호 바꾸기" }));
    expect(await screen.findByText("인증 시간이 지났어요. 처음부터 다시 해 주세요.")).toBeInTheDocument();
    expect(screen.getByLabelText("이메일")).toHaveValue(DEMO.email);
  });
});
