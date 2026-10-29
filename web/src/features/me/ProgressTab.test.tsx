import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { server } from "@/mocks/server";
import { db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 08b — 마이페이지 '내 진행'. 시연 계정(정보통신공학과 2026 · 1학년 9과목 이수 · 프로그래밍기능사 취득)으로 목 백엔드에 실제로 요청한다.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 9, 29, 12));
  resetMockDb();
  session.set(1);
});
afterEach(() => {
  server.resetHandlers();
  vi.restoreAllMocks();
  vi.useRealTimers();
});
afterAll(() => server.close());

const open = async (path = "/me?tab=progress") => {
  const user = userEvent.setup();
  const view = renderRoute(path, { me: meOf(db.users[0]) });
  await screen.findByRole("list", { name: "졸업요건 항목" });
  await screen.findByRole("group", { name: "1-1 과목" });
  return { user, ...view };
};
const grad = () => within(screen.getByRole("list", { name: "졸업요건 항목" }));
const certList = () => within(screen.getByRole("list", { name: "취득 자격증 목록" }));
const course = (name: string) => screen.getByRole("checkbox", { name: new RegExp(`^${name}`) });

describe("졸업요건 진행률", () => {
  test("판정 항목은 수 · 남은 양, 채울 수 없는 교양필수는 안내, 총 졸업학점은 '안내만'", async () => {
    await open();
    expect(grad().getByText("전공 학점").closest("li")).toHaveTextContent("27 / 6639학점 남음");
    expect(grad().getByText(/지정 교양필수/).closest("li")).toHaveTextContent("교과과정표 자료에 교양 과목이 없어 아직 체크할 수 없어요.");
    expect(grad().getByText("이수 학기").closest("li")).toHaveTextContent("2 / 64학기 남음");
    expect(screen.getByText("총 졸업학점").closest("p")).toHaveTextContent(/^안내만총 졸업학점 — 110학점/);
    expect(screen.getByText(/학교 공식 졸업사정이 아니에요/)).toHaveTextContent("확인 2026-10-05");
  });
});

describe("이수 체크", () => {
  test("체크하고 저장하면 PUT 전체 목록 · 진행률이 다시 계산된다", async () => {
    const bodies: { items: { course_id: string; status: string }[] }[] = [];
    server.events.on("request:start", async ({ request }) => {
      if (request.method === "PUT" && request.url.endsWith("/me/courses")) bodies.push(await request.clone().json());
    });
    const { user } = await open();
    expect(screen.getByRole("button", { name: "저장" })).toBeDisabled();
    await user.click(course("운영체제"));
    expect(screen.getByText("바뀐 과목 1개")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(screen.getByText("저장했어요")).toBeInTheDocument());
    expect(bodies[0].items).toHaveLength(10);
    expect(bodies[0].items).toContainEqual({ course_id: "mjc-itc-운영체제", status: "completed" });
    await waitFor(() => expect(grad().getByText("전공 학점").closest("li")).toHaveTextContent("30 / 66"));
    expect(grad().getByText("이수 학기").closest("li")).toHaveTextContent("3 / 6");
    expect(db.users[0].completed).toContain("mjc-itc-운영체제");
    server.events.removeAllListeners();
  });

  test("이 학기 전체 · 바뀜 표시 · 되돌리기, 지금 학기에는 '이번 학기'", async () => {
    const { user } = await open();
    const t21 = within(screen.getByRole("group", { name: "2-1 과목" }));
    expect(t21.getByText("이번 학기")).toBeInTheDocument();
    await user.click(t21.getByRole("checkbox", { name: "2-1 전체" }));
    expect(t21.getByText("5과목 중 5개 · 15학점")).toBeInTheDocument();
    expect(t21.getAllByText("바뀜")).toHaveLength(5);
    expect(screen.getByText("바뀐 과목 5개")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "되돌리기" }));
    expect(t21.getByText("5과목 중 0개 · 0학점")).toBeInTheDocument();
    expect(screen.getByText("바뀐 과목 없음")).toBeInTheDocument();
  });

  test("저장 안 한 채 탭을 옮기면 묻는다 — 취소하면 그대로, 확인하면 이동", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    const { user, router } = await open();
    await user.click(course("운영체제"));
    await user.click(screen.getByRole("tab", { name: "설정" }));
    expect(confirm).toHaveBeenCalledWith("저장하지 않은 이수 체크가 있어요. 그래도 나갈까요?");
    expect(screen.getByRole("tab", { name: "내 진행" })).toHaveAttribute("aria-selected", "true");
    await user.click(screen.getByRole("tab", { name: "설정" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: "설정" })).toHaveAttribute("aria-selected", "true"));
    expect(router.state.location.search).toBe("");
  });
});

