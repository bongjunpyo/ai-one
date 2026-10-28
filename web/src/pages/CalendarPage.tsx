import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { useEvents } from "@/api/queries";
import type { CalendarEvent } from "@/api/types";
import { CalendarDay } from "@/components/CalendarDay";
import { PageStatus } from "@/components/PageStatus";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { DayPanel } from "@/features/calendar/DayPanel";
import { EventModal, type AddInit } from "@/features/calendar/EventModal";
import { Legend } from "@/features/calendar/Legend";
import { eventsByDay, monthGrid, monthOf, parseMonth, shiftMonth, todayISO, weekday } from "@/lib/calendar";
import { cx } from "@/lib/cx";

// Figma 05 — 캘린더 (계획서 FE-08 · C12 · 명세 B3). 월 · 종류는 주소(?month=2026-11&kind=cert)가 정본.
// 일정 추가 · 수정 창(FE-09)은 ?add= · ?edit= 로 연다(자격증 화면 "캘린더에 추가"도 ?add=cert&cert_id&round_id).
const KINDS = [
  { key: null, label: "전체" },
  { key: "cert", label: "자격증" },
  { key: "project", label: "프로젝트" },
] as const;
const WEEK = ["일", "월", "화", "수", "목", "금", "토"];
const MODAL_KEYS = ["add", "edit", "date", "cert_id", "round_id", "phase"];

export function CalendarPage() {
  const [sp, setSp] = useSearchParams();
  const today = todayISO();
  const ym = parseMonth(sp.get("month")) ? sp.get("month")! : monthOf(today);
  const k = sp.get("kind");
  const kind = k === "cert" || k === "project" ? k : undefined;

  const { from, to, weeks } = useMemo(() => {
    const { year, month } = parseMonth(ym)!;
    return monthGrid(year, month);
  }, [ym]);
  const q = useEvents({ from, to, kind });
  const byDay = useMemo(() => eventsByDay(q.data?.events ?? [], weeks.flat()), [q.data, weeks]);
  const loads = useMemo(() => new Map(q.data?.days.map((d) => [d.date, d])), [q.data]);

  // 고른 날 — 이 달 안에서만. 없으면 오늘(이 달이면) 또는 1일
  const [picked, setPicked] = useState<string | null>(null);
  const selected = picked && monthOf(picked) === ym ? picked : monthOf(today) === ym ? today : `${ym}-01`;

  function set(patch: Record<string, string | null>) {
    const next = new URLSearchParams(sp);
    for (const [key, v] of Object.entries(patch)) {
      if (v === null) next.delete(key);
      else next.set(key, v);
    }
    setSp(next, { replace: true });
  }
  const pick = (d: string) => {
    setPicked(d);
    if (monthOf(d) !== ym) set({ month: monthOf(d) });
  };
  const closeModal = () => set(Object.fromEntries(MODAL_KEYS.map((key) => [key, null])));
  const modal = sp.has("edit") ? "edit" : sp.has("add") ? "add" : null;
  const editing = modal === "edit" ? q.data?.events.find((e) => String(e.event_id) === sp.get("edit")) : undefined;
  const [y, m] = ym.split("-").map(Number);

  return (
    <section className="mx-auto flex max-w-[1200px] flex-col gap-5 px-4 py-8 sm:gap-6 sm:py-10">
      <div>
        <h1 className="text-[28px] font-bold leading-[1.4] text-ink sm:text-[32px]">캘린더</h1>
        <p className="mt-1 text-[15px] text-muted">자격증 공부 기간과 프로젝트 기간을 등록하세요. 기간이 많이 겹치는 날일수록 진하게 표시돼요.</p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <MonthButton dir={-1} onClick={() => set({ month: shiftMonth(ym, -1) })} />
          <h2 aria-live="polite" className="min-w-[124px] text-center text-[22px] font-bold text-ink">
            {y}년 {m}월
          </h2>
          <MonthButton dir={1} onClick={() => set({ month: shiftMonth(ym, 1) })} />
          <button
            type="button"
            onClick={() => (setPicked(today), set({ month: null }))}
            className="ml-1 rounded-full border border-line bg-panel px-3 py-1 text-[13px] font-medium text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
          >
            오늘
          </button>
        </div>
        <div className="flex w-full items-center justify-between gap-3 sm:w-auto sm:justify-end">
          <div role="radiogroup" aria-label="종류" className="flex gap-1 rounded-[10px] border border-line bg-bg p-1">
            {KINDS.map((o) => {
              const on = (o.key ?? undefined) === kind;
              return (
                <button
                  key={o.label}
                  type="button"
                  role="radio"
                  aria-checked={on}
                  onClick={() => set({ kind: o.key })}
                  className={cx(
                    "rounded-lg px-3.5 py-1.5 text-[13px] focus-visible:outline-2 focus-visible:outline-accent",
                    on ? "bg-panel font-bold text-ink shadow-sm" : "font-medium text-muted hover:text-ink",
                  )}
                >
                  {o.label}
                </button>
              );
            })}
          </div>
          <Button size="sm" className="h-10 whitespace-nowrap px-4" onClick={() => set({ add: "cert" })}>
            + 일정 추가
          </Button>
        </div>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:gap-6">
        <div className="flex flex-col gap-3 rounded-2xl border border-line bg-panel p-3 sm:p-6">
          {q.isPending ? (
            <PageStatus kind="loading" />
          ) : q.isError ? (
            <PageStatus kind="error" onRetry={() => q.refetch()} />
          ) : (
            <div className="overflow-hidden rounded-[10px] border border-line">
              <div aria-hidden className="grid grid-cols-7 bg-bg text-[12px] font-medium text-muted">
                {WEEK.map((w, i) => (
                  <span key={w} className={cx("px-1.5 py-2 sm:px-2.5", i === 0 && "text-bad")}>
                    {w}
                  </span>
                ))}
              </div>
              <div role="group" aria-label={`${y}년 ${m}월 달력`} className="grid grid-cols-7">
                {weeks.flat().map((d, i) => {
                  const load = loads.get(d);
                  const dues = (byDay.get(d) ?? []).filter((e) => e.key_date === d);
                  return (
                    <div key={d} className={cx("flex border-line", i % 7 !== 0 && "border-l", i >= 7 && "border-t")}>
                      <CalendarDay
                        date={d}
                        inMonth={monthOf(d) === ym}
                        level={load?.level ?? 0}
                        dues={dues}
                        label={cellLabel(d, load?.load ?? 0, dues, d === today)}
                        selected={d === selected}
                        isToday={d === today}
                        onSelect={pick}
                      />
                    </div>
                  );
                })}
              </div>
            </div>
          )}
          <p className="text-[13px] text-muted">색이 진할수록 그날 겹친 공부·프로젝트 기간이 많아요(최대 4단계). 응시일·마감일은 칩으로 따로 표시돼요.</p>
        </div>

        <aside className="flex flex-col gap-5">
          <DayPanel
            date={selected}
            day={loads.get(selected)}
            events={byDay.get(selected) ?? []}
            today={today}
            onAdd={(date) => set({ add: "cert", date })}
            onEdit={(e: CalendarEvent) => set({ edit: String(e.event_id) })}
          />
          <Legend />
        </aside>
      </div>

      <p className="text-xs text-muted">내가 직접 입력한 일정이에요. 시험 날짜는 Q-Net 공고로 다시 확인하세요 · 학교 공식 문서가 아니에요.</p>

      {modal === "add" && <EventModal mode="add" init={addInit(sp)} today={today} onClose={closeModal} />}
      {modal === "edit" && editing && <EventModal mode="edit" event={editing} today={today} onClose={closeModal} />}
      <Modal open={modal === "edit" && !editing && !q.isPending} onClose={closeModal} title="일정 수정">
        <p className="text-[15px] text-muted">이 달 캘린더에서 그 일정을 찾을 수 없어요.</p>
      </Modal>
    </section>
  );
}

