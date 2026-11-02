import type { CalendarEvent, DateRange, EventInput, EventPatch, Round } from "@/api/types";
import { addDays, md } from "@/lib/calendar";

// 일정 추가 · 수정 창(Figma 09a · 09b · 계획서 FE-09)의 계산 — 회차 선택지 · 기본값 · 입력 검사 · 보낼 본문. 화면과 떼어 테스트한다.

export type Phase = "written" | "practical";
export type RegStatus = "upcoming" | "open" | "closed";
export type PhaseOption = {
  round_id: number;
  phase: Phase;
  year: number;
  label: string;
  reg: DateRange | null;
  regExtra: DateRange | null;
  exam: DateRange | null;
  status: RegStatus;
};

export const STATUS_LABEL: Record<RegStatus, string> = { upcoming: "접수 예정", open: "접수 중", closed: "접수 마감" };
export const phaseName = (p: Phase) => (p === "written" ? "필기" : "실기");
/** "국가기술자격 기사 (2026년도 제3회)" → "2026년도 제3회" */
export const roundName = (label: string) => label.match(/\((\d{4}년도? 제\d+회)\)/)?.[1] ?? label;

function regStatus(windows: (DateRange | null)[], today: string): RegStatus {
  const ws = windows.filter((w): w is DateRange => !!w);
  if (ws.some((w) => w.start <= today && today <= w.end)) return "open";
  return ws.some((w) => today < w.start) ? "upcoming" : "closed";
}

/** 회차 → 필기 · 실기 한 줄씩. 시험(시험일이 없으면 접수)이 끝난 단계는 뺀다. 단계가 하나뿐인 시험(single, #74)은 회차 이름만. */
export function phaseOptions(rounds: Round[], today: string, single = false): PhaseOption[] {
  return rounds.flatMap((r) =>
    (["written", "practical"] as const).flatMap((phase) => {
      const reg = (phase === "written" ? r.written_reg : r.practical_reg) ?? null;
      const regExtra = (phase === "written" ? r.written_reg_extra : null) ?? null;
      const exam = (phase === "written" ? r.written_exam : r.practical_exam) ?? null;
      const last = exam?.end ?? reg?.end;
      if (!last || last < today) return [];
      const label = single ? roundName(r.label) : `${roundName(r.label)} · ${phaseName(phase)}`;
      return [{ round_id: r.round_id, phase, year: r.impl_year, label, reg, regExtra, exam, status: regStatus([reg, regExtra], today) }];
    }),
  );
}

/** 공부 기간 기본 — 응시일 30일 전 ~ 응시일 (계획서 FE-09) */
export const studyPeriod = (key: string): DateRange => ({ start: addDays(key, -30), end: key });

/** cert_id가 null이면 목록에 없는 자격증을 이름만 적은 것(명세 — cert_id 또는 title) */
export type CertPick = { cert_id: string; name: string; grade: string | null; source: string } | { cert_id: null; name: string };
export type Form = {
  kind: "cert" | "project";
  cert: CertPick | null;
  round: { round_id: number; phase: Phase } | null;
  title: string;
  start: string;
  end: string;
  key: string;
  memo: string;
};
export type FormErrors = Partial<Record<"cert" | "title" | "round" | "key" | "period" | "form", string>>;

export const emptyForm = (kind: Form["kind"]): Form => ({ kind, cert: null, round: null, title: "", start: "", end: "", key: "", memo: "" });

export function fromEvent(e: CalendarEvent): Form {
  return {
    kind: e.kind,
    cert: e.kind !== "cert" ? null : e.cert ? { cert_id: e.cert.cert_id, name: e.cert.name, grade: e.cert.grade ?? null, source: e.cert.source } : { cert_id: null, name: e.title },
    round: e.round ? { round_id: e.round.round_id, phase: e.round.phase } : null,
    title: e.kind === "project" ? e.title : "",
    start: e.period?.start ?? "",
    end: e.period?.end ?? "",
    key: e.key_date ?? "",
    memo: e.memo ?? "",
  };
}

/** 서버로 보내기 전 검사. 회차를 골랐으면 응시일은 그 시험 기간 안이어야 한다(명세 DATE_OUTSIDE_ROUND). */
export function validate(f: Form, round?: PhaseOption): FormErrors {
  const e: FormErrors = {};
  if (f.kind === "project" && !f.title.trim()) e.title = "프로젝트 이름을 적어 주세요.";
  if (f.kind === "cert" && !f.cert?.name.trim()) e.cert = "자격증을 고르거나 이름을 적어 주세요.";
  if (!!f.start !== !!f.end) e.period = "시작일과 종료일을 모두 골라 주세요.";
  else if (f.start && f.end < f.start) e.period = "종료일이 시작일보다 빠릅니다.";
  else if (!f.start && !f.key) e.period = "기간이나 날짜 중 하나는 필요해요.";
  if (round?.exam && f.key && (f.key < round.exam.start || f.key > round.exam.end)) e.key = `시험 기간 ${md(round.exam.start)} ~ ${md(round.exam.end)} 안에서 골라 주세요.`;
  return e;
}

/** 일정 이름 — 프로젝트는 입력값, 자격증은 직접 적은 이름 · "{자격증} 실기" · "{자격증} 준비"(서버 기본값과 같음). 단계가 하나뿐인 시험은 "{자격증} 시험"(#74) */
function titleOf(f: Form, single: boolean) {
  if (f.kind === "project") return f.title.trim();
  const c = f.cert!;
  if (c.cert_id === null) return c.name.trim();
  if (!f.round) return `${c.name} 준비`;
  return `${c.name} ${single && f.round.phase === "written" ? "시험" : phaseName(f.round.phase)}`;
}

export function toInput(f: Form, single = false): EventInput {
  const base = { title: titleOf(f, single), period: f.start && f.end ? { start: f.start, end: f.end } : null, key_date: f.key || null, memo: f.memo.trim() || null };
  if (f.kind === "project") return { kind: "project", ...base };
  return { kind: "cert", ...base, cert_id: f.cert!.cert_id, round_id: f.round?.round_id ?? null, round_phase: f.round?.phase ?? null };
}

const PATCH_KEYS = ["title", "cert_id", "round_id", "round_phase", "period", "key_date", "memo"] as const;

/** 수정은 바뀐 칸만(계획서 FE-09). 자격증 · 회차를 그대로 두면 일정 이름도 보내지 않는다 — 사용자가 붙인 이름을 지키려고. */
export function toPatch(before: Form, after: Form, single = false): EventPatch {
  const a = toInput(before, single) as Record<string, unknown>;
  const b = toInput(after, single) as Record<string, unknown>;
  return Object.fromEntries(PATCH_KEYS.filter((k) => JSON.stringify(a[k] ?? null) !== JSON.stringify(b[k] ?? null)).map((k) => [k, b[k] ?? null])) as EventPatch;
}
