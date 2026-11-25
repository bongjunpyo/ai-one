import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { delay, http, HttpResponse } from "msw";
import userEvent from "@testing-library/user-event";
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, test, vi } from "vitest";
import { buildRoadmap, getDept } from "@/mocks/catalog";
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
  await screen.findByRole("group", { name: "2-1 과목" }); // 시안 D5 학기 탭 — 처음엔 지금 학기
  return { user, ...view };
};
const grad = () => within(screen.getByRole("list", { name: "졸업요건 항목" }));
const certList = () => within(screen.getByRole("list", { name: "취득 자격증 목록" }));
const course = (name: string) => screen.getByRole("checkbox", { name: new RegExp(`^${name}`) });

describe("졸업요건 진행률", () => {
  test("판정 항목은 수 · 남은 양, 총 졸업학점은 막대 없이 글로만('안내만' 꼬리표 없음 — dj 11-04)", async () => {
    await open();
    expect(grad().getByText("전공 학점").closest("li")).toHaveTextContent("27 / 66학점39학점 남음");
    expect(grad().getByText(/지정 교양필수/).closest("li")).toHaveTextContent("0 / 3학점3학점 남음");
    expect(grad().getByText(/지정 교양필수/).closest("li")).not.toHaveTextContent("체크할 수 없어요");
    expect(grad().getByText("이수 학기").closest("li")).toHaveTextContent("2 / 6학기4학기 남음");
    expect(screen.getByText("총 졸업학점").closest("p")).toHaveTextContent(/^총 졸업학점 — 110학점/);
    expect(screen.getByRole("heading", { name: "졸업요건 진행률" }).closest("section")).not.toHaveTextContent("안내만");
    expect(screen.queryByText(/학교 공식 졸업사정이 아니에요/)).toBeNull(); // 화면 아래 안내 줄은 뺐다(dj 10-30)
  });

  test("지정 교양필수(인성채플 · 성경과삶)는 '학기 미정'에서 체크 → 3 / 3 충족, 이수 학기에는 안 센다 (결정 13)", async () => {
    const { user } = await open();
    await user.click(screen.getByRole("tab", { name: /^학기 미정/ }));
    const extra = within(screen.getByRole("group", { name: "학기 미정 과목" }));
    await user.click(extra.getByRole("checkbox", { name: /^인성채플/ }));
    await user.click(extra.getByRole("checkbox", { name: /^성경과삶/ }));
    await user.click(screen.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(grad().getByText(/지정 교양필수/).closest("li")).toHaveTextContent("3 / 3학점충족"));
    expect(grad().getByText(/지정 교양필수/).closest("li")).not.toHaveTextContent("✓"); // ✓ 없이 (C36)
    expect(grad().getByText("이수 학기").closest("li")).toHaveTextContent("2 / 6");
  });

  test("교과과정에 그 과목이 없으면 체크할 수 없다고 안내", async () => {
    const r = buildRoadmap(getDept("mjc-itc")!, 2026, null, () => null);
    server.use(http.get("*/api/v1/depts/:deptId/roadmap", () => HttpResponse.json({ ...r, unscheduled: [] })));
    await open();
    expect(await grad().findByText("교과과정표 자료에 이 과목들이 없어 아직 체크할 수 없어요.")).toBeInTheDocument();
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

describe("코드 리뷰 반영 (#71)", () => {
  const putBodies = () => {
    const bodies: { items: Record<string, unknown>[] }[] = [];
    server.events.on("request:start", async ({ request }) => {
      if (request.method === "PUT" && request.url.endsWith("/me/courses")) bodies.push(await request.clone().json());
    });
    return bodies;
  };
  afterEach(() => server.events.removeAllListeners());

  test("저장할 때 서버에 있던 이수 연도 · 학기는 그대로 보낸다 (PUT은 통째로 교체)", async () => {
    server.use(http.get("*/api/v1/me/courses", () => HttpResponse.json({ items: [{ course_id: "mjc-itc-인터넷프로그래밍", status: "completed", taken_year: 2026, taken_semester: 1 }] })));
    const bodies = putBodies();
    const { user } = await open();
    await user.click(course("운영체제"));
    await user.click(screen.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0].items).toContainEqual({ course_id: "mjc-itc-인터넷프로그래밍", status: "completed", taken_year: 2026, taken_semester: 1 });
    expect(bodies[0].items).toContainEqual({ course_id: "mjc-itc-운영체제", status: "completed" });
  });

  test("저장하는 동안은 체크를 잠근다 — 그 사이 체크가 응답에 덮여 사라지지 않게", async () => {
    // 0.2초 기다린 뒤 아무것도 돌려주지 않으면 기본 목 처리기로 넘어간다
    server.use(http.put("*/api/v1/me/courses", async () => void (await delay(200))));
    const { user } = await open();
    await user.click(course("운영체제"));
    await user.click(screen.getByRole("button", { name: "저장" }));
    expect(course("데이터베이스")).toBeDisabled();
    await waitFor(() => expect(screen.getByText("저장했어요")).toBeInTheDocument());
    expect(course("데이터베이스")).toBeEnabled();
  });

  test("교과과정에서 없어진 과목(UNKNOWN_COURSE)은 빼고 한 번 더 저장하고 알려 준다", async () => {
    server.use(http.get("*/api/v1/me/courses", () => HttpResponse.json({ items: [{ course_id: "mjc-itc-없어진과목", status: "completed", taken_year: null, taken_semester: null }] })));
    const bodies = putBodies();
    const { user } = await open();
    await user.click(course("운영체제"));
    await user.click(screen.getByRole("button", { name: "저장" }));
    await waitFor(() => expect(screen.getByText("저장했어요 · 교과과정에 없는 과목 1개는 뺐어요")).toBeInTheDocument());
    expect(bodies.map((b) => b.items.map((i) => i.course_id))).toEqual([["mjc-itc-없어진과목", "mjc-itc-운영체제"], ["mjc-itc-운영체제"]]);
  });

  test("이미 목록에 있는 자격증은 다시 추가하지 않는다(덮어쓰기 방지)", async () => {
    const { user } = await open();
    await user.click(screen.getByRole("button", { name: "+ 취득 자격증 추가" }));
    const form = within(screen.getByRole("group", { name: "취득 자격증 추가" }));
    await user.type(form.getByRole("combobox", { name: "자격증" }), "프로그래밍기능");
    await user.click(await screen.findByRole("option", { name: /^프로그래밍기능사/ }));
    fireEvent.change(form.getByLabelText("취득일"), { target: { value: "2026-09-01" } });
    await user.click(form.getByRole("button", { name: "추가" }));
    expect(form.getByText("이미 목록에 있는 자격증이에요. 날짜를 바꾸려면 지우고 다시 추가해 주세요.")).toBeInTheDocument();
    expect(db.users[0].certs.find((c) => c.cert_id === "qnet-6921")?.acquired_on).toBe("2026-06-12");
  });
});

describe("이수 체크 「학기 미정」 묶음 (FE-15 · C43)", () => {
  const extra = () => within(screen.getByRole("group", { name: "학기 미정 과목" }));

  test("묶음마다 접기 · 과목명 찾기 · 수강 안내 문구, 「이 학기 전체」는 없다", async () => {
    const { user } = await open();
    await user.click(screen.getByRole("tab", { name: /^학기 미정/ }));
    expect(extra().queryByRole("checkbox", { name: "학기 미정 전체" })).toBeNull();
    expect(extra().getByRole("button", { name: /^교양필수 2과목/ })).toHaveAttribute("aria-expanded", "true");
    expect(extra().getByRole("button", { name: /^교양 · 대면 / })).toHaveAttribute("aria-expanded", "false");
    expect(extra().queryByRole("checkbox", { name: /^TOPIK한국어활용/ })).toBeNull();

    await user.type(extra().getByRole("searchbox", { name: "학기 미정 과목 찾기" }), "topik");
    const topik = extra().getByRole("checkbox", { name: /^TOPIK한국어활용/ });
    expect(topik.closest("label")).toHaveTextContent("외국인 전용");
    await user.click(topik);
    expect(extra().getByRole("button", { name: /^교양 · 대면 \d+과목 중 1개 체크/ })).toBeInTheDocument();
    expect(screen.getByText("바뀐 과목 1개")).toBeInTheDocument(); // 찾는 중에 체크해도 저장 줄에 모인다

    await user.clear(extra().getByRole("searchbox", { name: "학기 미정 과목 찾기" }));
    await user.type(extra().getByRole("searchbox", { name: "학기 미정 과목 찾기" }), "없는과목");
    expect(extra().getByText("「없는과목」이(가) 들어간 과목이 없어요.")).toBeInTheDocument();
  });
});
