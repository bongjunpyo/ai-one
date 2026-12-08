import type { CalendarEvent } from "@/api/types";
import { heatClass } from "@/lib/calendar";
import { cx } from "@/lib/cx";
import { dotClass, EventChip } from "./EventChip";

// 시안 D4(C46) 날짜 칸 — 둥근 칸 · 겹침 색(Heat 0~4) · 응시일/마감일 칩 2개 + "+n"(C12). 좁은 화면은 칩 대신 점.
// 일요일 빨강 · 토요일 보라 숫자, 오늘은 주황 "오늘" 꼬리표, 고른 날은 보라 테두리.
type Props = {
  date: string;
  inMonth: boolean;
  level: number;
  dues: CalendarEvent[];
  label: string;
  selected: boolean;
  isToday: boolean;
  onSelect: (date: string) => void;
  weekday?: number;
};

export function CalendarDay({ date, inMonth, level, dues, label, selected, isToday, onSelect, weekday }: Props) {
  return (
    <button
      type="button"
      onClick={() => onSelect(date)}
      aria-label={label}
      aria-pressed={selected}
      aria-current={isToday ? "date" : undefined}
      className={cx(
        "relative flex min-h-[54px] w-full min-w-0 flex-col items-start gap-1 rounded-[10px] border p-1 text-left sm:min-h-[96px] sm:rounded-[14px] sm:p-2",
        "focus-visible:z-20 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent",
        level > 0 ? heatClass(level) : inMonth ? "bg-panel" : "bg-[#fbfaff]",
        selected ? "z-10 border-accent shadow-[inset_0_0_0_1px_var(--color-accent)]" : "border-[#ece9f3]",
        !inMonth && "opacity-50",
      )}
    >
      {/* 좁은 칸에서는 「오늘」을 숫자 아래로 — 칸에 맞춰 줄어들며 「오/늘」로 쪼개졌다(점검표 #04) */}
      <span className="flex flex-wrap items-center gap-x-1 gap-y-0.5">
        <span
          className={cx(
            "fd-num text-[13px] font-semibold sm:text-[15px]",
            level === 4 ? "text-white" : weekday === 0 ? "text-[#e5484d]" : weekday === 6 ? "text-accent" : "text-ink",
          )}
        >
          {Number(date.slice(8))}
        </span>
        {isToday && <span className="shrink-0 whitespace-nowrap rounded-lg bg-c-orange px-1.5 text-[10px] font-bold leading-4 text-white">오늘</span>}
      </span>
      {dues.slice(0, 2).map((e) => (
        <EventChip key={e.event_id} kind={e.kind} className="hidden sm:[display:-webkit-box]">
          {e.title}
        </EventChip>
      ))}
      {dues.length > 2 && <span className="hidden text-[11px] font-bold sm:block">+{dues.length - 2}</span>}
      {dues.length > 0 && (
        <span className="mt-auto flex gap-0.5 sm:hidden">
          {dues.slice(0, 3).map((e) => (
            <span key={e.event_id} className={cx("size-1.5 rounded-full ring-1 ring-white", dotClass(e.kind))} />
          ))}
        </span>
      )}
    </button>
  );
}
