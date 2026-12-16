import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http } from "msw";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { server } from "@/mocks/server";
import { db, DEMO, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 08a — 마이페이지 설정. 시연 계정(정보통신 2026 · 2학년 1학기 · 시스템응용SW개발엔지니어 · 인증 완료)으로 목 백엔드에 실제로 요청한다.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  resetMockDb();
  session.set(1);
});
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

const P = (p: string) => `*/api/v1${p}`;
/** PATCH /me 본문을 적어 두고 응답은 원래 목 핸들러가 한다 */
function recordPatch() {
  const bodies: Record<string, unknown>[] = [];
  server.use(
    http.patch(P("/me"), async ({ request }) => {
      bodies.push((await request.clone().json()) as Record<string, unknown>);
    }),
  );
  return bodies;
}
const open = async () => {
  const user = userEvent.setup();
  const view = renderRoute("/me", { me: meOf(db.users[0]) });
  await screen.findByRole("heading", { name: "학업 정보" });
  await waitFor(() => expect(screen.getByLabelText("직무")).toHaveValue("시스템응용SW개발엔지니어")); // 직무 목록이 오면
  return { user, ...view };
};

describe("마이페이지 · 설정 (08a)", () => {
  test("제목 줄 · 학교 인증 완료 · 내 계정(이메일 · 학교는 읽기 전용)", async () => {
    await open();
    expect(screen.getByRole("heading", { level: 1, name: /마이페이지/ })).toBeInTheDocument();
    expect(screen.getByText("학교 인증 완료")).toBeInTheDocument();
    expect(screen.getByText(/홍길동 님 · hong@mjc\.ac\.kr · 명지전문대학 · 정보통신공학과 2026학번/)).toBeInTheDocument();
    expect(screen.getByLabelText("이메일")).toHaveValue(DEMO.email);
    expect(screen.getByLabelText("이메일")).toHaveAttribute("readonly");
    expect(screen.getByLabelText("학교")).toHaveValue("명지전문대학");
  });

  test("학업 정보: 처음엔 저장이 꺼져 있고, 바꾼 필드만 보낸다", async () => {
    const bodies = recordPatch();
    const { user } = await open();
    expect(screen.getByRole("button", { name: "저장" })).toBeDisabled();
    await user.selectOptions(screen.getByLabelText("지금 학년 · 학기"), "3-1");
    await user.click(screen.getByRole("button", { name: "저장" }));
    expect(await screen.findByText("저장했어요.")).toBeInTheDocument();
    expect(bodies).toEqual([{ cur_year: 3, cur_semester: 1 }]);
    expect(db.users[0]).toMatchObject({ cur_year: 3, cur_semester: 1 });
    expect(screen.getByRole("button", { name: "저장" })).toBeDisabled();
  });

  test("학과를 바꾸면 직무가 비워지고 target_job: null도 같이 보낸다", async () => {
    const bodies = recordPatch();
    const { user } = await open();
    expect(screen.getByText(/학과를 바꾸면 그 학과에 없는 직무는 초기화돼요/)).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("학과"), "mjc-electrical");
    expect(screen.getByLabelText("직무")).toHaveValue("");
    await user.click(screen.getByRole("button", { name: "저장" }));
    await screen.findByText("저장했어요.");
    expect(bodies).toEqual([{ dept_id: "mjc-electrical", target_job: null }]);
    expect(db.users[0]).toMatchObject({ dept_id: "mjc-electrical", target_job: null });
  });

  test("전공심화(1년)로 바꾸면 2학년은 범위 밖 — 학년을 비워서 같이 보낸다 (C31)", async () => {
    const bodies = recordPatch();
    const { user } = await open();
    await user.selectOptions(screen.getByLabelText("학과"), "mjc-adv-itc");
    expect(screen.getByLabelText("지금 학년 · 학기")).toHaveValue("");
    await user.click(screen.getByRole("button", { name: "저장" }));
    await screen.findByText("저장했어요.");
    expect(bodies[0]).toMatchObject({ dept_id: "mjc-adv-itc", cur_year: null, cur_semester: null, target_job: null });
  });

  test("AI 챗봇 답변 동의: 보기 → 팝업, 토글하면 바로 저장", async () => {
    const bodies = recordPatch();
    const { user } = await open();
    await user.click(screen.getByRole("button", { name: "AI 챗봇 답변 동의 보기" }));
    expect(within(await screen.findByRole("dialog")).getByText("학교가 제공하는 외부 AI 서비스(FactChat)")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "닫기" }));
    const sw = screen.getByRole("switch", { name: "AI 챗봇 답변 동의" });
    expect(sw).toHaveAttribute("aria-checked", "false");
    await user.click(sw);
    await waitFor(() => expect(sw).toHaveAttribute("aria-checked", "true"));
    expect(bodies).toEqual([{ consent_ai: true }]);
  });

  test("비밀번호 변경: 현재 비밀번호가 틀리면 안내(로그인은 그대로) · 규칙 밖이면 칸 안내 · 성공하면 칸을 비운다", async () => {
    const { user, router } = await open();
    await user.type(screen.getByLabelText("현재 비밀번호"), "wrong1234!");
    await user.type(screen.getByLabelText("새 비밀번호"), "newpass1!");
    await user.type(screen.getByLabelText("새 비밀번호 확인"), "newpass1!");
    await user.click(screen.getByRole("button", { name: "비밀번호 바꾸기" }));
    expect(await screen.findByText("현재 비밀번호가 맞지 않아요.")).toBeInTheDocument();
    expect(router.state.location.pathname).toBe("/me");

    await user.clear(screen.getByLabelText("현재 비밀번호"));
    await user.type(screen.getByLabelText("현재 비밀번호"), DEMO.password);
    await user.clear(screen.getByLabelText("새 비밀번호"));
    await user.type(screen.getByLabelText("새 비밀번호"), "abcdefg1");
    await user.click(screen.getByRole("button", { name: "비밀번호 바꾸기" }));
    expect(screen.getByLabelText("새 비밀번호")).toHaveAttribute("aria-invalid", "true");

    await user.clear(screen.getByLabelText("새 비밀번호"));
    await user.type(screen.getByLabelText("새 비밀번호"), "newpass1!");
    await user.click(screen.getByRole("button", { name: "비밀번호 바꾸기" }));
    expect(await screen.findByText(/비밀번호를 바꿨어요/)).toBeInTheDocument();
    expect(db.users[0].password).toBe("newpass1!");
    expect(screen.getByLabelText("현재 비밀번호")).toHaveValue("");
  });

  test("탈퇴: 비밀번호 → 한 번 더 확인 → 삭제되고 소개 페이지로 · 틀린 비밀번호는 안내", async () => {
    const { user, router } = await open();
    const box = within(screen.getByRole("region", { name: "탈퇴" }));
    await user.type(box.getByLabelText("비밀번호 확인"), "wrong1234!");
    await user.click(box.getByRole("button", { name: "탈퇴하기" }));
    expect(box.getByText(/되돌릴 수 없어요/)).toBeInTheDocument();
    await user.click(box.getByRole("button", { name: "네, 탈퇴할게요" }));
    expect(await box.findByText("비밀번호가 맞지 않아요.")).toBeInTheDocument();

    await user.clear(box.getByLabelText("비밀번호 확인"));
    await user.type(box.getByLabelText("비밀번호 확인"), DEMO.password);
    await user.click(box.getByRole("button", { name: "탈퇴하기" }));
    await user.click(box.getByRole("button", { name: "네, 탈퇴할게요" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/"));
    expect(db.users.some((u) => u.email === DEMO.email)).toBe(false);
  });
});
