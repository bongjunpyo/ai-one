import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test } from "vitest";
import { server } from "@/mocks/server";
import { db, meOf, resetMockDb, session } from "@/mocks/state";
import { renderRoute } from "@/test/utils";

// Figma 03a — 로드맵. 시연 계정: 정보통신공학과 2026 · 2학년 1학기 · 시스템응용SW개발엔지니어 · 1학년 과목 이수.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  resetMockDb();
  session.set(1);
});
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

const SW = "시스템응용SW개발엔지니어";
const OPS = "시스템관리·운용엔지니어";
const open = async (path = "/roadmap") => {
  const user = userEvent.setup();
  const view = renderRoute(path, { me: meOf(db.users[0]) });
  await screen.findByRole("heading", { name: /학기 수강 과목$/ });
  return { user, ...view };
};
const rows = () => within(screen.getByRole("table", { name: /학기 수강 과목/ })).getAllByRole("row").slice(1); // 머리 줄 빼고
const names = () => rows().map((r) => within(r).getAllByRole("cell")[0].querySelector("[data-name]")?.textContent);
const term = (t: string) => screen.getByRole("button", { name: new RegExp(`^${t} `) });

describe("로드맵 (03a)", () => {
  test("처음엔 내 학과 · 직무 · 지금 학기(2-1) — 그 학기 과목만", async () => {
    await open();
    expect(screen.getByLabelText("학과")).toHaveValue("mjc-itc");
    await waitFor(() => expect(screen.getByLabelText("직무")).toHaveValue(SW));
    expect(screen.getByText("3년제 · 6학기")).toBeInTheDocument();
    expect(term("2-1")).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("heading", { name: "2-1학기 수강 과목" })).toBeInTheDocument();
    expect(names()).toEqual(["iOS프로그래밍", "객체지향언어실습", "운영체제", "데이터베이스", "네트워크I"]);
  });

  test("학기 칩을 누르면 그 학기 과목만 · 주소에 남는다", async () => {
    const { user, router } = await open();
    expect(term("1-2")).toHaveTextContent("6과목 · 17학점"); // 학과 교양(C42) 기술변화대응력 포함
    await user.click(term("1-2"));
    expect(screen.getByRole("heading", { name: "1-2학기 수강 과목" })).toBeInTheDocument();
    expect(names()).toContain("C언어I");
    expect(names()).not.toContain("운영체제");
    expect(new URLSearchParams(router.state.location.search).get("term")).toBe("1-2");
  });

  test("직무 과목은 강조하고, 직무를 바꾸면 강조가 바뀐다", async () => {
    const { user } = await open();
    const matched = () => rows().filter((r) => r.dataset.jobMatch === "true").map((r) => r.querySelector("[data-name]")?.textContent);
    await waitFor(() => expect(matched()).toEqual(["iOS프로그래밍", "객체지향언어실습", "데이터베이스"]));
    expect(within(rows()[0]).getByText("직무 과목")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("직무"), OPS);
    await waitFor(() => expect(matched()).toEqual(["운영체제", "네트워크I"]));
  });

  test("내 학과에서 직무를 바꾸면 '내 직무로 저장' → PATCH /me", async () => {
    const { user } = await open();
    expect(screen.queryByRole("button", { name: "내 직무로 저장" })).toBeNull();
    await user.selectOptions(await screen.findByLabelText("직무"), OPS);
    await user.click(await screen.findByRole("button", { name: "내 직무로 저장" }));
    expect(await screen.findByText("내 직무로 저장했어요.")).toBeInTheDocument();
    expect(db.users[0].target_job).toBe(OPS);
  });

  test("다른 학과를 보면 안내 배너 · 저장 버튼 없음 · 주소에 학과", async () => {
    const { user, router } = await open();
    await user.selectOptions(screen.getByLabelText("학과"), "mjc-electrical");
    expect(await screen.findByText("다른 학과를 보는 중이에요. 내 정보에는 저장되지 않아요.")).toBeInTheDocument();
    expect(new URLSearchParams(router.state.location.search).get("dept")).toBe("mjc-electrical");
    await waitFor(() => expect(screen.getByText("2년제 · 4학기")).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: "내 직무로 저장" })).toBeNull();
    expect(db.users[0].dept_id).toBe("mjc-itc");
  });

  test("이수한 과목 · 자격증 시험과목 연결을 보여 준다 (확인 여부 표시 없음 — C36)", async () => {
    const { user } = await open("/roadmap?term=1-1");
    const first = rows()[0];
    expect(within(first).getByText("이수")).toBeInTheDocument();
    expect(within(first).getAllByRole("link", { name: /^정보처리산업기사 · .* · (핵심|보조)$/ }).length).toBeGreaterThan(0);
    expect(within(first).queryByRole("link", { name: /추정|확정/ })).toBeNull();
    // 연결이 많은 과목은 2개만 먼저 보이고 펼친다
    const many = rows().find((r) => r.querySelector("[data-name]")?.textContent === "정보통신개론")!;
    expect(within(many).getAllByRole("link", { name: /· (핵심|보조)$/ })).toHaveLength(2);
    await user.click(within(many).getByRole("button", { name: /\+4개 더/ }));
    expect(within(many).getAllByRole("link", { name: /· (핵심|보조)$/ })).toHaveLength(6);
  });

  test("주소로 바로 열기 — ?dept · ?term", async () => {
    await open("/roadmap?dept=mjc-electrical&term=2-2");
    expect(screen.getByLabelText("학과")).toHaveValue("mjc-electrical");
    expect(screen.getByRole("heading", { name: "2-2학기 수강 과목" })).toBeInTheDocument();
    expect(screen.queryByText(/학교 공식 문서가 아니에요/)).toBeNull(); // 화면 아래 안내 줄은 뺐다(dj 10-30)
  });
});