function MonthButton({ dir, onClick }: { dir: -1 | 1; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={dir < 0 ? "이전 달" : "다음 달"}
      className="grid size-9 place-items-center rounded-lg text-ink hover:bg-panel focus-visible:outline-2 focus-visible:outline-accent"
    >
      <svg aria-hidden width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d={dir < 0 ? "m15 18-6-6 6-6" : "m9 18 6-6-6-6"} />
      </svg>
    </button>
  );
}

/** ?add=cert|project&cert_id&round_id&phase&date → 일정 추가 창의 처음 값 */
function addInit(sp: URLSearchParams): AddInit {
  const phase = sp.get("phase");
  const date = sp.get("date");
  return {
    kind: sp.get("add") === "project" ? "project" : "cert",
    certId: sp.get("cert_id"),
    roundId: Number(sp.get("round_id")) || null,
    phase: phase === "written" || phase === "practical" ? phase : null,
    date: date && /^\d{4}-\d{2}-\d{2}$/.test(date) ? date : null,
  };
}

function cellLabel(d: string, load: number, dues: CalendarEvent[], isToday: boolean) {
  return [
    `${Number(d.slice(5, 7))}월 ${Number(d.slice(8))}일 ${weekday(d)}요일`,
    isToday && "오늘",
    load > 0 && `겹친 기간 ${load}개`,
    ...dues.map((e) => `${e.title} ${e.kind === "cert" ? "응시일" : "마감일"}`),
  ].filter(Boolean).join(", ");
}
