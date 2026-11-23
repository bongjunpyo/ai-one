import type { ReactNode } from "react";
import type { CalendarEvent } from "@/api/types";
import { cx } from "@/lib/cx";

// 시안 D4(C46) 일정 칩 — 흰 바탕에 보라 글자(자격증 응시일) / 주황 글자(프로젝트 마감일). 진한 칸 위에서도 보이게 그림자.
export function EventChip({ kind, children, className }: { kind: CalendarEvent["kind"]; children: ReactNode; className?: string }) {
  return (
    <span
      className={cx(
        "block h-[22px] max-w-full truncate rounded-md bg-panel px-1.5 text-[11.5px] font-medium leading-[22px] shadow-[0_1px_4px_rgba(74,32,121,0.12)]",
        kind === "cert" ? "text-accent" : "text-project",
        className,
      )}
    >
      {children}
    </span>
  );
}

export const dotClass = (kind: CalendarEvent["kind"]) => (kind === "cert" ? "bg-accent" : "bg-project");
