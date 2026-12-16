import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { server } from "@/mocks/server";
import { db, MOCK_CODE, resetMockDb } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// 목 백엔드(MSW 핸들러)에 실제로 요청을 보내 가입 3단계를 끝까지 돌린다.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => resetMockDb());
afterEach(() => {
  server.resetHandlers();
  vi.useRealTimers();
});
afterAll(() => server.close());

const NEW_EMAIL = "t1@mjc.ac.kr";
type User = ReturnType<typeof userEvent.setup>;
const P = (p: string) => `*/api/v1${p}`;
const errRes = (status: number, code: string, message: string) => HttpResponse.json({ error: { code, message } }, { status });

async function toCodeStep(user: User, email = NEW_EMAIL) {
  await user.type(await screen.findByLabelText("이메일"), email);
  await user.click(screen.getByRole("button", { name: "인증번호 받기" }));
  return screen.findByLabelText("인증번호 6자리");
}

async function toProfileStep(user: User) {
  await user.type(await toCodeStep(user), MOCK_CODE);
  return screen.findByRole("heading", { name: "정보 입력" });
}

async function fillProfile(user: User, { password = "abcd1234!", confirm = password }: { password?: string; confirm?: string } = {}) {
  await user.type(screen.getByLabelText("비밀번호"), password);
  await user.type(screen.getByLabelText("비밀번호 확인"), confirm);
  await user.selectOptions(screen.getByLabelText("학과"), "mjc-itc");
  await user.selectOptions(screen.getByLabelText("입학년도"), "2025");
}

const privacyBox = () => screen.getByRole("checkbox", { name: /개인정보 수집 · 이용 동의/ });
const aiBox = () => screen.getByRole("checkbox", { name: /AI 챗봇 답변 동의/ });
const submitBtn = () => screen.getByRole("button", { name: "가입하고 시작하기" });

