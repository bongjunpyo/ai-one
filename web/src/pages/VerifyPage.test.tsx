import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import type { Me, MyVerification } from "@/api/types";
import { db, meOf, NO_VERIFICATION, resetMockDb } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 10a~10d. 제출은 multipart라 fetch를 바꿔 끼워 보낸 FormData를 직접 본다.
resetMockDb();
const base = meOf(db.users[0]);
const meWith = (verification: MyVerification, name: string | null = null): Me => ({ ...base, name, verification });
const NONE = meWith(NO_VERIFICATION);
const PENDING: MyVerification = { status: "pending", doc_type: "student_card", submitted_at: "2026-10-27T14:20:00+09:00", decided_at: null, reject_reason: null };
const REJECTED: MyVerification = { status: "rejected", doc_type: "student_card", submitted_at: "2026-10-27T14:20:00+09:00", decided_at: "2026-10-27T16:05:00+09:00", reject_reason: "사진이 흐려서 학교 이름을 읽을 수 없어요." };
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const img = (name = "card.jpg", type = "image/jpeg", size = 2048) => new File([new Uint8Array(size)], name, { type });

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

const submit = () => screen.getByRole("button", { name: /제출하기/ });

describe("서류를 아직 안 냄 (10a)", () => {
  test("서류 종류 · 이름 · 학교 이름(가입 때 고른 학교) · 서류 사진 — 이름과 사진이 있어야 제출", async () => {
    const user = userEvent.setup();
    renderRoute("/verify", { me: NONE });
    expect(await screen.findByRole("heading", { name: "다니는 학교를 서류로 확인해요" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "학생증" })).toBeChecked();
    expect(screen.getByLabelText("학교 이름")).toHaveValue("명지전문대학");
    expect(screen.getByLabelText("학교 이름")).toHaveAttribute("readonly");
    expect(screen.getByText(/원본 사진과 사진에서 읽은 글자는 저장하지 않아요/)).toBeInTheDocument();
    expect(submit()).toBeDisabled();
    await user.type(screen.getByLabelText("이름"), "홍길동");
    expect(submit()).toBeDisabled();
    await user.upload(screen.getByLabelText("서류 사진"), img("학생증_앞면.jpg"));
    expect(screen.getByText("학생증_앞면.jpg")).toBeInTheDocument();
    expect(submit()).toBeEnabled();
  });

  test("제출 → multipart(doc_type · name · file) → 인증 대기 화면", async () => {
    fetchMock.mockResolvedValueOnce(json(201, PENDING));
    const user = userEvent.setup();
    renderRoute("/verify", { me: NONE });
    await user.click(await screen.findByRole("radio", { name: "재학증명서" }));
    await user.type(screen.getByLabelText("이름"), " 홍길동 ");
    const file = img("cert.png", "image/png");
    await user.upload(screen.getByLabelText("서류 사진"), file);
    await user.click(submit());
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(/\/api\/v1\/me\/verification$/);
    expect(init.method).toBe("POST");
    const fd = init.body as FormData;
    expect(fd.get("doc_type")).toBe("enrollment_cert");
    expect(fd.get("name")).toBe("홍길동");
    expect((fd.get("file") as File).name).toBe("cert.png");
    expect(init.headers).toBeUndefined(); // 브라우저가 multipart 경계를 붙이게 Content-Type을 직접 넣지 않는다
    expect(await screen.findByRole("heading", { name: "서류를 확인하고 있어요" })).toBeInTheDocument();
  });

  test("10MB 넘는 사진 · JPEG · PNG 아닌 파일은 보내지 않고 안내", async () => {
    const user = userEvent.setup({ applyAccept: false });
    renderRoute("/verify", { me: NONE });
    await user.type(await screen.findByLabelText("이름"), "홍길동");
    await user.upload(screen.getByLabelText("서류 사진"), img("big.jpg", "image/jpeg", 10 * 1024 * 1024 + 1));
    expect(screen.getByText("10MB 이하 사진만 낼 수 있어요.")).toBeInTheDocument();
    expect(submit()).toBeDisabled();
    await user.upload(screen.getByLabelText("서류 사진"), img("card.gif", "image/gif"));
    expect(screen.getByText("JPEG · PNG 사진만 낼 수 있어요.")).toBeInTheDocument();
    expect(submit()).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  test("학생증에서 얼굴을 못 찾으면(400 DOC_FACE_NOT_FOUND) 다시 찍기 안내", async () => {
    fetchMock.mockResolvedValueOnce(json(400, { error: { code: "DOC_FACE_NOT_FOUND", message: "x" } }));
    const user = userEvent.setup();
    renderRoute("/verify", { me: NONE });
    await user.type(await screen.findByLabelText("이름"), "홍길동");
    await user.upload(screen.getByLabelText("서류 사진"), img());
    await user.click(submit());
    expect(await screen.findByText(/얼굴 사진을 찾지 못했어요/)).toBeInTheDocument();
    expect(screen.getByLabelText("서류 사진")).toHaveAttribute("aria-invalid", "true");
  });

  test("하루 5번을 넘기면(429 VERIFY_LIMIT) 남은 시간 안내", async () => {
    fetchMock.mockResolvedValueOnce(json(429, { error: { code: "VERIFY_LIMIT", message: "x", details: { retry_after: 3600 } } }));
    const user = userEvent.setup();
    renderRoute("/verify", { me: NONE });
    await user.type(await screen.findByLabelText("이름"), "홍길동");
    await user.upload(screen.getByLabelText("서류 사진"), img());
    await user.click(submit());
    expect(await screen.findByRole("alert")).toHaveTextContent("오늘은 더 낼 수 없어요. 1시간 0분 뒤에 다시 낼 수 있어요.");
  });
});

describe("승인 대기 (10c · C40)", () => {
  test("낸 서류 · 학교 · 낸 날짜 · 승인 뒤부터 쓸 수 있다는 안내 · 로드맵으로 가는 길 없음", async () => {
    renderRoute("/verify", { me: meWith(PENDING) });
    expect(await screen.findByRole("heading", { name: "서류를 확인하고 있어요" })).toBeInTheDocument();
    expect(screen.getByText("승인 대기")).toBeInTheDocument();
    expect(screen.getByText(/승인된 뒤부터 로드맵 · 자격증 · 캘린더를 쓸 수 있어요/)).toBeInTheDocument();
    const dl = within(screen.getByRole("list", { name: "낸 서류" }));
    expect(dl.getByText("학생증")).toBeInTheDocument();
    expect(dl.getByText("명지전문대학")).toBeInTheDocument();
    expect(dl.getByText(/10월 27일/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /로드맵/ })).toBeNull();
    expect(screen.getByRole("button", { name: "승인됐는지 다시 보기" })).toBeInTheDocument();
    expect(screen.queryByLabelText("서류 사진")).toBeNull();
  });
});

describe("반려 (10d)", () => {
  test("사유를 보여 주고 다시 낼 수 있다", async () => {
    renderRoute("/verify", { me: meWith(REJECTED) });
    expect(await screen.findByRole("heading", { name: "서류를 다시 내 주세요" })).toBeInTheDocument();
    expect(screen.getByText("사유: 사진이 흐려서 학교 이름을 읽을 수 없어요.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "다시 제출하기" })).toBeDisabled();
    expect(screen.getByLabelText("서류 사진")).toBeInTheDocument();
    expect(screen.queryByText(/그동안에도/)).toBeNull();
  });
});

describe("승인 전 탈퇴 (FE-14 ②)", () => {
  const openWithdraw = async (user: ReturnType<typeof userEvent.setup>) => {
    await user.click(await screen.findByRole("button", { name: "탈퇴하기" }));
    return within(screen.getByRole("dialog", { name: "탈퇴" }));
  };

  test("서류를 내기 전 · 승인 대기 · 반려 화면 모두 아래에 탈퇴하기가 있다", async () => {
    for (const me of [NONE, meWith(PENDING), meWith(REJECTED)]) {
      const { unmount } = renderRoute("/verify", { me });
      expect(await screen.findByRole("button", { name: "탈퇴하기" })).toBeInTheDocument();
      unmount();
    }
  });

  test("비밀번호 확인 → 한 번 더 확인 → DELETE /me {password} → 소개 화면", async () => {
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }));
    const user = userEvent.setup();
    const { router } = renderRoute("/verify", { me: meWith(PENDING) });
    const dialog = await openWithdraw(user);
    expect(dialog.getByText(/낸 서류 사진도 함께 지워요/)).toBeInTheDocument();
    await user.click(dialog.getByRole("button", { name: "탈퇴하기" }));
    expect(dialog.getByText("비밀번호를 입력해 주세요.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    await user.type(dialog.getByLabelText("비밀번호 확인"), "aion1234");
    await user.click(dialog.getByRole("button", { name: "탈퇴하기" }));
    expect(fetchMock).not.toHaveBeenCalled(); // 아직 2단계 확인 전
    await user.click(dialog.getByRole("button", { name: "네, 탈퇴할게요" }));
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(/\/api\/v1\/me$/);
    expect(init.method).toBe("DELETE");
    expect(JSON.parse(init.body)).toEqual({ password: "aion1234" });
    await waitFor(() => expect(router.state.location.pathname).toBe("/"));
  });

  test("비밀번호가 틀리면(401 INVALID_CREDENTIALS) 창 안에 안내하고 그대로 둔다", async () => {
    fetchMock.mockResolvedValueOnce(json(401, { error: { code: "INVALID_CREDENTIALS", message: "x" } }));
    const user = userEvent.setup();
    const { router } = renderRoute("/verify", { me: NONE });
    const dialog = await openWithdraw(user);
    await user.type(dialog.getByLabelText("비밀번호 확인"), "wrong-pw");
    await user.click(dialog.getByRole("button", { name: "탈퇴하기" }));
    await user.click(dialog.getByRole("button", { name: "네, 탈퇴할게요" }));
    expect(await dialog.findByText("비밀번호가 맞지 않아요.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1); // 비밀번호 틀림은 세션 갱신 · 재시도하지 않는다
    expect(router.state.location.pathname).toBe("/verify");
  });
});

describe("인증 완료 · 관리자", () => {
  test("/verify로 오면 로드맵으로", async () => {
    const { router } = renderRoute("/verify", { me: base });
    await waitFor(() => expect(router.state.location.pathname).toBe("/roadmap"));
  });
  test("관리자는 학생 인증이 없으니(none) /verify로 와도 로드맵으로 (C41)", async () => {
    const { router } = renderRoute("/verify", { me: { ...NONE, is_admin: true } });
    await waitFor(() => expect(router.state.location.pathname).toBe("/roadmap"));
  });
});
