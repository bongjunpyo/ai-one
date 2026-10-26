import type { Dept } from "@/api/types";

/** 그 입학년도 교육과정의 학년 수 (C31 · 명세 Dept.years_by_entry_year). "지금 학년" 선택지 · cur_year 검사 · 로드맵 학기 범위가 같은 값을 쓴다. */
export const gradesOf = (dept: Pick<Dept, "years" | "years_by_entry_year">, entryYear: number) =>
  dept.years_by_entry_year[String(entryYear)] ?? dept.years;
