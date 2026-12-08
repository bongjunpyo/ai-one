import type { ChatSource } from "@/api/types";
import { svgIcon } from "@/features/certs/CertCardGrid";

// 시안 12c — 답 아래 출처. [번호]는 1부터(명세: [1] = sources[0]). 제목은 원문(새 탭), 학사일정은 주소가 없어 기간만.
export const SOURCE_LABEL: Record<ChatSource["source"], string> = { notice: "공지", academic: "학사", scholarship: "장학", jobs: "취업", schedule: "일정" };
const I_EXT = "M14 4h6v6 M20 4l-9 9 M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5";

// 날짜 표기 규칙(점검표 #22) — 연도까지 쓰면 2026.11.10 · 같은 해 안에서는 11.16 (월) · 시각이 붙는 기록은 11월 1일 18:05
const dot = (iso: string) => iso.replaceAll("-", ".");
export const sourceDate = (s: ChatSource) =>
  s.period ? (s.period.start === s.period.end ? dot(s.period.start) : `${dot(s.period.start)} ~ ${dot(s.period.end)}`) : s.posted_on ? dot(s.posted_on) : "";

export function SourceList({ sources }: { sources: ChatSource[] }) {
  return (
    <div className="mt-2.5 border-t border-[#f0edf5] pt-2">
      <p className="text-xs text-muted">출처</p>
      <ol aria-label="출처" className="mt-0.5 flex flex-col">
        {sources.map((s, i) => (
          <li key={`${s.title}-${i}`} className="grid grid-cols-[22px_1fr] gap-x-1.5 py-1.5 text-[13px]">
            <span className="fd-num pt-px text-xs font-semibold text-muted">[{i + 1}]</span>
            <span className="min-w-0">
              {s.url ? (
                <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-start gap-1 font-bold text-ink hover:text-accent hover:underline">
                  <span>{s.title}</span>
                  <span className="flex h-[1lh] shrink-0 items-center text-muted">{svgIcon(I_EXT, "size-3.5")}</span>
                  <span className="sr-only">(새 탭)</span>
                </a>
              ) : (
                <b className="font-bold text-ink">{s.title}</b>
              )}
              <span className="mt-0.5 flex items-center gap-1.5 text-[11.5px] text-muted">
                <span className="inline-flex h-[18px] items-center rounded-full bg-lav px-[7px] text-[11px] font-bold text-navy">{SOURCE_LABEL[s.source]}</span>
                <span className="fd-num font-medium">{sourceDate(s)}</span>
              </span>
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}
