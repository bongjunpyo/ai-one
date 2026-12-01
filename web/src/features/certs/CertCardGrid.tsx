import type { CertCard } from "@/api/types";
import { Summary } from "@/components/ui/Chevron";
import { cx } from "@/lib/cx";
import { nextRoundText, relevanceStars, sourceChip } from "./format";

// 시안 D3(C46) 추천 카드 — 한 줄 5장 · 색 동그라미 아이콘 · 관련도 점 3개 · 과목 수 큰 숫자 · 종류 칩(+ 취득).
// 학과 소개 페이지가 안내한 자격 중 상세(시험과목 · 회차)가 있는 것만 카드로 — 나머지는 NoDetailList에 이름만(A6). 순서는 서버가 준 직무 관련도 순 그대로.
type Props = { cards: CertCard[]; selected: string | null; onSelect: (certId: string) => void; acquired?: Set<string> };

const COLORS = ["bg-c-teal", "bg-c-violet", "bg-c-orange", "bg-c-green", "bg-c-pink"];
const ICONS = [
  "M12 2a6 6 0 1 0 0 12 6 6 0 0 0 0-12z M8.5 13 7 22l5-3 5 3-1.5-9",
  "M12 3 2 8l10 5 10-5z M2 13l10 5 10-5 M2 17l10 5 10-5",
  "M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M18 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M6 15V9a4 4 0 0 1 4-4h4 M18 9v6a4 4 0 0 1-4 4h-4",
  "M4 4h7v7H4z M13 4h7v7h-7z M4 13h7v7H4z M13 13h7v7h-7z",
  "M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2z M4 21V5 M8 7h7",
];
const KIND_CHIP: Record<string, string> = { 국가공인: "bg-[#eeefff] text-[#5a62c9]", 민간: "bg-bg text-sub", 벤더: "bg-bg text-sub" };
export const svgIcon = (d: string, cls = "") => (
  <svg aria-hidden viewBox="0 0 24 24" className={cls} fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);
export const I_CAL = "M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4";

export function CertCardGrid({ cards, selected, onSelect, acquired }: Props) {
  const shown = cards.filter((c) => c.has_detail && c.cert_id);
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5">
      {shown.map((c, i) => {
        const on = c.cert_id === selected;
        const stars = relevanceStars(c.relevance);
        const chip = sourceChip(c.source);
        return (
          <button
            key={c.cert_id}
            type="button"
            aria-pressed={on}
            onClick={() => onSelect(c.cert_id!)}
            className={cx(
              "flex flex-col items-start gap-1 rounded-[30px] border-2 bg-panel p-5 text-left shadow-[10px_18px_50px_rgba(74,32,121,0.14)] transition-colors",
              "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
              on ? "border-accent" : "border-transparent hover:border-accent/40",
            )}
          >
            <span className="flex w-full items-center">
              <span className={cx("fd-ic", COLORS[i % COLORS.length])}>{svgIcon(ICONS[i % ICONS.length])}</span>
              <span role="img" aria-label={`관련도 ${stars}/3`} className="ml-auto flex gap-[3px]">
                {[0, 1, 2].map((k) => (
                  <i key={k} className={cx("size-2 rounded-full", k < stars ? "bg-accent" : "bg-[#e2dcf2]")} />
                ))}
              </span>
            </span>
            <span data-name className="mt-3 text-[17px] font-bold text-ink">
              {c.name}
            </span>
            {c.raw_name.replace(/\s/g, "") !== c.name.replace(/\s/g, "") && <span className="-mt-0.5 text-xs text-muted">학과 안내 표기: {c.raw_name}</span>}
            <span className="mt-0.5 flex flex-wrap items-center gap-1.5">
              <span className={cx("fd-chip", KIND_CHIP[chip] ?? "bg-accent-soft text-accent")}>{chip}</span>
              {c.cert_id && acquired?.has(c.cert_id) && <span className="fd-chip bg-good-soft text-good">취득</span>}
              {c.grade && <span className="text-xs text-sub">{c.grade}</span>}
            </span>
            {/* 「학과 안내 표기」 줄이 있는 카드만 아래 줄이 내려갔다(점검표 #14) — 아래 두 줄은 카드 바닥에 붙인다 */}
            <span className="mt-auto pt-2.5 text-ink" aria-label={`학과 과목 ${c.relevance.linked_courses} · 직무 과목 ${c.relevance.job_linked_courses}`}>
              <span className="fd-num text-[23px] font-bold leading-none tracking-tight">{c.relevance.linked_courses}</span>
              <span className="ml-1 text-[13px] font-medium">과목 · 직무 {c.relevance.job_linked_courses}</span>
            </span>
            <span className="mt-2.5 flex items-center gap-1.5 text-[12.5px] text-sub">
              {svgIcon(I_CAL, "size-3.5 text-faint")}
              {nextRoundText(c.next_round)}
            </span>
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
    <details className="fd-box group">
      <Summary className="text-[17px] font-bold text-ink">
        학과 안내 자격증 중 상세 정보 준비 중 <span className="fd-num text-accent">{rest.length}</span>개
      </Summary>
      <p className="mt-2 text-[13px] text-muted">학과 소개 페이지에 있지만 시험과목 · 회차 자료가 아직 없어요.</p>
      <ul aria-label="상세 정보 준비 중인 자격증" className="mt-3 flex flex-wrap gap-2">
        {rest.map((c) => (
          <li key={c.cert_id ?? c.raw_name} className="rounded-full border border-line bg-bg px-3.5 py-1.5 text-sm text-sub">
            {c.name}
          </li>
        ))}
      </ul>
    </details>
  );
}
