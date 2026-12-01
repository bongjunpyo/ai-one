import type { ReactNode } from "react";
import { cx } from "@/lib/cx";

// 펼침 표시 하나로 — 접히면 아래(∨), 펴지면 위(∧). 자격증의 <details>(브라우저 기본 ▶)와 로드맵 학기 미정(SVG 꺾쇠)이 달랐다(점검표 #20).
export function Chevron({ open, className }: { open?: boolean; className?: string }) {
  return (
    <svg
      aria-hidden
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cx("size-5 shrink-0 text-sub transition-transform", open && "rotate-180", className)}
    >
      <path d="M6 9l6 6 6-6" />
    </svg>
  );
}

/**
 * <details> 안의 <summary> — 기본 ▶ 대신 Chevron, 글자는 한 덩어리로 줄바꿈(둘째 줄이 ▶ 아래에서 시작하지 않게, #18).
 * 부모 <details>에 `group` 클래스를 줘야 펴졌을 때 꺾쇠가 돈다.
 */
export function Summary({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <summary className={cx("flex cursor-pointer list-none items-start gap-1.5 [&::-webkit-details-marker]:hidden", className)}>
      <span className="min-w-0">{children}</span>
      <span className="flex h-[1lh] items-center">
        <Chevron className="group-open:rotate-180" />
      </span>
    </summary>
  );
}
