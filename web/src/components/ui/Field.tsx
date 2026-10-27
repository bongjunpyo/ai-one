import { useId, type ReactNode } from "react";
import { cx } from "@/lib/cx";

// Figma Input — 라벨 + 입력 + 안내/오류 한 줄. 입력 요소는 children이 그리고(타입·autocomplete가 칸마다 달라서), 모양·접근성 속성은 여기서 준다.
export type FieldInputProps = { id: string; className: string; "aria-invalid"?: boolean; "aria-describedby"?: string };

type Props = { id: string; label: string; hint?: string; error?: string; className?: string; children: (p: FieldInputProps) => ReactNode };

export function Field({ id, label, hint, error, className, children }: Props) {
  const msgId = useId();
  const msg = error ?? hint;
  return (
    <div className={cx("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className="text-[13px] font-medium text-muted">
        {label}
      </label>
      {children({
        id,
        className: cx(
          "h-11 rounded-lg border bg-panel px-3.5 text-[15px] text-ink placeholder:text-muted/70",
          "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent read-only:bg-bg",
          error ? "border-bad" : "border-line",
        ),
        "aria-invalid": error ? true : undefined,
        "aria-describedby": msg ? msgId : undefined,
      })}
      {msg && (
        <p id={msgId} className={cx("text-xs", error ? "text-bad" : "text-muted")}>
          {msg}
        </p>
      )}
    </div>
  );
}
