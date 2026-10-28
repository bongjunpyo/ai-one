import { describe, expect, test } from "vitest";
import type { CalendarEvent } from "@/api/types";
import { addDays, dayTitle, eventsByDay, heatClass, md, monthGrid, parseMonth, shiftMonth, todayISO } from "./calendar";

describe("monthGrid — 일요일 시작 6주 (C12)", () => {
  test("2026-11: 1일이 일요일 → 11-01 ~ 12-12", () => {
    const g = monthGrid(2026, 11);
    expect([g.from, g.to]).toEqual(["2026-11-01", "2026-12-12"]);
    expect(g.weeks).toHaveLength(6);
    expect(g.weeks.every((w) => w.length === 7)).toBe(true);
  });

  test("2026-10: 1일이 목요일 → 그 전 일요일 09-27 ~ 11-07", () => {
    const g = monthGrid(2026, 10);
    expect([g.from, g.to]).toEqual(["2026-09-27", "2026-11-07"]);
    expect(g.weeks[0]).toEqual(["2026-09-27", "2026-09-28", "2026-09-29", "2026-09-30", "2026-10-01", "2026-10-02", "2026-10-03"]);
  });

  test("연말을 넘는 달 · 윤년 2월", () => {
    expect(monthGrid(2026, 12).to).toBe("2027-01-09");
    expect(monthGrid(2028, 2).weeks.flat()).toContain("2028-02-29");
  });
});

test("heatClass — 0은 배경 없음, 4만 글자 흰색", () => {
  expect(heatClass(0)).toBe("bg-panel");
  expect(heatClass(3)).not.toContain("text-white");
  expect(heatClass(4)).toContain("text-white");
  expect(heatClass(0)).not.toBe(heatClass(4));
});

test("eventsByDay — 기간이 덮는 날 + 기간 밖의 응시일", () => {
  const ev = (id: number, period: [string, string] | null, key: string | null) =>
    ({ event_id: id, kind: "cert", title: `e${id}`, cert: null, round: null, period: period && { start: period[0], end: period[1] }, key_date: key, memo: null, created_at: "", updated_at: "" }) as CalendarEvent;
  const m = eventsByDay([ev(1, ["2026-10-19", "2026-11-06"], "2026-11-07"), ev(2, null, "2026-11-06")], ["2026-11-06", "2026-11-07", "2026-11-08"]);
  expect(m.get("2026-11-06")!.map((e) => e.event_id)).toEqual([1, 2]);
  expect(m.get("2026-11-07")!.map((e) => e.event_id)).toEqual([1]);
  expect(m.get("2026-11-08")).toEqual([]);
});

test("날짜 도우미", () => {
  expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
  expect(parseMonth("2026-11")).toEqual({ year: 2026, month: 11 });
  expect(parseMonth("2026-13")).toBeNull();
  expect(shiftMonth("2026-12", 1)).toBe("2027-01");
  expect(shiftMonth("2026-01", -1)).toBe("2025-12");
  expect(todayISO(new Date(2026, 9, 28, 23, 59))).toBe("2026-10-28");
  expect(md("2026-11-07")).toBe("11.07");
  expect(dayTitle("2026-11-20")).toBe("11월 20일 (금)");
});
