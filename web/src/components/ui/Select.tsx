import { useId } from "react";
import { cx } from "@/lib/cx";

// 시안 D 선택칸 — 입력칸과 같은 모양. 접근성과 모바일 때문에 네이티브 <select>를 쓴다.
export type SelectOption = { value: string; label: string; group?: string; disabled?: boolean };

type Props = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  disabled?: boolean;
  hint?: string;
  error?: string;
  id?: string;
  className?: string;
};

export function Select({ label, value, onChange, options, placeholder, disabled, hint, error, id, className }: Props) {
  const auto = useId();
  const sid = id ?? auto;
  const groups = [...new Set(options.map((o) => o.group ?? ""))];
  const opt = (o: SelectOption) => (
    <option key={o.value} value={o.value} disabled={o.disabled}>
      {o.label}
    </option>
  );
  return (
    <div className={cx("flex flex-col gap-2", className)}>
      <label htmlFor={sid} className="text-sm font-bold text-navy">
        {label}
      </label>
      <div className="relative">
        <select
          id={sid}
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error || hint ? `${sid}-msg` : undefined}
          className={cx(
            "h-[52px] w-full appearance-none rounded-xl border bg-panel pl-[18px] pr-11 text-[15px] text-ink shadow-soft",
            "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent disabled:bg-bg disabled:text-muted disabled:shadow-none",
            error ? "border-bad" : "border-line",
          )}
        >
          {placeholder !== undefined && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {groups.length > 1
            ? groups.map((g) => (
                <optgroup key={g} label={g || "기타"}>
                  {options.filter((o) => (o.group ?? "") === g).map(opt)}
                </optgroup>
              ))
            : options.map(opt)}
        </select>
        <svg aria-hidden viewBox="0 0 24 24" className="pointer-events-none absolute right-4 top-1/2 size-4 -translate-y-1/2 text-sub" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="m6 9 6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </div>
      {(error || hint) && (
        <p id={`${sid}-msg`} className={cx("text-[13px] leading-relaxed", error ? "font-medium text-bad" : "text-muted")}>
          {error ?? hint}
        </p>
      )}
    </div>
  );
}
