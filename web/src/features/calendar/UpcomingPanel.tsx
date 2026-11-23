import { useId } from "react";
import { useEvents } from "@/api/queries";
import { addDays, daysBetween, md, weekday } from "@/lib/calendar";
import { cx } from "@/lib/cx";
import { singleStage } from "@/lib/stages";
import { roundText } from "./DayPanel";

// 시안 D4(C46) "다가오는 일정" — 오늘부터 91일 안의 응시일 · 마감일을 가까운 순으로(GET /me/events는 한 번에 최대 92일).
// 누르면 그 날짜가 있는 달로 가서 그날을 고른다. 새 API 없이 기존 일정 조회만 쓴다.
const RANGE = 91;
const SHOWN = 5;

export function UpcomingPanel({ today, onPick }: { today: string; onPick: (date: string) => void }) {
  const id = useId();
  const q = useEvents({ from: today, to: addDays(today, RANGE) });
  const list = (q.data?.events ?? [])
    .filter((e) => e.key_date && e.key_date >= today)
    .sort((a, b) => a.key_date!.localeCompare(b.key_date!));
  return (
    <section aria-labelledby={id} className="fd-box flex flex-col gap-1">
      <div className="flex items-baseline gap-2">
        <h2 id={id} className="fd-h2">
          다가오는 일정
        </h2>
        {list.length > 0 && <span className="ml-auto text-sm text-ink">{list.length}건</span>}
      </div>
      {q.isPending ? (
        <p className="py-3 text-sm text-muted">불러오는 중이에요</p>
      ) : list.length === 0 ? (
        <p className="py-3 text-sm text-muted">앞으로 {RANGE + 1}일 안에 응시일 · 마감일이 없어요.</p>
      ) : (
        <ul aria-label="다가오는 일정" className="flex flex-col divide-y divide-[#f0edf5]">
          {list.slice(0, SHOWN).map((e) => {
            const left = daysBetween(today, e.key_date!);
            const sub = e.kind === "project" ? "프로젝트" : e.round ? roundText(e.round, singleStage(e.cert)) : "회차 없이 직접 입력";
            return (
              <li key={e.event_id}>
                <button
                  type="button"
                  onClick={() => onPick(e.key_date!)}
                  className="grid w-full grid-cols-[56px_1fr_auto] items-center gap-x-2.5 gap-y-1 py-3.5 text-left focus-visible:outline-2 focus-visible:outline-accent"
                >
                  <span className={cx("fd-num text-sm font-bold", left <= 30 ? "text-accent" : "text-faint")}>{left === 0 ? "D-day" : `D-${left}`}</span>
                  <span className="truncate text-[15.5px] font-medium text-ink">{e.title}</span>
                  <span aria-hidden className="text-lg text-ink">
                    ›
                  </span>
                  <span className="col-start-2 col-end-4 flex items-center gap-1.5 text-[13px] text-sub">
                    <svg aria-hidden viewBox="0 0 24 24" className="size-3.5 text-faint" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4" />
                    </svg>
                    {md(e.key_date!)} ({weekday(e.key_date!)}) · {sub}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
