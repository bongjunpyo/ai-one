import { describe, expect, test } from "vitest";
import type { Round } from "@/api/types";
import { roundText } from "@/features/calendar/DayPanel";
import { singleStage } from "./stages";

// 이슈 #74 — 필기 · 실기 구분이 없는 시험인지. 등급이 있으면 필기 · 실기, 등급이 없으면 회차에 실기가 있는지로.
const toeic: Round = {
  round_id: 9001, impl_year: 2026, impl_seq: 582, label: "TOEIC 정기시험 (2026년 제582회)", status: "open",
  written_reg: { start: "2026-09-21", end: "2026-10-26" }, written_reg_extra: { start: "2026-10-28", end: "2026-11-05" },
  written_exam: { start: "2026-11-08", end: "2026-11-08" }, written_pass: "2026-11-17",
  practical_reg: null, practical_exam: null, practical_pass: null,
};
const adp: Round = { ...toeic, round_id: 9002, label: "데이터분석 전문가(ADP) (2026년 제37회)", practical_reg: { start: "2026-09-14", end: "2026-09-18" } };

describe("singleStage — 단계가 하나뿐인 시험", () => {
  test("등급이 있으면 회차와 상관없이 필기 · 실기 시험 (수시검정처럼 실기가 아직 없어도)", () => {
    expect(singleStage({ grade: "산업기사" }, [toeic])).toBe(false);
    expect(singleStage({ grade: "기사" })).toBe(false);
  });
  test("등급이 없으면 회차에 실기가 있는지로 — 토익 · ADsP는 하나, ADP는 둘", () => {
    expect(singleStage({ grade: null }, [toeic])).toBe(true);
    expect(singleStage({ grade: null }, [toeic, adp])).toBe(false);
  });
  test("회차를 모르면 등급만 본다 · 자격증이 없으면 아님", () => {
    expect(singleStage({ grade: null })).toBe(true);
    expect(singleStage(null, [toeic])).toBe(false);
  });
});

describe("roundText — 캘린더 옆 패널의 회차 줄", () => {
  test("단계가 하나뿐인 시험은 회차 이름만, 나머지는 · 필기 / · 실기", () => {
    expect(roundText({ round_id: 9001, label: toeic.label, phase: "written" }, true)).toBe("2026년 제582회");
    expect(roundText({ round_id: 1036, label: "국가기술자격 기사 (2026년도 제3회)", phase: "written" })).toBe("2026년도 제3회 · 필기");
    expect(roundText({ round_id: 9002, label: adp.label, phase: "practical" }, true)).toBe("2026년 제37회 · 실기");
  });
});