describe("학기 미정 과목 묶음 (FE-15 · C43)", () => {
  const section = () => within(screen.getByRole("region", { name: "학기 미정 과목" }));
  const groupButton = (label: string) => section().getByRole("button", { name: new RegExp(`^${label} `) });

  test("교양필수 · 대면 · 원격 · 일반선택 묶음 — 작은 묶음만 펴 두고, 누르면 편다", async () => {
    const { user } = await open();
    expect(section().getByText("87")).toBeInTheDocument(); // 교양 74 + 일반선택 13
    expect(groupButton("교양필수")).toHaveAttribute("aria-expanded", "true");
    expect(section().getByRole("table", { name: "교양필수 과목" })).toHaveTextContent("성경과삶");
    expect(groupButton("교양 · 대면")).toHaveAttribute("aria-expanded", "false");
    expect(section().queryByRole("table", { name: "교양 · 대면 과목" })).toBeNull();
    expect(groupButton("일반선택")).toHaveTextContent(/진행률에는 세지 않아요/);
    await user.click(groupButton("교양 · 대면"));
    expect(groupButton("교양 · 대면")).toHaveAttribute("aria-expanded", "true");
    // 수강 안내(liberal.note)
    expect(section().getByRole("table", { name: "교양 · 대면 과목" })).toHaveTextContent("TOPIK한국어활용외국인 전용");
  });

  test("과목명으로 찾으면 찾은 과목이 있는 묶음만 펴서 보여 주고, 한 학기 과목은 「2학기만」", async () => {
    const { user } = await open();
    await user.type(section().getByRole("searchbox", { name: "학기 미정 과목 찾기" }), "취업 전략");
    expect(section().getByRole("status")).toHaveTextContent("찾은 과목 1개");
    const t = section().getByRole("table", { name: "교양 · 원격 과목" });
    expect(within(t).getAllByRole("row")).toHaveLength(2);
    expect(t).toHaveTextContent("취업전략과사회진출");
    expect(within(t).getByText("2학기만")).toBeInTheDocument();
    expect(section().queryByRole("table", { name: "교양필수 과목" })).toBeNull();
    await user.clear(section().getByRole("searchbox", { name: "학기 미정 과목 찾기" }));
    await user.type(section().getByRole("searchbox", { name: "학기 미정 과목 찾기" }), "없는과목");
    expect(section().getByRole("status")).toHaveTextContent("「없는과목」이(가) 들어간 과목이 없어요.");
  });
});
