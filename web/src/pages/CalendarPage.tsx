import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { useEvents } from "@/api/queries";
import type { CalendarEvent } from "@/api/types";
import { CalendarDay } from "@/components/CalendarDay";
import { PageStatus } from "@/components/PageStatus";
import { PageTop } from "@/components/PageTop";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { DayPanel } from "@/features/calendar/DayPanel";
import { EventModal, type AddInit } from "@/features/calendar/EventModal";
import { UpcomingPanel } from "@/features/calendar/UpcomingPanel";
import { eventsByDay, monthGrid, monthOf, parseMonth, shiftMonth, todayISO, weekday } from "@/lib/calendar";
import { cx } from "@/lib/cx";

// 시안 D4(C43) · Figma 05 — 캘린더 (계획서 FE-08 · C12 · 명세 B3). 월 · 종류는 주소(?month=2026-11&kind=cert)가 정본.
// 일정 추가 · 수정 창(FE-09)은 ?add= · ?edit= 로 연다(자격증 화면 "캘린더에 추가"도 ?add=cert&cert_id&round_id).
// 위 띠: 제목 · 설명 · 전체/자격증/프로젝트(이 달 개수). 본문: 월 이동 · 이번 달 일정 · 일정 추가 / 둥근 칸 달력 + 범례 / 그날 패널 · 다가오는 일정.
const KINDS = [
  { key: null, label: "전체" },
  { key: "cert", label: "자격증" },
  { key: "project", label: "프로젝트" },
] as const;
const WEEK = ["일", "월", "화", "수", "목", "금", "토"];
const MODAL_KEYS = ["add", "edit", "date", "cert_id", "round_id", "phase"];
const HEAT_SWATCH = ["bg-heat-1", "bg-heat-2", "bg-heat-3", "bg-heat-4"];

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
  // 종류별 개수는 종류를 거르지 않은 같은 달 일정으로 센다(전체를 보고 있으면 같은 요청)
  const all = useEvents({ from, to });
  const byDay = useMemo(() => eventsByDay(q.data?.events ?? [], weeks.flat()), [q.data, weeks]);
  const loads = useMemo(() => new Map(q.data?.days.map((d) => [d.date, d])), [q.data]);
  const counts = useMemo(() => {
    const ev = all.data?.events ?? [];
    return { all: ev.length, cert: ev.filter((e) => e.kind === "cert").length, project: ev.filter((e) => e.kind === "project").length };
  }, [all.data]);
  const monthDues = (q.data?.events ?? []).filter((e) => e.key_date && monthOf(e.key_date) === ym).length;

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
    <>
      <PageTop title="캘린더" desc="자격증 공부 기간과 프로젝트 기간을 등록하세요. 기간이 많이 겹치는 날일수록 진하게 표시돼요.">
        <div role="radiogroup" aria-label="종류" className="fd-seg mt-[22px]">
          {KINDS.map((o) => {
            const on = (o.key ?? undefined) === kind;
            const n = o.key === null ? counts.all : counts[o.key];
            return (
              <button key={o.label} type="button" role="radio" aria-checked={on} onClick={() => set({ kind: o.key })} className="focus-visible:outline-2 focus-visible:outline-accent">
                {o.label}
                {all.data && (
                  <span aria-hidden className="fd-num ml-1.5 text-[13px] font-bold opacity-80">
                    {n}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </PageTop>

      <div className="fd-wrap flex flex-col gap-5 pb-16 pt-8 sm:gap-6">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2.5">
            <MonthButton dir={-1} onClick={() => set({ month: shiftMonth(ym, -1) })} />
            <h2 aria-live="polite" className="min-w-[132px] text-center text-[22px] font-bold text-ink">
              <span className="fd-num">{y}</span>년 <span className="fd-num">{m}</span>월
            </h2>
            <MonthButton dir={1} onClick={() => set({ month: shiftMonth(ym, 1) })} />
            <button
              type="button"
              onClick={() => (setPicked(today), set({ month: null }))}
              className="ml-1 inline-flex h-10 items-center rounded-full border border-[#ddd] bg-panel px-[18px] text-sm font-medium text-ink hover:border-accent hover:text-accent focus-visible:outline-2 focus-visible:outline-accent"
            >
              오늘
            </button>
          </div>
          <p className="ml-1 text-[15px] font-medium text-ink sm:ml-4">
            이번 달 일정 <b className="text-accent">{monthDues}건</b>
          </p>
          <Button className="ml-auto whitespace-nowrap" onClick={() => set({ add: "cert" })}>
            <svg aria-hidden viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round">
              <path d="M12 5v14 M5 12h14" />
            </svg>
            일정 추가
          </Button>
        </div>

        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:gap-[22px]">
          <div className="fd-box flex flex-col gap-3 p-3 sm:p-[22px]">
            {q.isPending ? (
              <PageStatus kind="loading" />
            ) : q.isError ? (
              <PageStatus kind="error" onRetry={() => q.refetch()} />
            ) : (
              <div>
                <div aria-hidden className="grid grid-cols-7 gap-1 pb-1.5 text-center text-sm font-medium text-sub sm:gap-1.5">
                  {WEEK.map((w, i) => (
                    <span key={w} className={cx(i === 0 && "text-[#e5484d]", i === 6 && "text-accent")}>
                      {w}
                    </span>
                  ))}
                </div>
                <div role="group" aria-label={`${y}년 ${m}월 달력`} className="grid grid-cols-7 gap-1 sm:gap-1.5">
                  {weeks.flat().map((d, i) => {
                    const load = loads.get(d);
                    const dues = (byDay.get(d) ?? []).filter((e) => e.key_date === d);
                    return (
                      <CalendarDay
                        key={d}
                        date={d}
                        inMonth={monthOf(d) === ym}
                        level={load?.level ?? 0}
                        dues={dues}
                        label={cellLabel(d, load?.load ?? 0, dues, d === today)}
                        selected={d === selected}
                        isToday={d === today}
                        onSelect={pick}
                        weekday={i % 7}
                      />
                    );
                  })}
                </div>
              </div>
            )}
            <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-2 text-[13px] text-sub">
              <span>겹침</span>
              {HEAT_SWATCH.map((c, i) => (
                <span key={c} className="inline-flex items-center gap-1.5">
                  <i aria-hidden className={cx("inline-block h-3.5 w-[22px] rounded", c)} />
                  <span className="fd-num">{i === 3 ? "4+" : i + 1}</span>
                </span>
              ))}
              <span className="sm:ml-auto">
                <b className="font-medium text-accent">보라 글자</b> 응시일 · <b className="font-medium text-project">주황 글자</b> 마감일 — 색 진하기에 넣지 않아요
              </span>
            </div>
          </div>

          <aside className="flex flex-col gap-[22px]">
            <DayPanel
              date={selected}
              day={loads.get(selected)}
              events={byDay.get(selected) ?? []}
              today={today}
              onAdd={(date) => set({ add: "cert", date })}
              onEdit={(e: CalendarEvent) => set({ edit: String(e.event_id) })}
            />
            <UpcomingPanel today={today} onPick={pick} />
          </aside>
        </div>
      </div>

      {modal === "add" && <EventModal mode="add" init={addInit(sp)} today={today} onClose={closeModal} />}
      {modal === "edit" && editing && <EventModal mode="edit" event={editing} today={today} onClose={closeModal} />}
      <Modal open={modal === "edit" && !editing && !q.isPending} onClose={closeModal} title="일정 수정">
        <p className="text-[15px] text-muted">이 달 캘린더에서 그 일정을 찾을 수 없어요.</p>
      </Modal>
    </>
  );
}

function MonthButton({ dir, onClick }: { dir: -1 | 1; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={dir < 0 ? "이전 달" : "다음 달"}
      className="grid size-10 place-items-center rounded-full border border-line bg-panel text-navy hover:border-accent focus-visible:outline-2 focus-visible:outline-accent"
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