describe("취득 자격증", () => {
  test("검색해서 고르고 취득일을 넣어 추가 — '자기 기재'로 보이고 PUT status=acquired", async () => {
    const { user } = await open();
    expect(certList().getByText("프로그래밍기능사").closest("li")).toHaveTextContent("자기 기재취득일 2026.06.12 · 기능사 · 국가기술");
    await user.click(screen.getByRole("button", { name: "+ 취득 자격증 추가" }));
    const form = within(screen.getByRole("group", { name: "취득 자격증 추가" }));
    await user.click(form.getByRole("button", { name: "추가" }));
    expect(form.getByText("자격증을 골라 주세요.")).toBeInTheDocument();
    expect(form.getByText("취득일을 골라 주세요.")).toBeInTheDocument();

    await user.type(form.getByRole("combobox", { name: "자격증" }), "리눅스");
    await user.click(await screen.findByRole("option", { name: /^리눅스마스터/ }));
    fireEvent.change(form.getByLabelText("취득일"), { target: { value: "2026-11-02" } });
    await user.click(form.getByRole("button", { name: "추가" }));
    expect(form.getByText("오늘보다 뒤는 고를 수 없어요.", { selector: ".text-bad" })).toBeInTheDocument();
    fireEvent.change(form.getByLabelText("취득일"), { target: { value: "2026-07-20" } });
    await user.click(form.getByRole("button", { name: "추가" }));
    await waitFor(() => expect(certList().getByText("리눅스마스터")).toBeInTheDocument());
    expect(certList().getByText("리눅스마스터").closest("li")).toHaveTextContent("취득일 2026.07.20");
    expect(db.users[0].certs.find((c) => c.cert_id === "kait-linux")).toMatchObject({ status: "acquired", acquired_on: "2026-07-20" });
  });

  test("목록에 없는 자격증은 '직접 입력' 없이 없다고만 알려 준다", async () => {
    const { user } = await open();
    await user.click(screen.getByRole("button", { name: "+ 취득 자격증 추가" }));
    await user.type(screen.getByRole("combobox", { name: "자격증" }), "없는자격증");
    expect(await screen.findByText("‘없는자격증’ — 목록에 없는 자격증이에요.")).toBeInTheDocument();
    expect(screen.queryByRole("option")).toBeNull();
  });

  test("삭제는 그 자리에서 한 번 더 묻는다", async () => {
    const { user } = await open();
    await user.click(certList().getByRole("button", { name: "프로그래밍기능사 삭제" }));
    expect(certList().getByText(/목록에서 지울까요\?/)).toBeInTheDocument();
    await user.click(certList().getByRole("button", { name: "삭제" }));
    await waitFor(() => expect(certList().getByText("아직 적은 자격증이 없어요.")).toBeInTheDocument());
    expect(db.users[0].certs).toEqual([]);
  });
});

test("탭은 주소가 정본 — /me는 설정, 내 진행을 누르면 ?tab=progress", async () => {
  const user = userEvent.setup();
  const { router } = renderRoute("/me", { me: meOf(db.users[0]) });
  expect(await screen.findByRole("tab", { name: "설정" })).toHaveAttribute("aria-selected", "true");
  await user.click(screen.getByRole("tab", { name: "내 진행" }));
  expect(router.state.location.search).toBe("?tab=progress");
  expect(await screen.findByRole("heading", { name: "이수 체크" })).toBeInTheDocument();
});
