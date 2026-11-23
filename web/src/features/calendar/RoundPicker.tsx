import { md } from "@/lib/calendar";
import { cx } from "@/lib/cx";
import { STATUS_LABEL, type Phase, type PhaseOption } from "./eventForm";

// 일정 추가 창(09a)의 회차 — 접수가 남은 회차(upcoming=true)를 필기 · 실기 한 줄씩(시험이 끝난 단계는 없음) + "회차 없이 날짜 직접 입력".
// missed = 자격증 화면에서 넘어온 회차가 목록에 없음(접수가 끝남 — jp #66 리뷰)
type Props = {
  options: PhaseOption[];
  value: { round_id: number; phase: Phase } | null;
  onChange: (o: PhaseOption | null) => void;
  nextYear: number;
  missed?: boolean;
  error?: string;
};

const span = (r: { start: string; end: string }) => (r.start === r.end ? md(r.start) : `${md(r.start)} ~ ${md(r.end)}`);

const notice = "rounded-lg bg-bg px-3 py-2.5 text-[13px] text-muted";

export function RoundPicker({ options, value, onChange, nextYear, missed, error }: Props) {
  if (!options.length) return <p className={notice}>{missed ? "접수가 끝난 회차예요." : "접수가 남은 회차가 없어요."} 응시일을 직접 입력해 주세요.</p>;
  const on = (o: PhaseOption | null) => (o ? value?.round_id === o.round_id && value.phase === o.phase : value === null);
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-2 text-sm font-bold text-navy">회차</legend>
      {missed && <p className={notice}>자격증 화면에서 고른 회차는 접수가 끝났어요. 다른 회차를 고르거나 응시일을 직접 입력해 주세요.</p>}
      {[...options, null].map((o) => (
        <label
          key={o ? `${o.round_id}-${o.phase}` : "manual"}
          className={cx("flex cursor-pointer gap-3 rounded-[14px] px-4 py-3.5 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent", on(o) ? "border-2 border-accent bg-sky-1" : "border border-line bg-panel")}
        >
          <input type="radio" name="round" checked={on(o)} onChange={() => onChange(o)} className="mt-1 size-[18px] accent-accent" />
          {o ? (
            <span className="flex flex-col gap-0.5">
              <span className="flex flex-wrap items-center gap-1.5">
                <b className="text-[15px] text-ink">{o.label}</b>
                {(o.reg || o.exam) && (
                  <span className={cx("fd-chip", o.status === "open" ? "bg-accent-soft text-accent" : "bg-bg text-sub")}>{STATUS_LABEL[o.status]}</span>
                )}
              </span>
              {(o.reg || o.exam) && (
                <span className="fd-num text-[13px] font-medium text-muted">{[o.reg && `접수 ${span(o.reg)}`, o.exam && `시험 ${span(o.exam)}`].filter(Boolean).join(" · ")}</span>
              )}
            </span>
          ) : (
            <b className="text-[15px] text-ink">회차 없이 날짜 직접 입력</b>
          )}
        </label>
      ))}
      {error && <p className="text-xs text-bad">{error}</p>}
      <p className="text-[13px] leading-[1.5] text-muted">
        접수가 남은 회차만 보여요.{!options.some((o) => o.year >= nextYear) && ` ${nextYear}년 일정은 Q-Net 공고 전이에요.`}
      </p>
    </fieldset>
  );
}
