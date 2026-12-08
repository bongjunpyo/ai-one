import type { ReactNode } from "react";
import type { CalendarEvent } from "@/api/types";
import { cx } from "@/lib/cx";

// 시안 D4(C46) 일정 칩 — 흰 바탕에 보라 글자(자격증 응시일) / 주황 글자(프로젝트 마감일). 진한 칸 위에서도 보이게 그림자.
export function EventChip({ kind, children, className }: { kind: CalendarEvent["kind"]; children: ReactNode; className?: string }) {
  return (
    <span
      title={typeof children === "string" ? children : undefined}
      className={cx(
        // 칸이 좁으면 「캡스톤···」처럼 세 글자만 보였다(점검표 #40) — 두 줄까지 보이고 그 뒤는 줄임. 작은 칩이라 낱말 안에서도 끊는다
        "line-clamp-2 max-w-full rounded-md bg-panel px-1.5 py-[3px] text-[11.5px] font-medium leading-[1.3] shadow-[0_1px_4px_rgba(74,32,121,0.12)] [overflow-wrap:anywhere]",
        kind === "cert" ? "text-accent" : "text-project",
        className,
      )}
    >
      {children}
    </span>
  );
}

export const dotClass = (kind: CalendarEvent["kind"]) => (kind === "cert" ? "bg-accent" : "bg-project");
