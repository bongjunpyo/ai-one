import { useId, useState } from "react";
import { useDeleteEvent } from "@/api/queries";
import type { CalendarEvent, DayLoad } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { dotClass } from "@/components/EventChip";
import { dayTitle, daysBetween, md } from "@/lib/calendar";
import { cx } from "@/lib/cx";
import { singleStage } from "@/lib/stages";

// 시안 D4(C46) · Figma 05 옆 패널 — 고른 날에 걸친 일정(기간이 덮거나 그날이 응시일 · 마감일). 연필은 수정 창(FE-09), 휴지통은 그 자리에서 한 번 더 묻는다.
type Props = {
  date: string;
  day: DayLoad | undefined;
  events: CalendarEvent[];
  today: string;
  onAdd: (date: string) => void;
  onEdit: (e: CalendarEvent) => void;
};

/** "국가기술자격 기사 (2026년도 제3회)" → "2026년도 제3회 · 실기". 단계가 하나뿐인 시험(#74)의 회차는 "2026년 제582회"만 */
export function roundText(r: NonNullable<CalendarEvent["round"]>, single = false) {
  const label = r.label.match(/\((\d{4}년도? 제\d+회)\)/)?.[1] ?? r.label;
  if (single && r.phase === "written") return label;
  return `${label} · ${r.phase === "written" ? "필기" : "실기"}`;
}

export function DayPanel({ date, day, events, today, onAdd, onEdit }: Props) {
  const id = useId();
  const [confirm, setConfirm] = useState<number | null>(null);
  const del = useDeleteEvent();
  const counts = day && (day.load || day.key_dates) ? [`겹친 기간 ${day.load}개`, day.key_dates ? `응시일 · 마감일 ${day.key_dates}개` : null].filter(Boolean).join(" · ") : null;

  return (
    <section aria-labelledby={id} className="fd-box flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
        <h2 id={id} className="fd-num text-[22px] font-bold text-accent">
          {dayTitle(date)}
        </h2>
        <p className="text-sm text-sub">{events.length ? counts : "이 날 일정이 없어요."}</p>
      </div>
      {events.length > 0 && (
        <ul aria-label="이 날 일정" className="flex flex-col divide-y divide-[#f0edf5]">
          {events.map((e) =>
            confirm === e.event_id ? (
              <li key={e.event_id} className="flex flex-col gap-2 py-3.5">
                <p className="text-sm text-ink">
                  ‘<b>{e.title}</b>’ 일정을 삭제할까요?
                </p>
                {del.isError && <p className="text-[13px] text-bad">삭제하지 못했어요. 다시 시도해 주세요.</p>}
                <div className="flex gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setConfirm(null)}>
                    취소
                  </Button>
                  <Button size="sm" variant="danger" loading={del.isPending} onClick={() => del.mutate(e.event_id, { onSuccess: () => setConfirm(null) })}>
                    삭제
                  </Button>
                </div>
              </li>
            ) : (
              <EventItem key={e.event_id} e={e} date={date} today={today} onEdit={() => onEdit(e)} onDelete={() => (del.reset(), setConfirm(e.event_id))} />
            ),
          )}
        </ul>
      )}
      <Button variant="secondary" size="sm" className="mt-2 h-12 border-[1.5px] border-dashed border-[#c8bfe3] bg-[#fbfaff] text-accent! hover:border-accent" onClick={() => onAdd(date)}>
        + 이 날에 일정 추가
      </Button>
    </section>
  );
}

function EventItem({ e, date, today, onEdit, onDelete }: { e: CalendarEvent; date: string; today: string; onEdit: () => void; onDelete: () => void }) {
  const cert = e.kind === "cert";
  const keyName = cert ? "응시일" : "마감일";
  const left = e.key_date ? daysBetween(today, e.key_date) : -1;
  return (
    <li className="flex gap-2.5 py-3.5">
      <span aria-hidden className={cx("mt-1.5 size-2.5 shrink-0 rounded-full sm:hidden", dotClass(e.kind))} />
      <span className={cx("fd-chip mt-0.5 hidden shrink-0 sm:inline-flex", cert ? "bg-accent-soft text-accent" : "bg-project-soft text-project")}>{cert ? "자격증" : "프로젝트"}</span>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <p className="flex flex-wrap items-center gap-1.5 text-[15.5px] font-medium text-ink">
          {e.title}
          {e.key_date === date && (
            <span className={cx("fd-chip h-5 px-2 text-[11px]", cert ? "bg-accent-soft text-accent" : "bg-project-soft text-project")}>{keyName}</span>
          )}
        </p>
        {/* 줄은 " · "에서만 바꾼다 — "응시일 / 11.28"처럼 끊기지 않게 */}
        <p className="text-[13px] text-sub">
          {e.period && (
            <span className="whitespace-nowrap">
              {cert ? "공부" : "기간"} {md(e.period.start)} ~ {md(e.period.end)}
            </span>
          )}
          {e.period && e.key_date && " "}
          {e.key_date && (
            <span className="whitespace-nowrap">
              {e.period && "· "}
              {keyName} {md(e.key_date)}
              {left >= 0 && <span className={cx("ml-1 font-bold", cert ? "text-accent" : "text-project")}>{left === 0 ? "D-day" : `D-${left}`}</span>}
            </span>
          )}
        </p>
        {cert && <p className="text-[13px] text-sub">{e.round ? roundText(e.round, singleStage(e.cert)) : "회차 없이 직접 입력"}</p>}
        {e.memo && <p className="truncate text-[13px] text-ink/80">메모 · {e.memo}</p>}
      </div>
      {/* 32px 버튼을 제목 첫 줄(약 25px) 가운데에 맞춘다(점검표 #10) */}
      <span className="-mt-1 flex shrink-0 gap-0.5 text-muted">
        <button type="button" onClick={onEdit} aria-label={`${e.title} 수정`} className="grid size-8 place-items-center rounded-full hover:bg-bg hover:text-accent focus-visible:outline-2 focus-visible:outline-accent">
          <svg aria-hidden width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
          </svg>
        </button>
        <button type="button" onClick={onDelete} aria-label={`${e.title} 삭제`} className="grid size-8 place-items-center rounded-full hover:bg-bg hover:text-bad focus-visible:outline-2 focus-visible:outline-accent">
          <svg aria-hidden width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
          </svg>
        </button>
      </span>
    </li>
  );
}
