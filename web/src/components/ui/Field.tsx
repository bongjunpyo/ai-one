import { useId, type ReactNode } from "react";
import { cx } from "@/lib/cx";

// 시안 D 입력칸 — 남색 굵은 라벨 + 둥근 흰 칸(그림자) + 안내/오류 한 줄. 입력 요소는 children이 그리고(타입·autocomplete가 칸마다 달라서), 모양·접근성 속성은 여기서 준다.
export type FieldInputProps = { id: string; className: string; "aria-invalid"?: boolean; "aria-describedby"?: string };

type Props = { id: string; label: string; hint?: string; error?: string; className?: string; children: (p: FieldInputProps) => ReactNode };

export function Field({ id, label, hint, error, className, children }: Props) {
  const msgId = useId();
  const msg = error ?? hint;
  return (
    <div className={cx("flex flex-col gap-2", className)}>
      <label htmlFor={id} className="text-sm font-bold text-navy">
        {label}
      </label>
      {children({
        id,
        className: cx(
          "h-[52px] rounded-xl border bg-panel px-[18px] text-[15px] text-ink shadow-soft placeholder:text-faint",
          "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent read-only:bg-bg read-only:text-sub read-only:shadow-none",
          error ? "border-bad ring-3 ring-bad/10" : "border-line",
        ),
        "aria-invalid": error ? true : undefined,
        "aria-describedby": msg ? msgId : undefined,
      })}
      {msg && (
        <p id={msgId} className={cx("text-[13px] leading-relaxed", error ? "font-medium text-bad" : "text-muted")}>
          {msg}
        </p>
      )}
    </div>
  );
}
