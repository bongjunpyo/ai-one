import { describe, expect, test } from "vitest";
import type { CalendarEvent, Round } from "@/api/types";
import { emptyForm, fromEvent, phaseOptions, roundName, studyPeriod, toInput, toPatch, validate, type Form } from "./eventForm";

const r3: Round = {
  round_id: 1036, impl_year: 2026, impl_seq: 3, label: "국가기술자격 기사 (2026년도 제3회)", status: "closed",
  written_reg: { start: "2026-07-20", end: "2026-07-23" }, written_reg_extra: { start: "2026-08-01", end: "2026-08-02" },
  written_exam: { start: "2026-08-07", end: "2026-09-01" }, written_pass: "2026-09-09",
  practical_reg: { start: "2026-09-21", end: "2026-10-19" }, practical_exam: { start: "2026-10-24", end: "2026-11-13" }, practical_pass: "2026-12-11",
};
const pick = { cert_id: "qnet-2290", name: "정보처리산업기사", grade: "산업기사", source: "qnet_tech" } as const;

describe("phaseOptions — 회차를 필기 · 실기 한 줄씩", () => {
  test("시험이 끝난 단계(필기 9.01)는 빼고 실기만 — 접수 상태는 단계별", () => {
    const o = phaseOptions([r3], "2026-10-28");
    expect(o.map((x) => [x.label, x.status])).toEqual([["2026년도 제3회 · 실기", "closed"]]);
    expect(phaseOptions([r3], "2026-07-21").map((x) => [x.phase, x.status])).toEqual([["written", "open"], ["practical", "upcoming"]]);
    // 정기 접수와 빈자리 추가접수 사이는 접수 예정, 추가접수 기간은 접수 중
    expect(phaseOptions([r3], "2026-07-28")[0].status).toBe("upcoming");
    expect(phaseOptions([r3], "2026-08-01")[0].status).toBe("open");
  });
  test("회차 이름은 괄호 안만", () => expect(roundName("국가기술자격 기사 (2026년도 제3회)")).toBe("2026년도 제3회"));
  test("단계가 하나뿐인 시험(토익 · ADsP, #74)은 회차 이름만 — · 필기를 붙이지 않는다", () => {
    const toeic: Round = { ...r3, round_id: 9001, label: "TOEIC 정기시험 (2026년 제582회)", written_reg_extra: null, practical_reg: null, practical_exam: null, practical_pass: null };
    expect(phaseOptions([toeic], "2026-07-21", true).map((x) => [x.label, x.phase])).toEqual([["2026년 제582회", "written"]]);
  });
});

test("공부 기간 기본 — 응시일 30일 전 ~ 응시일", () => {
  expect(studyPeriod("2026-10-24")).toEqual({ start: "2026-09-24", end: "2026-10-24" });
});

describe("validate", () => {
  test("프로젝트는 이름 필수 · 기간이나 날짜 하나는 필요", () => {
    expect(validate(emptyForm("project"))).toEqual({ title: "프로젝트 이름을 적어 주세요.", period: "기간이나 날짜 중 하나는 필요해요." });
    expect(validate({ ...emptyForm("project"), title: "팀과제", key: "2026-11-20" })).toEqual({});
  });
  test("기간은 둘 다 · 끝이 시작보다 늦게", () => {
    const f = { ...emptyForm("project"), title: "팀과제" };
    expect(validate({ ...f, start: "2026-11-10" }).period).toBe("시작일과 종료일을 모두 골라 주세요.");
    expect(validate({ ...f, start: "2026-11-10", end: "2026-11-08" }).period).toBe("종료일이 시작일보다 빠릅니다.");
  });
  test("자격증은 고르거나 이름 · 회차를 골랐으면 응시일은 시험 기간 안", () => {
    expect(validate({ ...emptyForm("cert"), key: "2026-11-07" }).cert).toBe("자격증을 고르거나 이름을 적어 주세요.");
    const [opt] = phaseOptions([r3], "2026-10-28");
    const f: Form = { ...emptyForm("cert"), cert: pick, round: { round_id: 1036, phase: "practical" }, key: "2026-11-20" };
    expect(validate(f, opt).key).toBe("시험 기간 10.24 ~ 11.13 안에서 골라 주세요.");
    expect(validate({ ...f, key: "2026-11-13" }, opt)).toEqual({});
  });
});

describe("toInput · toPatch", () => {
  test("자격증 — 회차를 고르면 이름은 \"{자격증} 실기\", 기간은 양끝 포함 날짜 그대로", () => {
    const f: Form = { ...emptyForm("cert"), cert: pick, round: { round_id: 1036, phase: "practical" }, key: "2026-10-24", start: "2026-09-24", end: "2026-10-24", memo: "  " };
    expect(toInput(f)).toEqual({
      kind: "cert", title: "정보처리산업기사 실기", cert_id: "qnet-2290", round_id: 1036, round_phase: "practical",
      period: { start: "2026-09-24", end: "2026-10-24" }, key_date: "2026-10-24", memo: null,
    });
    expect(toInput({ ...f, round: null }).title).toBe("정보처리산업기사 준비");
    expect(toInput({ ...f, cert: { cert_id: null, name: "SQLD" } })).toMatchObject({ title: "SQLD", cert_id: null });
  });

  test("단계가 하나뿐인 시험의 회차를 고르면 이름은 \"{자격증} 시험\" (#74)", () => {
    const toeic = { cert_id: "lang-toeic", name: "토익", grade: null, source: "private" } as const;
    const f: Form = { ...emptyForm("cert"), cert: toeic, round: { round_id: 9001, phase: "written" }, key: "2026-11-08" };
    expect(toInput(f, true).title).toBe("토익 시험");
    expect(toInput({ ...f, round: null }, true).title).toBe("토익 준비");
    expect(toInput(f).title).toBe("토익 필기"); // 단계가 둘인 시험(ADP)은 그대로
  });

  test("수정은 바뀐 칸만 — 자격증 · 회차가 그대로면 사용자가 붙인 이름을 보내지 않는다", () => {
    const e: CalendarEvent = {
      event_id: 2, kind: "cert", title: "네트워크관리사 2급", cert: { cert_id: "icqa-network", name: "네트워크관리사", grade: null, kind: "exam", source: "private_certified" },
      round: null, period: { start: "2026-11-09", end: "2026-11-27" }, key_date: "2026-11-28", memo: null, created_at: "", updated_at: "",
    };
    const before = fromEvent(e);
    expect(toPatch(before, { ...before, memo: "기출 2회" })).toEqual({ memo: "기출 2회" });
    expect(toPatch(before, { ...before, start: "", end: "" })).toEqual({ period: null });
    expect(toPatch(before, before)).toEqual({});
  });
});
