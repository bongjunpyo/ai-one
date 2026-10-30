import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { server } from "@/mocks/server";
import { db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 11a~11c — 마이페이지 "포트폴리오 PDF 저장". 목 백엔드(POST /me/portfolio.pdf)에 실제로 요청하고, 내려받기는 a.click을 지켜본다.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  resetMockDb();
  session.set(1);
  // jsdom에는 없는 함수라 이 파일에서만 채운다
  URL.createObjectURL = vi.fn(() => "blob:mock-pdf");
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => {
  server.resetHandlers();
  vi.restoreAllMocks();
});
afterAll(() => server.close());

const P = (p: string) => `*/api/v1${p}`;
/** 보낸 본문을 적어 두고 응답은 목 핸들러가 한다 */
function recordBody() {
  const bodies: Record<string, unknown>[] = [];
  server.use(
    http.post(P("/me/portfolio.pdf"), async ({ request }) => {
      bodies.push((await request.clone().json()) as Record<string, unknown>);
    }),
  );
  return bodies;
}
const open = async () => {
  const user = userEvent.setup();
  const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
  renderRoute("/me", { me: meOf(db.users[0]) });
  await user.click(await screen.findByRole("button", { name: "포트폴리오 PDF 저장" }));
  const dialog = within(screen.getByRole("dialog", { name: "포트폴리오 PDF 저장" }));
  return { user, click, dialog };
};
const save = (d: ReturnType<typeof within>) => d.getByRole("button", { name: "PDF 저장" });

describe("포트폴리오 PDF 저장 (11a~11c)", () => {
  test("기본 — 이름은 내 이름, 넣을 내용 5개 모두 체크 · 서버에 저장 안 한다는 안내", async () => {
    const { dialog } = await open();
    expect(dialog.getByLabelText("PDF에 넣을 이름")).toHaveValue("홍길동");
    expect(dialog.getByText("PDF에만 들어가고 서버에는 저장하지 않아요.")).toBeInTheDocument();
    const boxes = dialog.getAllByRole("checkbox");
    expect(boxes.map((b) => b.closest("label")?.querySelector("span > span")?.textContent)).toEqual(["기본 정보", "이수 과목 · 졸업요건", "취득 자격증", "활동", "남은 학기 로드맵"]);
    expect(boxes.every((b) => (b as HTMLInputElement).checked)).toBe(true);
    expect(save(dialog)).toBeEnabled();
  });

  test("저장 → 고른 내용 · 이름을 보내고 PDF를 내려받은 뒤 창을 닫는다", async () => {
    const bodies = recordBody();
    const { user, click, dialog } = await open();
    await user.clear(dialog.getByLabelText("PDF에 넣을 이름"));
    await user.type(dialog.getByLabelText("PDF에 넣을 이름"), "  홍길동 (정보통신)  ");
    await user.click(dialog.getByRole("checkbox", { name: /활동/ }));
    await user.click(save(dialog));
    await waitFor(() => expect(click).toHaveBeenCalledTimes(1));
    expect(bodies).toEqual([{ sections: ["profile", "courses", "certs", "roadmap"], display_name: "홍길동 (정보통신)" }]);
    const a = click.mock.contexts[0] as HTMLAnchorElement;
    expect(a.download).toMatch(/^AION-포트폴리오-\d{4}-\d{2}-\d{2}\.pdf$/);
    // fetch가 주는 Blob은 Node 판마다 클래스가 달라(jsdom Blob과 다름) instanceof 대신 크기로 본다
    expect(URL.createObjectURL).toHaveBeenCalledWith(expect.objectContaining({ size: expect.any(Number) }));
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:mock-pdf");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  test("이름을 비우면 display_name 없이 보낸다 · 이름은 40자까지", async () => {
    const bodies = recordBody();
    const { user, click, dialog } = await open();
    const name = dialog.getByLabelText("PDF에 넣을 이름");
    expect(name).toHaveAttribute("maxlength", "40");
    await user.clear(name);
    expect(dialog.getByText("0 / 40")).toBeInTheDocument();
    await user.click(save(dialog));
    await waitFor(() => expect(click).toHaveBeenCalled());
    expect(bodies[0]).toEqual({ sections: ["profile", "courses", "certs", "activities", "roadmap"] });
  });

  test("넣을 내용을 모두 빼면 저장할 수 없다", async () => {
    const { user, dialog } = await open();
    for (const box of dialog.getAllByRole("checkbox")) await user.click(box);
    expect(dialog.getByText("넣을 내용을 하나 이상 골라 주세요.")).toBeInTheDocument();
    expect(save(dialog)).toBeDisabled();
  });

  test("만드는 중 (11b) — 안내 · 입력과 취소 잠금 · 닫히지 않음", async () => {
    let finish!: () => void;
    server.use(http.post(P("/me/portfolio.pdf"), () => new Promise<Response>((r) => (finish = () => r(new HttpResponse("%PDF", { headers: { "Content-Type": "application/pdf" } }))))));
    const { user, click, dialog } = await open();
    await user.click(save(dialog));
    expect(await dialog.findByRole("status")).toHaveTextContent("만드는 중이에요 (10초 정도)");
    expect(dialog.getByRole("button", { name: /만드는 중/ })).toBeDisabled();
    expect(dialog.getByRole("button", { name: "취소" })).toBeDisabled();
    expect(dialog.getByLabelText("PDF에 넣을 이름")).toBeDisabled();
    expect(dialog.getByRole("checkbox", { name: /기본 정보/ })).toBeDisabled();
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    finish();
    await waitFor(() => expect(click).toHaveBeenCalled());
  });

  test("서버 오류 (11c) — '지금은 만들 수 없어요' · 다시 시도하면 된다", async () => {
    server.use(http.post(P("/me/portfolio.pdf"), () => HttpResponse.json({ error: { code: "INTERNAL", message: "x" } }, { status: 500 }), { once: true }));
    const { user, click, dialog } = await open();
    await user.click(save(dialog));
    expect(await dialog.findByRole("alert")).toHaveTextContent("지금은 만들 수 없어요. 잠시 후 다시 시도해 주세요.");
    expect(click).not.toHaveBeenCalled();
    await user.click(dialog.getByRole("button", { name: "다시 시도" }));
    await waitFor(() => expect(click).toHaveBeenCalledTimes(1));
  });
});
