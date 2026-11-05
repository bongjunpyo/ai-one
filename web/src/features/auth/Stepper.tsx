import { cx } from "@/lib/cx";

// 시안 D(C43) 가입(06a~06c) · 비밀번호 재설정(07)의 단계 표시 — 흰 알약 칸 · 번호 동그라미, 지금 단계는 보라 테두리. step은 1부터.
export function Stepper({ steps, step, label }: { steps: readonly string[]; step: number; label: string }) {
  return (
    <ol aria-label={label} className="flex flex-wrap items-center gap-2 sm:gap-3">
      {steps.map((name, i) => {
        const n = i + 1;
        const done = n < step;
        const cur = n === step;
        return (
          <li key={name} aria-current={cur ? "step" : undefined} className="flex items-center gap-2 sm:gap-3">
            {i > 0 && <span aria-hidden className={cx("h-0.5 w-5 rounded sm:w-[34px]", n <= step ? "bg-navy" : "bg-line-strong")} />}
            <span
              className={cx(
                "flex h-10 items-center gap-2 rounded-full bg-panel pl-1.5 pr-3 text-[14px] shadow-soft sm:h-[46px] sm:gap-2.5 sm:pl-2 sm:pr-5 sm:text-[15px]",
                cur ? "font-bold text-accent shadow-[0_0_0_2px_var(--color-accent),0_10px_26px_rgba(91,63,209,0.18)]" : "font-medium text-sub",
              )}
            >
              <span
                className={cx(
                  "fd-num grid size-[26px] shrink-0 place-items-center rounded-full text-[13px] font-bold sm:size-[30px] sm:text-sm",
                  done ? "bg-navy text-white" : cur ? "bg-accent text-white" : "bg-lav text-navy",
                )}
              >
                {done ? <CheckIcon className="size-4" /> : n}
              </span>
              {/* 좁은 화면에선 지금 단계 이름만 */}
              <span className={cx(!cur && "hidden sm:inline")}>
                {name}
                {done && <span className="sr-only sm:not-sr-only"> (완료)</span>}
              </span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

const CheckIcon = ({ className }: { className?: string }) => (
  <svg aria-hidden viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="3">
    <path d="m5 12 5 5 9-10" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
