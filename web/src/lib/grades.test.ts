import { describe, expect, test } from "vitest";
import { gradesOf } from "./grades";

// C31 — 학년 수는 학과 · 입학년도별 (명세 Dept.years_by_entry_year).
describe("gradesOf", () => {
  const drone = { years: 2, years_by_entry_year: { "2024": 3, "2025": 2, "2026": 2 } };

  test("입학년도 교육과정의 학년 수 — 학제가 바뀐 학과의 옛 교육과정은 옛 학년까지", () => {
    expect(gradesOf(drone, 2024)).toBe(3);
    expect(gradesOf(drone, 2026)).toBe(2);
  });

  test("표에 없는 연도는 수업연한", () => {
    expect(gradesOf(drone, 2023)).toBe(2);
  });
});
