import type { CalendarEvent } from "@/api/types";

// 캘린더 날짜 계산 (계획서 FE-08 · C12). 날짜는 전부 ISO "YYYY-MM-DD" 문자열 — 시간대에 흔들리지 않게 UTC 자정으로만 계산한다.
const at = (d: string) => new Date(`${d}T00:00:00Z`);
const iso = (d: Date) => d.toISOString().slice(0, 10);
const WEEKDAY = ["일", "월", "화", "수", "목", "금", "토"];

export function addDays(d: string, n: number) {
  const x = at(d);
  x.setUTCDate(x.getUTCDate() + n);
  return iso(x);
}

/** 이 기기 기준 오늘(한국 사용자는 KST). */
export function todayISO(now = new Date()) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

export const daysBetween = (from: string, to: string) => Math.round((at(to).getTime() - at(from).getTime()) / 86_400_000);
export const weekday = (d: string) => WEEKDAY[at(d).getUTCDay()];
export const monthOf = (d: string) => d.slice(0, 7);

/** "2026-11" → 그 달. 형식이 틀리면 null. */
export function parseMonth(s: string | null | undefined): { year: number; month: number } | null {
  const m = s?.match(/^(\d{4})-(0[1-9]|1[0-2])$/);
  return m ? { year: Number(m[1]), month: Number(m[2]) } : null;
}

export function shiftMonth(ym: string, n: number) {
  const { year, month } = parseMonth(ym)!;
  return iso(new Date(Date.UTC(year, month - 1 + n, 1))).slice(0, 7);
}

/** 월 화면 42칸 — 1일이 든 주의 일요일부터 6주(C12). 명세 GET /me/events의 from · to로 그대로 쓴다. */
export function monthGrid(year: number, month: number): { from: string; to: string; weeks: string[][] } {
  const first = iso(new Date(Date.UTC(year, month - 1, 1)));
  const from = addDays(first, -at(first).getUTCDay());
  const weeks = Array.from({ length: 6 }, (_, w) => Array.from({ length: 7 }, (_, i) => addDays(from, w * 7 + i)));
  return { from, to: weeks[5][6], weeks };
}

/** 겹침 단계(DayLoad.level) → 칸 배경. 글자는 4단계에서만 흰색(DES-01 — 3단계 위 흰 글씨는 대비가 약함). */
export function heatClass(level: number): string {
  return ["bg-panel", "bg-heat-1", "bg-heat-2", "bg-heat-3", "bg-heat-4 text-white"][Math.max(0, Math.min(4, level))];
}

/** 날짜마다 그날에 걸친 일정 — 기간(period)이 덮거나 그날이 응시일 · 마감일(key_date). */
export function eventsByDay(events: CalendarEvent[], dates: string[]): Map<string, CalendarEvent[]> {
  return new Map(dates.map((d) => [d, events.filter((e) => (e.period && e.period.start <= d && d <= e.period.end) || e.key_date === d)]));
}

/** "2026-11-07" → "11.07" */
export const md = (d: string) => `${Number(d.slice(5, 7))}.${d.slice(8)}`;
/** "2026-11-20" → "11월 20일 (금)" */
export const dayTitle = (d: string) => `${Number(d.slice(5, 7))}월 ${Number(d.slice(8))}일 (${weekday(d)})`;
