import { md } from "@/lib/calendar";
import { cx } from "@/lib/cx";
import { STATUS_LABEL, type Phase, type PhaseOption } from "./eventForm";

// 일정 추가 창(09a)의 회차 — 회차마다 필기 · 실기 한 줄씩(시험이 끝난 단계는 없음) + "회차 없이 날짜 직접 입력".
type Props = {
  options: PhaseOption[];
  value: { round_id: number; phase: Phase } | null;
  onChange: (o: PhaseOption | null) => void;
  nextYear: number;
  error?: string;
};

const span = (r: { start: string; end: string }) => (r.start === r.end ? md(r.start) : `${md(r.start)} ~ ${md(r.end)}`);

export function RoundPicker({ options, value, onChange, nextYear, error }: Props) {
  if (!options.length) return <p className="rounded-lg bg-bg px-3 py-2.5 text-[13px] text-muted">회차 정보가 없어요. 응시일을 직접 입력해 주세요.</p>;
  const on = (o: PhaseOption | null) => (o ? value?.round_id === o.round_id && value.phase === o.phase : value === null);
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1.5 text-[13px] font-medium text-muted">회차</legend>
      {[...options, null].map((o) => (
        <label
          key={o ? `${o.round_id}-${o.phase}` : "manual"}
          className={cx("flex cursor-pointer gap-3 rounded-xl p-3 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent", on(o) ? "border-[1.5px] border-accent" : "border border-line")}
        >
          <input type="radio" name="round" checked={on(o)} onChange={() => onChange(o)} className="mt-1 accent-accent" />
          {o ? (
            <span className="flex flex-col gap-0.5">
              <span className="flex flex-wrap items-center gap-1.5">
                <b className="text-sm text-ink">{o.label}</b>
                {(o.reg || o.exam) && (
                  <span className={cx("rounded px-1.5 text-[11px] font-bold", o.status === "open" ? "bg-accent-soft text-accent" : "bg-bg text-muted ring-1 ring-line")}>{STATUS_LABEL[o.status]}</span>
                )}
              </span>
              {(o.reg || o.exam) && (
                <span className="text-[12px] text-muted">{[o.reg && `접수 ${span(o.reg)}`, o.exam && `시험 ${span(o.exam)}`].filter(Boolean).join(" · ")}</span>
              )}
            </span>
          ) : (
            <b className="text-sm text-ink">회차 없이 날짜 직접 입력</b>
          )}
        </label>
      ))}
      {error && <p className="text-xs text-bad">{error}</p>}
      <p className="text-[12px] leading-[1.5] text-muted">
        시험이 끝나지 않은 회차만 보여요.{!options.some((o) => o.year >= nextYear) && ` ${nextYear}년 일정은 Q-Net 공고 전이에요.`}
      </p>
    </fieldset>
  );
}
