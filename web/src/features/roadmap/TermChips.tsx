import type { Term } from "@/api/types";
import { cx } from "@/lib/cx";

// 시안 D2 학기별 로드맵 — 학년마다 묶고, 칩에 과목 수 · 학점(직무를 골랐으면 직무 학점도).
type Props = { terms: Term[]; selected: string; withJob: boolean; onSelect: (term: string) => void };

export function TermChips({ terms, selected, withJob, onSelect }: Props) {
  const years = [...new Set(terms.map((t) => t.year))];
  return (
    <div className="grid gap-4 sm:grid-cols-[repeat(auto-fit,minmax(240px,1fr))]">
      {years.map((y) => (
        <div key={y} className="rounded-[18px] bg-bg p-4">
          <p className="mb-3 ml-1 text-sm font-medium text-sub">{y}학년</p>
          <div className="grid grid-cols-2 gap-2.5">
            {terms
              .filter((t) => t.year === y)
              .map((t) => {
                const on = t.term === selected;
                const label = `${t.courses.length}과목 · ${t.credits}학점`;
                return (
                  <button
                    key={t.term}
                    type="button"
                    aria-pressed={on}
                    aria-label={`${t.term} ${label}${withJob ? ` · 직무 ${t.job_credits}학점` : ""}`}
                    onClick={() => onSelect(t.term)}
                    className={cx(
                      "flex flex-col items-center gap-1 rounded-2xl border px-2 py-4 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
                      on ? "border-accent bg-accent text-white shadow-[0_10px_26px_rgba(91,63,209,0.32)]" : "border-line bg-panel text-ink shadow-soft hover:border-accent/50",
                    )}
                  >
                    <span className="fd-num text-2xl font-bold leading-tight">{t.term}</span>
                    <span className={cx("text-[13px]", on ? "text-white/85" : "text-sub")}>{label}</span>
                    {withJob && (
                      <span className={cx("text-[13px] font-bold", on ? "text-white" : t.job_credits ? "text-navy" : "text-muted")}>직무 {t.job_credits}학점</span>
                    )}
                  </button>
                );
              })}
          </div>
        </div>
      ))}
    </div>
  );
}
