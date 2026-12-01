import { useId } from "react";
import type { Eligibility } from "@/api/types";
import { Summary } from "@/components/ui/Chevron";

// Figma 04 응시 요건 — 판정이 아닌 안내(B1 · 제품 원칙 §2). Q-Net 원문 경로 전부와, 서비스 자료로 판정할 수 없는 경로는 "안내만".
const KIND: Record<Eligibility["paths"][number]["kind"], string> = {
  education: "학력", cert: "자격", experience: "실무경력", training: "훈련", competition: "대회", foreign: "외국",
};

export function EligibilityBlock({ e }: { e: Eligibility }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="fd-inbox flex flex-col gap-3">
      <h3 id={id} className="text-[19px] font-bold text-accent">
        응시 요건
      </h3>
      <p className="text-[14.5px] leading-[1.7] text-ink">{e.summary}</p>
      {e.paths.length > 0 && (
        <details open className="group text-sm">
          <Summary className="text-sm font-bold text-navy">응시 경로 {e.paths.length}개 (Q-Net 원문)</Summary>
          <ul aria-label="응시 경로" className="mt-2.5 flex flex-col gap-1.5">
            {e.paths.map((p, i) => (
              <li key={i} className="flex gap-2.5 rounded-xl bg-panel px-3 py-2.5 text-[13.5px] leading-[1.55]">
                <span className="mt-px inline-flex h-6 w-[72px] shrink-0 items-center justify-center rounded-full bg-panel text-xs font-bold text-sub shadow-[inset_0_0_0_1px_#d9d5e6]">{KIND[p.kind]}</span>
                <span className="text-ink">
                  {p.label}
                  {!p.judgeable && <span className="ml-1 text-xs text-muted">(안내만)</span>}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {e.definitions && e.definitions.length > 0 && (
        <details className="group text-sm">
          <Summary className="text-sm font-bold text-navy">용어 정의 {e.definitions.length}개</Summary>
          <ul className="mt-2 flex flex-col gap-1.5 text-[13px] leading-[1.6] text-muted">
            {e.definitions.map((d, i) => (
              <li key={i}>{d.text}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
