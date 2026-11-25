import { describe, expect, test } from "vitest";
import type { RoadmapCourse } from "@/api/types";
import { buildRoadmap, getDept } from "@/mocks/catalog";
import { groupUnscheduled, nameMatches, onlySemester } from "./unscheduled";

// FE-15 (C43 · C45) — 학기 미정 묶음. 목은 pipeline/liberal.py와 같은 규칙으로 교양 · 통합전공교과를 넣는다.
const course = (o: Partial<RoadmapCourse>): RoadmapCourse => ({
  course_id: o.name ?? "x", name: "x", credits: 2, category: "교양", session: null, talent_type: null, job_match: false, helps: [], my_status: null,
  offered_semesters: [1, 2], liberal: null, ...o,
}) as RoadmapCourse;

describe("groupUnscheduled", () => {
  test("전공 → 교양필수 → 대면 → 원격 → 그 밖의 교양 → 일반선택 → 교직 → 기타, 빈 묶음은 뺀다", () => {
    const groups = groupUnscheduled([
      course({ name: "원격1", liberal: { mandatory: false, remote: true, note: null } }),
      course({ name: "교직1", category: "교직" }),
      course({ name: "필수1", liberal: { mandatory: true, remote: false, note: null } }),
      course({ name: "대면1", liberal: { mandatory: false, remote: false, note: null } }),
      course({ name: "선택1", category: "일반선택" }),
      course({ name: "표밖1" }),
      course({ name: "구분없음", category: null }),
      course({ name: "전공1", category: "전공" }),
    ]);
    expect(groups.map((g) => [g.label, g.courses.map((c) => c.name)])).toEqual([
      ["전공", ["전공1"]],
      ["교양필수", ["필수1"]],
      ["교양 · 대면", ["대면1"]],
      ["교양 · 원격", ["원격1"]],
      ["그 밖의 교양", ["표밖1"]],
      ["일반선택", ["선택1"]],
      ["교직", ["교직1"]],
      ["기타", ["구분없음"]],
    ]);
  });

  test("정보통신공학과 2026 — 교양필수 2 · 대면 · 원격 = 74, 일반선택(통합전공교과) 13", () => {
    const r = buildRoadmap(getDept("mjc-itc")!, 2026, null, () => null);
    const groups = groupUnscheduled(r.unscheduled);
    expect(groups.map((g) => g.key)).toEqual(["required", "offline", "remote", "elective"]);
    expect(groups[0].courses.map((c) => c.name)).toEqual(["성경과삶", "인성채플"]);
    expect(groups.slice(0, 3).reduce((n, g) => n + g.courses.length, 0)).toBe(74);
    expect(groups[3].courses).toHaveLength(13);
    expect(groups[3].hint).toMatch(/진행률에는 세지 않아요/);
  });
});

test("과목명 찾기 — 띄어쓰기 · 대소문자 무시, 빈 칸이면 다", () => {
  const c = course({ name: "토익리딩(R/C)" });
  expect(nameMatches(c, "토익 리딩")).toBe(true);
  expect(nameMatches(c, "r/c")).toBe(true);
  expect(nameMatches(c, "  ")).toBe(true);
  expect(nameMatches(c, "청취")).toBe(false);
});

test("한 학기에만 열리면 「n학기만」, 매 학기 · 모름이면 없음", () => {
  expect(onlySemester(course({ offered_semesters: [2] }))).toBe("2학기만");
  expect(onlySemester(course({ offered_semesters: [1, 2] }))).toBeNull();
  expect(onlySemester(course({ offered_semesters: [] }))).toBeNull();
  expect(onlySemester(course({ offered_semesters: undefined }))).toBeNull();
});
