import type { CertCard } from "@/api/types";
import { cx } from "@/lib/cx";
import { nextRoundText, relevanceStars, sourceChip } from "./format";

// Figma 04 카드 · CertCard(5:109). 학과 소개 페이지가 안내한 자격 중 상세(시험과목 · 회차)가 있는 것만 카드로 —
// 나머지는 NoDetailList에 이름만(A6: 전부 보여 주되 누를 수 없게). 순서는 서버가 준 직무 관련도 순 그대로.
type Props = { cards: CertCard[]; selected: string | null; onSelect: (certId: string) => void };

export function CertCardGrid({ cards, selected, onSelect }: Props) {
  const shown = cards.filter((c) => c.has_detail && c.cert_id);
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {shown.map((c) => {
        const on = c.cert_id === selected;
        const stars = relevanceStars(c.relevance);
        return (
          <button
            key={c.cert_id}
            type="button"
            aria-pressed={on}
            onClick={() => onSelect(c.cert_id!)}
            className={cx(
              "flex flex-col items-start gap-1.5 rounded-xl border-[1.5px] p-4 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
              on ? "border-accent bg-accent-soft" : "border-line bg-panel hover:border-accent/50",
            )}
          >
            <span className={cx("rounded-full px-2 py-0.5 text-[11px] font-bold text-accent", on ? "bg-panel" : "bg-accent-soft")}>{sourceChip(c.source)}</span>
            <span data-name className="text-[17px] font-bold text-ink">
              {c.name}
            </span>
            {c.raw_name.replace(/\s/g, "") !== c.name.replace(/\s/g, "") && <span className="-mt-1 text-xs text-muted">학과 안내 표기: {c.raw_name}</span>}
            <span className="text-[13px] text-muted">
              {c.grade ? `${c.grade} · ` : ""}직무 과목 {c.relevance.job_linked_courses} · 학과 과목 {c.relevance.linked_courses}
            </span>
            <span className="text-[13px] font-bold text-accent">
              관련도{" "}
              <span role="img" aria-label={`관련도 ${stars}/3`}>
                {"★".repeat(stars)}
                <span className="text-line">{"★".repeat(3 - stars)}</span>
              </span>
            </span>
            <span className="text-xs text-muted">{nextRoundText(c.next_round)}</span>
          </button>
        );
      })}
    </div>
  );
}

export function NoDetailList({ cards }: { cards: CertCard[] }) {
  const rest = cards.filter((c) => !c.has_detail || !c.cert_id);
  if (!rest.length) return null;
  return (
    <details className="rounded-2xl border border-line bg-panel p-5">
      <summary className="cursor-pointer font-bold text-ink">
        학과 안내 자격증 중 상세 정보 준비 중 <span className="text-muted">{rest.length}개</span>
      </summary>
      <p className="mt-2 text-[13px] text-muted">학과 소개 페이지에 있지만 시험과목 · 회차 자료가 아직 없어요.</p>
      <ul aria-label="상세 정보 준비 중인 자격증" className="mt-3 flex flex-wrap gap-2">
        {rest.map((c) => (
          <li key={c.cert_id ?? c.raw_name} className="rounded-lg border border-line bg-bg px-3 py-1.5 text-sm text-muted">
            {c.name}
          </li>
        ))}
      </ul>
    </details>
  );
}
