import type { Term } from "@/api/types";
import { cx } from "@/lib/cx";

// Figma 03a 학기별 로드맵 · SemesterChip(5:96). 학년마다 묶고, 칩에 과목 수 · 학점(직무를 골랐으면 직무 학점도).
type Props = { terms: Term[]; selected: string; withJob: boolean; onSelect: (term: string) => void };

export function TermChips({ terms, selected, withJob, onSelect }: Props) {
  const years = [...new Set(terms.map((t) => t.year))];
  return (
    <div className="grid gap-3 sm:grid-cols-[repeat(auto-fit,minmax(220px,1fr))]">
      {years.map((y) => (
        <div key={y} className="rounded-xl bg-bg p-3">
          <p className="mb-2 text-[13px] font-bold text-muted">{y}학년</p>
          <div className="grid grid-cols-2 gap-2">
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
                      "flex flex-col items-center gap-0.5 rounded-lg border px-2 py-3 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
                      on ? "border-accent bg-accent text-white" : "border-line bg-panel text-ink hover:border-accent/50",
                    )}
                  >
                    <span className="text-lg font-bold">{t.term}</span>
                    <span className={cx("text-xs", on ? "text-white/85" : "text-muted")}>{label}</span>
                    {withJob && (
                      <span className={cx("text-[11px] font-bold", on ? "text-white" : t.job_credits ? "text-accent" : "text-muted")}>직무 {t.job_credits}학점</span>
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