describe("1단계 · 이메일", () => {
  test("개인 메일도 받는다 — 학교는 이메일이 아니라 서류로 확인 (C32)", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    expect(await screen.findByRole("heading", { name: "이메일로 가입" })).toBeInTheDocument();
    await toCodeStep(user, "kim@gmail.com");
    expect(screen.getByText(/kim@gmail\.com 주소로 6자리 인증번호를 보냈어요\. 3분 안에/)).toBeInTheDocument();
    expect(screen.queryByText(/확인했어요/)).toBeNull();
  });

  test("이미 가입한 이메일이면 로그인 링크", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await user.type(await screen.findByLabelText("이메일"), "hong@mjc.ac.kr");
    await user.click(screen.getByRole("button", { name: "인증번호 받기" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("이미 가입한 이메일이에요.");
    expect(within(alert).getByRole("link", { name: "로그인" })).toHaveAttribute("href", "/?login=1");
  });

  test("운영 메일이 꺼져 있으면(503 MAIL_UNAVAILABLE) 안내하고 2단계로 가지 않는다", async () => {
    server.use(http.post(P("/auth/email/code"), () => errRes(503, "MAIL_UNAVAILABLE", "메일 서버 없음")));
    const user = userEvent.setup();
    renderRoute("/signup");
    await user.type(await screen.findByLabelText("이메일"), NEW_EMAIL);
    await user.click(screen.getByRole("button", { name: "인증번호 받기" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("지금 메일을 보낼 수 없어요.");
    expect(screen.queryByLabelText("인증번호 6자리")).toBeNull();
  });
});

describe("2단계 · 인증번호", () => {
  test("틀린 코드 6자리 → 자동 제출 → 남은 시도 4회", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await user.type(await toCodeStep(user), "000000");
    expect(await screen.findByRole("alert")).toHaveTextContent("인증번호가 맞지 않아요. 남은 시도 4회");
    expect(screen.getByLabelText("인증번호 6자리")).toHaveAttribute("aria-invalid", "true");
  });

  test("숫자만 받는다", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    const input = await toCodeStep(user);
    await user.type(input, "12a-3");
    expect(input).toHaveValue("123");
  });

  test("만료되면 1단계로 돌아가 안내 · 이메일은 남아 있다", async () => {
    server.use(http.post(P("/auth/email/verify"), () => errRes(410, "CODE_EXPIRED", "x")));
    const user = userEvent.setup();
    renderRoute("/signup");
    await user.type(await toCodeStep(user), "111111");
    expect(await screen.findByText("인증번호가 만료됐어요. 다시 받아 주세요.")).toBeInTheDocument();
    expect(screen.getByLabelText("이메일")).toHaveValue(NEW_EMAIL);
  });

  test("다시 받기는 60초 뒤에 열리고, 누르면 다시 보낸다", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    renderRoute("/signup");
    await toCodeStep(user);
    expect(screen.getByRole("button", { name: /다시 받기/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /다시 받기/ })).toHaveTextContent("1:00 후");
    await act(async () => void vi.advanceTimersByTime(61_000));
    await user.click(screen.getByRole("button", { name: "다시 받기" }));
    expect(await screen.findByText("인증번호를 다시 보냈어요.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /다시 받기/ })).toBeDisabled();
  });

  test("이메일 다시 입력 → 1단계", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await toCodeStep(user);
    await user.click(screen.getByRole("button", { name: "이메일 다시 입력" }));
    expect(screen.getByLabelText("이메일")).toHaveValue(NEW_EMAIL);
  });
});

describe("3단계 · 정보 입력", () => {
  test("완주: 가입 → 서류 인증(/verify), 입력값이 그대로 저장된다", async () => {
    const user = userEvent.setup();
    const { router } = renderRoute("/signup");
    await toProfileStep(user);
    await fillProfile(user);
    await user.selectOptions(screen.getByLabelText("지금 학년 · 학기 (선택)"), "2-1");
    await user.click(privacyBox());
    await user.click(submitBtn());
    await waitFor(() => expect(router.state.location.pathname).toBe("/verify"));
    expect(db.users.find((u) => u.email === NEW_EMAIL)).toMatchObject({
      dept_id: "mjc-itc", entry_year: 2025, cur_year: 2, cur_semester: 1, consent_ai: false, verification: { status: "none" },
    });
  });

  test("학교가 하나면 고정으로 보여 준다 (지금은 명지전문대학만)", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    const school = screen.getByLabelText("학교");
    expect(school).toHaveValue("명지전문대학");
    expect(school).toHaveAttribute("readonly");
  });

  test("학교가 여럿이면 고르고, 학과는 고른 학교 것만 · 가입에 school_id (C32)", async () => {
    const dept = (dept_id: string, name: string) => ({ dept_id, name, program: "regular", years: 2, has_profile: false, entry_years: [2026], years_by_entry_year: { "2026": 2 } });
    server.use(
      http.post(P("/auth/email/verify"), () =>
        HttpResponse.json({
          verify_token: `mock-verify:signup:${NEW_EMAIL}`, expires_in: 1800,
          schools: [
            { school_id: "mjc", name: "명지전문대학", departments: [dept("mjc-x", "가나학과")], entry_years: [2026] },
            { school_id: "other", name: "다른전문대학", departments: [dept("other-y", "다라학과")], entry_years: [2026] },
          ],
        }),
      ),
    );
    let sent: Record<string, unknown> | null = null;
    server.use(http.post(P("/auth/signup"), async ({ request }) => ((sent = (await request.json()) as Record<string, unknown>), errRes(400, "INVALID_SCHOOL", "x"))));
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    expect(screen.getByLabelText("학과")).toBeDisabled(); // 학교 먼저
    await user.selectOptions(screen.getByLabelText("학교"), "other");
    expect(within(screen.getByLabelText("학과")).getAllByRole("option").map((o) => o.textContent)).toContain("다라학과 · 일반 (2년제)");
    await user.type(screen.getByLabelText("비밀번호"), "abcd1234!");
    await user.type(screen.getByLabelText("비밀번호 확인"), "abcd1234!");
    await user.selectOptions(screen.getByLabelText("학과"), "other-y");
    await user.selectOptions(screen.getByLabelText("입학년도"), "2026");
    await user.click(privacyBox());
    await user.click(submitBtn());
    await waitFor(() => expect(sent).toMatchObject({ school_id: "other", dept_id: "other-y" }));
    expect(await screen.findByText("가입할 수 있는 학교를 다시 골라 주세요.")).toBeInTheDocument();
  });

  test("개인정보 동의 전에는 가입 버튼이 꺼져 있다", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    await fillProfile(user);
    expect(submitBtn()).toBeDisabled();
    await user.click(privacyBox());
    expect(submitBtn()).toBeEnabled();
  });

  test("[필수] 보기 → 팝업 내용 → 동의하고 닫기 = 체크", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    await user.click(screen.getByRole("button", { name: "개인정보 수집 · 이용 동의 보기" }));
    const dlg = within(await screen.findByRole("dialog"));
    expect(dlg.getByText(/학년 · 학기/)).toBeInTheDocument();
    expect(dlg.getByText(/이름 · 학생 인증 서류 사진/)).toBeInTheDocument(); // C34
    expect(dlg.getByText(/가린 서류 사진은 승인 · 반려하면 바로 지워요/)).toBeInTheDocument();
    expect(dlg.getByText(/탈퇴하면 전부 삭제해요/)).toBeInTheDocument();
    await user.click(dlg.getByRole("button", { name: "동의하고 닫기" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(privacyBox()).toBeChecked();
  });

  test("[선택] AI 팝업은 Gemma · 외부로 보내지 않음 · 저장 안 함 → 동의하면 consent_ai 저장", async () => {
    const user = userEvent.setup();
    const { router } = renderRoute("/signup");
    await toProfileStep(user);
    await fillProfile(user);
    await user.click(screen.getByRole("button", { name: "AI 챗봇 답변 동의 보기" }));
    const dlg = within(await screen.findByRole("dialog"));
    // C49 — 답변은 학교가 제공하는 FactChat. 본문은 처리하는 곳 · 보관만, 보내는 내용 · 약관은 「자세히 보기」 안에(jp 11-13)
    expect(dlg.getByText("학교가 제공하는 외부 AI 서비스(FactChat)")).toBeInTheDocument();
    expect(dlg.getByText("우리 서비스는 질문과 답변을 저장하지 않아요.")).toBeInTheDocument();
    expect(dlg.queryByText(/외부 AI 서비스로 보내지 않아요|Gemma/)).toBeNull();
    const more = dlg.getByText("자세히 보기").closest("details")!;
    expect(more).not.toHaveAttribute("open");
    expect(within(more).getByText(/Google의 Gemini 모델로 보내요/)).toBeInTheDocument();
    expect(within(more).getByText(/계정 정보는 보내지 않아요/)).toBeInTheDocument();
    await user.click(dlg.getByRole("button", { name: "동의" }));
    expect(aiBox()).toBeChecked();
    await user.click(privacyBox());
    await user.click(submitBtn());
    await waitFor(() => expect(router.state.location.pathname).toBe("/verify"));
    expect(db.users.find((u) => u.email === NEW_EMAIL)?.consent_ai).toBe(true);
  });

  test("비밀번호 규칙 · 확인 불일치 · 빈 학과는 칸마다 안내하고 보내지 않는다", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    await user.type(screen.getByLabelText("비밀번호"), "abcdefgh");
    await user.type(screen.getByLabelText("비밀번호 확인"), "abcdefgx");
    await user.click(privacyBox());
    await user.click(submitBtn());
    expect(screen.getByLabelText("비밀번호")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("비밀번호가 서로 달라요.")).toBeInTheDocument();
    expect(screen.getByText("학과를 골라 주세요.")).toBeInTheDocument();
    expect(screen.getByText("입학년도를 골라 주세요.")).toBeInTheDocument();
    expect(db.users.some((u) => u.email === NEW_EMAIL)).toBe(false);
  });

  test.each(["abcdefg1", "abcdef1-", "abcd1! x"])("C30 규칙 밖 비밀번호 %s → 칸 안내 · 보내지 않는다", async (pw) => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    await fillProfile(user, { password: pw });
    await user.click(privacyBox());
    await user.click(submitBtn());
    expect(screen.getByLabelText("비밀번호")).toHaveAttribute("aria-invalid", "true");
    expect(db.users.some((u) => u.email === NEW_EMAIL)).toBe(false);
  });

  test("학과마다 입학년도 · 학년 · 학기 선택지가 달라진다 (전공심화 1년제 → 1학년만)", async () => {
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    const dept = screen.getByLabelText("학과");
    expect(within(dept).getByRole("group", { name: "일반" })).toBeInTheDocument();
    expect(within(dept).getByRole("option", { name: "정보통신공학과 · 전공심화 (1년제)" })).toBeInTheDocument();
    expect(screen.getByLabelText("입학년도")).toBeDisabled();
    await user.selectOptions(dept, "mjc-adv-itc");
    expect(within(screen.getByLabelText("입학년도")).getAllByRole("option").map((o) => o.textContent)).toContain("2026학번");
    const term = screen.getByLabelText("지금 학년 · 학기 (선택)");
    expect(term).toBeDisabled(); // 학년 수는 입학년도 교육과정마다 달라서(C31) 입학년도를 먼저
    await user.selectOptions(screen.getByLabelText("입학년도"), "2026");
    expect(within(term).getAllByRole("option").map((o) => o.textContent)).toEqual(["선택 안 함", "1학년 1학기", "1학년 2학기"]);
  });

  test("학년 선택지는 입학년도 교육과정 기준 — 학제가 바뀐 학과는 옛 교육과정만 3학년까지, 범위를 넘으면 초기화 (C31)", async () => {
    const drone = {
      dept_id: "mjc-drone", name: "드론정보공학과", program: "regular", years: 2, has_profile: false,
      entry_years: [2024, 2025, 2026], years_by_entry_year: { "2024": 3, "2025": 2, "2026": 2 },
    };
    server.use(
      http.post(P("/auth/email/verify"), () =>
        HttpResponse.json({ verify_token: `mock-verify:signup:${NEW_EMAIL}`, expires_in: 1800, schools: [{ school_id: "mjc", name: "명지전문대학", departments: [drone], entry_years: [2024, 2025, 2026] }] }),
      ),
    );
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    await user.selectOptions(screen.getByLabelText("학과"), "mjc-drone");
    await user.selectOptions(screen.getByLabelText("입학년도"), "2024");
    const term = screen.getByLabelText("지금 학년 · 학기 (선택)");
    const labels = () => within(term).getAllByRole("option").map((o) => o.textContent);
    expect(labels()).toContain("3학년 2학기");
    await user.selectOptions(term, "3-1");
    await user.selectOptions(screen.getByLabelText("입학년도"), "2026");
    expect(term).toHaveValue("");
    expect(labels().at(-1)).toBe("2학년 2학기");
  });

  test("인증 시간이 지났으면 1단계로 돌아가 안내", async () => {
    server.use(http.post(P("/auth/signup"), () => errRes(401, "VERIFY_TOKEN_INVALID", "x")));
    const user = userEvent.setup();
    renderRoute("/signup");
    await toProfileStep(user);
    await fillProfile(user);
    await user.click(privacyBox());
    await user.click(submitBtn());
    expect(await screen.findByText("인증 시간이 지났어요. 처음부터 다시 해 주세요.")).toBeInTheDocument();
    expect(screen.getByLabelText("이메일")).toBeInTheDocument();
  });
});
