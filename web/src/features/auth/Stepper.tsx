import { cx } from "@/lib/cx";

// 가입(06a~06c) · 비밀번호 재설정(07)의 단계 표시. step은 1부터.
export function Stepper({ steps, step, label }: { steps: readonly string[]; step: number; label: string }) {
  return (
    <ol aria-label={label} className="flex items-center gap-2 text-[13px]">
      {steps.map((name, i) => {
        const n = i + 1;
        const done = n < step;
        const cur = n === step;
        return (
          <li key={name} aria-current={cur ? "step" : undefined} className="flex items-center gap-2">
            {i > 0 && <span aria-hidden className={cx("h-0.5 w-5 rounded sm:w-7", n <= step ? "bg-accent" : "bg-line")} />}
            <span className={cx("grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold", done || cur ? "bg-accent text-white" : "bg-bg text-muted")}>
              {done ? <CheckIcon className="size-3.5" /> : n}
            </span>
            {/* 좁은 화면에선 지금 단계 이름만 */}
            <span className={cx(cur ? "font-bold text-ink" : "hidden text-muted sm:inline", done && "sm:font-medium sm:text-ink")}>
              {name}
              {done && <span className="sr-only"> (완료)</span>}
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
