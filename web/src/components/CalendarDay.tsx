import type { CalendarEvent } from "@/api/types";
import { heatClass } from "@/lib/calendar";
import { cx } from "@/lib/cx";
import { dotClass, EventChip } from "./EventChip";

// Figma CalendarDay(7:136) — 날짜 · 겹침 색(Heat 0~4) · 응시일/마감일 칩 2개 + "+n"(C12). 좁은 화면은 칩 대신 점.
type Props = {
  date: string;
  inMonth: boolean;
  level: number;
  dues: CalendarEvent[];
  label: string;
  selected: boolean;
  isToday: boolean;
  onSelect: (date: string) => void;
};

export function CalendarDay({ date, inMonth, level, dues, label, selected, isToday, onSelect }: Props) {
  return (
    <button
      type="button"
      onClick={() => onSelect(date)}
      aria-label={label}
      aria-pressed={selected}
      aria-current={isToday ? "date" : undefined}
      className={cx(
        "relative flex min-h-[54px] w-full min-w-0 flex-col items-start gap-1 p-1 text-left focus-visible:z-20 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-accent sm:min-h-[96px] sm:p-2",
        heatClass(level),
        !inMonth && "opacity-40",
        selected && "z-10 shadow-[inset_0_0_0_2px_var(--color-ink),inset_0_0_0_4px_white]",
      )}
    >
      <span
        className={cx(
          "grid h-6 min-w-6 place-items-center rounded-full px-1 text-[13px] font-medium",
          isToday && (level === 4 ? "bg-white text-ink" : "bg-ink text-white"),
        )}
      >
        {Number(date.slice(8))}
      </span>
      {dues.slice(0, 2).map((e) => (
        <EventChip key={e.event_id} kind={e.kind} className="hidden sm:block">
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
