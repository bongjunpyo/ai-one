import type { Round } from "@/api/types";

// 이슈 #74 — 필기 · 실기 구분이 없는 시험(토익 · ADsP · SQLD …)은 화면에 단계 이름(필기)을 쓰지 않는다.
// 등급(기능사 · 산업기사 · 기사 …)이 있으면 필기 · 실기 시험이다. 등급이 없으면 회차에 실기가 하나라도 있는지로 본다(ADP는 실기가 있음).
// 회차를 모르면(캘린더 옆 패널) 등급만 본다 — 그래서 등급 없는 필기 · 실기 시험(ADP)의 필기 회차는 거기서만 단계 이름 없이 보인다.
export const hasPractical = (r: Round) => !!(r.practical_reg || r.practical_exam || r.practical_pass);

export function singleStage(cert: { grade?: string | null } | null | undefined, rounds?: Round[] | null): boolean {
  if (!cert || cert.grade) return false;
  return !rounds?.some(hasPractical);
}
