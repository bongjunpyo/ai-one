import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, test, vi } from "vitest";
import { certDetail, deptCertCards, getDept, listJobs } from "@/mocks/catalog";
import { CertCardGrid, NoDetailList } from "./CertCardGrid";
import { CertDetailPanel } from "./CertDetailPanel";

// Figma 04 — 카드 · 상세(응시 요건 · 시험 과목 · 접수 일정). 목 카탈로그 데이터(정보통신공학과 2026 · 시스템응용SW개발엔지니어)로 그린다.
const dept = getDept("mjc-itc")!;
const job = listJobs("mjc-itc", 2026).find((j) => j.job_key === "시스템응용SW개발엔지니어")!;
const cards = deptCertCards(dept, 2026, job, () => false).items;
const detail = certDetail("qnet-2290", { dept, entryYear: 2026, job })!;
const wrap = (ui: React.ReactNode) => render(<MemoryRouter>{ui}</MemoryRouter>);

describe("카드 (04)", () => {
  test("상세가 있는 자격만 카드로 — 종류 칩 · 이름 · 등급 · 연결 과목 수 · 관련도 · 다음 회차", async () => {
    const onSelect = vi.fn();
    const user = userEvent.setup();
    wrap(<CertCardGrid cards={cards} selected="qnet-2290" onSelect={onSelect} />);
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((b) => b.querySelector("[data-name]")?.textContent)).toEqual(["정보처리산업기사", "프로그래밍기능사", "정보통신산업기사", "네트워크관리사", "리눅스마스터"]);
    expect(buttons[0]).toHaveAttribute("aria-pressed", "true");
    expect(buttons[0]).toHaveTextContent("국가기술");
    // 시안 D3 — 학과 과목 수를 큰 숫자로, 직무 과목 수는 옆에(aria-label에 둘 다)
    expect(buttons[0]).toHaveTextContent("산업기사");
    expect(within(buttons[0]).getByLabelText("학과 과목 18 · 직무 과목 11")).toHaveTextContent("18과목 · 직무 11");
    expect(within(buttons[0]).getByLabelText("관련도 3/3")).toBeInTheDocument();
    expect(within(buttons[3]).getByLabelText("관련도 2/3")).toBeInTheDocument();
    expect(buttons[0]).toHaveTextContent(/\d{4} 일정 공고 전/);
    await user.click(buttons[1]);
    expect(onSelect).toHaveBeenCalledWith("qnet-6921");
  });

  test("상세 정보가 없는 자격은 누를 수 없는 목록으로 (ESDP · CCNA …)", () => {
    wrap(<NoDetailList cards={cards} />);
    const list = screen.getByRole("list", { name: "상세 정보 준비 중인 자격증" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(11);
    expect(within(list).getByText("ESDP")).toBeInTheDocument();
    expect(within(list).queryByRole("button")).toBeNull();
    expect(within(list).queryByRole("link")).toBeNull();
  });
});

describe("상세 (04)", () => {
  const renderDetail = (props: Partial<React.ComponentProps<typeof CertDetailPanel>> = {}) =>
    wrap(<CertDetailPanel detail={detail} loggedIn onLadder={() => {}} today="2026-10-18" {...props} />);

  test("머리 — 종류 · 발급기관 · 연 n회 시행 · 큐넷 바로가기 · 자격 단계", async () => {
    const onLadder = vi.fn();
    const user = userEvent.setup();
    renderDetail({ onLadder });
    expect(screen.getByRole("heading", { level: 2, name: "정보처리산업기사" })).toBeInTheDocument();
    expect(screen.getByText("국가기술자격 · 한국산업인력공단 · 연 3회 시행")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "큐넷 바로가기" })).toHaveAttribute("href", expect.stringContaining("jmCd=2290"));
    const ladder = within(screen.getByRole("list", { name: "자격 단계" }));
    expect(ladder.getByRole("button", { name: /산업기사 · 정보처리산업기사/ })).toHaveAttribute("aria-current", "true");
    await user.click(ladder.getByRole("button", { name: /기사 · 정보처리기사/ }));
    expect(onLadder).toHaveBeenCalledWith("qnet-1320");
  });

  test("응시 요건 — 요약 · 경로 8개(판정 못 하는 경로는 '안내만')", () => {
    renderDetail();
    const box = within(screen.getByRole("region", { name: "응시 요건" }));
    expect(box.getByText(/관련학과의 전문대학\(2·3년제\) 졸업자나 졸업예정자/)).toBeInTheDocument();
    const paths = within(box.getByRole("list", { name: "응시 경로" })).getAllByRole("listitem");
    expect(paths).toHaveLength(8);
    expect(paths.filter((li) => li.textContent?.includes("안내만"))).toHaveLength(5);
  });

  test("시험 과목 — 필기 3 · 실기 1, 과목마다 이 학과 연결 과목(직무 과목 먼저) · 3개 넘으면 펼치기", async () => {
    const user = userEvent.setup();
    renderDetail();
    const box = within(screen.getByRole("region", { name: "시험 과목" }));
    expect(within(box.getByRole("list", { name: "필기" })).getAllByRole("listitem").map((li) => li.querySelector("[data-subject]")?.textContent))
      .toEqual(["정보시스템 기반 기술", "프로그래밍언어 활용", "데이터베이스 활용"]);
    expect(within(box.getByRole("list", { name: "실기" })).getAllByRole("listitem")).toHaveLength(1);
    const first = within(box.getByRole("list", { name: "필기" })).getAllByRole("listitem")[0];
    expect(within(first).getAllByTitle(/· (핵심|보조)$/)).toHaveLength(3); // 확인 여부(추정/확정)는 쓰지 않는다 (C36)
    expect(within(first).getAllByTitle(/· (핵심|보조)$/)[0]).toHaveTextContent("3-1 컴퓨터구조실습"); // 직무 과목이 먼저
    expect(box.queryByText(/확정|추정/)).toBeNull();
    await user.click(within(first).getByRole("button", { name: "+7개 더" }));
    expect(within(first).getAllByTitle(/· (핵심|보조)$/)).toHaveLength(10);
  });

  test("로그인 전이면 과목마다 '이 학과 관련 과목을 보려면 로그인이 필요합니다' (#57)", () => {
    renderDetail({ loggedIn: false });
    const box = within(screen.getByRole("region", { name: "시험 과목" }));
    expect(box.getAllByText("이 학과 관련 과목을 보려면 로그인이 필요합니다")).toHaveLength(4);
    expect(box.queryByTitle(/· (핵심|보조)$/)).toBeNull();
  });

  test("접수 일정 — 회차를 고르고(기본: 접수 중 → 접수 전 → 가장 최근), 단계별 날짜 · 상태 · 캘린더 링크", async () => {
    const user = userEvent.setup();
    renderDetail();
    const box = within(screen.getByRole("region", { name: "접수 일정" }));
    const select = box.getByLabelText("회차");
    expect(select).toHaveValue("1036"); // 2026년 3회 — 모두 끝나서 가장 최근
    expect(box.getByText("마감")).toBeInTheDocument();
    expect(box.getByText("2026년 회차는 모두 끝났어요")).toBeInTheDocument();
    expect(box.getByText("필기 원서접수").nextSibling).toHaveTextContent("7.20 (월) ~ 7.23 (목)");
    expect(box.getByText("빈자리 추가접수")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "캘린더에 추가" })).toHaveAttribute("href", expect.stringContaining("round_id=1036"));
    await user.selectOptions(select, "1038");
    expect(box.getByText("필기 원서접수").nextSibling).toHaveTextContent("1.12 (월) ~ 1.15 (목)");
    expect(screen.getByRole("link", { name: "캘린더에 추가" })).toHaveAttribute("href", expect.stringContaining("round_id=1038"));
  });

  test("단계가 하나뿐인 시험(#74) — '필기' 없이 원서접수 · 추가접수 · 시험, 점수로 보는 시험은 성적 발표", () => {
    const toeic = {
      ...detail, cert_id: "lang-toeic", name: "토익", grade: null, kind: "score" as const, ladder: [],
      rounds: [{
        round_id: 9001, impl_year: 2026, impl_seq: 582, label: "TOEIC 정기시험 (2026년 제582회)", status: "open" as const,
        written_reg: { start: "2026-09-21", end: "2026-10-26" }, written_reg_extra: { start: "2026-10-28", end: "2026-11-05" },
        written_exam: { start: "2026-11-08", end: "2026-11-08" }, written_pass: "2026-11-17",
        practical_reg: null, practical_exam: null, practical_pass: null,
      }],
    };
    const { unmount } = renderDetail({ detail: toeic });
    const box = within(screen.getByRole("region", { name: "접수 일정" }));
    expect(box.getByText("원서접수").nextSibling).toHaveTextContent("9.21 (월) ~ 10.26 (월)");
    expect(box.getByText("추가접수")).toBeInTheDocument();
    expect(box.getByText("시험")).toBeInTheDocument();
    expect(box.getByText("성적 발표")).toBeInTheDocument();
    expect(box.queryByText(/필기|실기/)).toBeNull();
    unmount();
    // 합격으로 보는 시험(ADsP)은 합격 발표
    renderDetail({ detail: { ...toeic, name: "ADsP", kind: "exam" } });
    expect(within(screen.getByRole("region", { name: "접수 일정" })).getByText("합격 발표")).toBeInTheDocument();
  });
});
