import type { ReactNode } from "react";
import type { CalendarEvent } from "@/api/types";
import { cx } from "@/lib/cx";

// Figma EventChip(7:141) — 자격증 응시일(accent) / 프로젝트 마감일(project). 진한 칸 위에서도 보이게 흰 테두리.
export function EventChip({ kind, children, className }: { kind: CalendarEvent["kind"]; children: ReactNode; className?: string }) {
  return (
    <span
      className={cx(
        "block max-w-full truncate rounded px-1.5 py-0.5 text-[11px] font-bold leading-[1.4] text-white ring-1 ring-white/70",
        kind === "cert" ? "bg-accent" : "bg-project",
        className,
      )}
    >
      {children}
    </span>
  );
}

export const dotClass = (kind: CalendarEvent["kind"]) => (kind === "cert" ? "bg-accent" : "bg-project");
