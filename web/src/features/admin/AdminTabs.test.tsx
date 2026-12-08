import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { server } from "@/mocks/server";
import { ADMIN, db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// FE-14 마이페이지 관리자 탭 (C41 · 시안 a1~a5). 목 서버에 관리자로 로그인한 상태에서 실제 요청을 주고받는다.
beforeAll(() => server.listen({ onUnhandledRequest: "bypass" }));
afterAll(() => server.close());
beforeEach(() => resetMockDb());

const admin = () => db.users.find((u) => u.email === ADMIN.email)!;
const asAdmin = (path: string) => {
  session.set(admin().user_id);
  return renderRoute(path, { me: meOf(admin()) });
};

describe("마이페이지 — 관리자", () => {
  test("탭은 설정 · 학교 인증 승인(대기 건수) · 회원 탈퇴 처리, 내 진행 · PDF · 탈퇴 카드는 없다", async () => {
    asAdmin("/me");
    const tabs = within(await screen.findByRole("tablist", { name: "마이페이지" }));
    await waitFor(() => expect(tabs.getByRole("tab", { name: /학교 인증 승인/ })).toHaveTextContent("3"));
    expect(tabs.getAllByRole("tab").map((t) => t.textContent?.replace(/\d+$/, ""))).toEqual(["설정", "학교 인증 승인", "회원 탈퇴 처리"]);
    expect(screen.getByText("관리자", { selector: "span" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /포트폴리오/ })).toBeNull();
    expect(screen.getByLabelText("권한")).toHaveValue("관리자");
    expect(screen.queryByRole("button", { name: "탈퇴하기" })).toBeNull();
    expect(screen.getByText(/관리자 계정에는 탈퇴가 없어요/)).toBeInTheDocument();
  });

  test("학생은 그대로 설정 · 내 진행", async () => {
    session.set(1);
    renderRoute("/me", { me: meOf(db.users[0]) });
    const tabs = within(await screen.findByRole("tablist", { name: "마이페이지" }));
    expect(tabs.getAllByRole("tab").map((t) => t.textContent)).toEqual(["설정", "내 진행"]);
  });
});

describe("학교 인증 승인 탭", () => {
  test("대기 요청은 먼저 낸 것부터, 고른 요청의 가린 사진 · 일치 여부 · 정보", async () => {
    asAdmin("/me?tab=approvals");
    const list = within(await screen.findByRole("list", { name: "인증 요청" }));
    expect(list.getAllByRole("button").map((b) => b.querySelector("b")?.textContent)).toEqual(["이서준", "김하늘", "박지우"]);
    const detail = within(screen.getByRole("complementary", { name: /이서준/ }));
    expect(detail.getByRole("img", { name: "이서준의 가린 서류 사진" })).toHaveAttribute("src", expect.stringContaining("/admin/verifications/2/image"));
    expect(detail.getByText("학교 불일치")).toBeInTheDocument();
    expect(detail.getByText("이름 일치")).toBeInTheDocument();
    expect(detail.getByText("s1@example.com")).toBeInTheDocument();
  });

  test("승인 → 목록에서 빠지고 학생은 승인 · 이름이 남는다", async () => {
    const user = userEvent.setup();
    asAdmin("/me?tab=approvals");
    await screen.findByRole("list", { name: "인증 요청" });
    await user.click(within(screen.getByRole("complementary", { name: /이서준/ })).getByRole("button", { name: "승인" }));
    expect(await screen.findByRole("status")).toHaveTextContent("이서준 학생을 승인했어요");
    await waitFor(() => expect(within(screen.getByRole("list", { name: "인증 요청" })).getAllByRole("button")).toHaveLength(2));
    const s1 = db.users.find((u) => u.email === "s1@example.com")!;
    expect(s1.verification.status).toBe("approved");
    expect(s1.name).toBe("이서준");
  });

  test("반려는 사유가 있어야 — 자주 쓰는 사유 칩으로 채우고 반려하면 학생에게 그 사유", async () => {
    const user = userEvent.setup();
    asAdmin("/me?tab=approvals");
    const list = within(await screen.findByRole("list", { name: "인증 요청" }));
    await user.click(list.getByRole("button", { name: /김하늘/ }));
    await user.click(within(screen.getByRole("complementary", { name: /김하늘/ })).getByRole("button", { name: "반려" }));
    expect(screen.getByRole("button", { name: "반려하기" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "학교 이름이 안 보여요" }));
    expect(screen.getByLabelText("반려 사유")).toHaveValue("학교 이름이 보이지 않아요. 서류 전체가 나오게 다시 찍어 주세요.");
    await user.click(screen.getByRole("button", { name: "반려하기" }));
    expect(await screen.findByRole("status")).toHaveTextContent("김하늘 학생을 반려했어요");
    const s2 = db.users.find((u) => u.email === "s2@example.com")!;
    expect(s2.verification).toMatchObject({ status: "rejected", reject_reason: "학교 이름이 보이지 않아요. 서류 전체가 나오게 다시 찍어 주세요." });
  });

  test("반려 목록 — 사유 · 처리 시각, 사진은 지워져 없고 버튼도 없다", async () => {
    const user = userEvent.setup();
    asAdmin("/me?tab=approvals");
    await screen.findByRole("list", { name: "인증 요청" });
    await user.click(within(screen.getByRole("group", { name: "요청 상태" })).getByRole("button", { name: "반려" }));
    const detail = within(await screen.findByRole("complementary", { name: /최유나/ }));
    expect(detail.getByText("학교 이름이 보이지 않아요. 서류 전체가 나오게 다시 찍어 주세요.")).toBeInTheDocument();
    expect(detail.getByText("승인 · 반려해서 사진을 지웠어요.")).toBeInTheDocument();
    expect(detail.queryByRole("button", { name: "승인" })).toBeNull();
  });
});

describe("회원 탈퇴 처리 탭", () => {
  test("회원 목록(최근 가입부터) · 관리자 줄은 탈퇴 불가 · 이메일로 찾기", async () => {
    const user = userEvent.setup();
    asAdmin("/me?tab=members");
    const table = await screen.findByRole("table");
    await waitFor(() => expect(within(table).getAllByRole("row")).toHaveLength(1 + db.users.length));
    const adminRow = within(table).getByRole("row", { name: new RegExp(ADMIN.email) });
    expect(within(adminRow).getByText("탈퇴 불가")).toBeInTheDocument();
    expect(within(adminRow).queryByRole("button")).toBeNull();
    await user.type(screen.getByLabelText("이메일로 찾기"), "S2@");
    await waitFor(() => expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(2));
    expect(screen.getByText("s2@example.com")).toBeInTheDocument();
  });

  test("탈퇴시키기 — 이메일을 그대로 입력해야 눌리고, 처리하면 회원이 지워진다", async () => {
    const user = userEvent.setup();
    asAdmin("/me?tab=members");
    await user.click(await screen.findByRole("button", { name: "s3@example.com 탈퇴시키기" }));
    const dialog = within(screen.getByRole("dialog", { name: "이 회원을 탈퇴시킬까요?" }));
    const go = dialog.getByRole("button", { name: "탈퇴시키기" });
    expect(go).toBeDisabled();
    await user.type(dialog.getByLabelText("확인하려면 이메일을 그대로 입력하세요"), "s3@example.co");
    expect(go).toBeDisabled();
    await user.type(dialog.getByLabelText("확인하려면 이메일을 그대로 입력하세요"), "m");
    expect(go).toBeEnabled();
    await user.click(go);
    expect(await screen.findByRole("status")).toHaveTextContent("s3@example.com 회원을 탈퇴 처리했어요.");
    expect(db.users.some((u) => u.email === "s3@example.com")).toBe(false);
    expect(db.verifications.some((v) => v.claimed_name === "박지우")).toBe(false);
  });
});
