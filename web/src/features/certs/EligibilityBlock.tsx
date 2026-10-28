import { useId } from "react";
import type { Eligibility } from "@/api/types";

// Figma 04 응시 요건 — 판정이 아닌 안내(B1 · 제품 원칙 §2). Q-Net 원문 경로 전부와, 서비스 자료로 판정할 수 없는 경로는 "안내만".
const KIND: Record<Eligibility["paths"][number]["kind"], string> = {
  education: "학력", cert: "자격", experience: "실무경력", training: "훈련", competition: "대회", foreign: "외국",
};

export function EligibilityBlock({ e }: { e: Eligibility }) {
  const id = useId();
  const [url, checked] = (() => {
    const m = e.source.match(/^(\S+)\s*\((.+)\)$/);
    return m ? [m[1], m[2]] : [null, e.source];
  })();
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3 rounded-xl bg-bg p-4">
      <h3 id={id} className="font-bold text-accent">
        응시 요건
      </h3>
      <p className="text-sm leading-[1.6] text-ink">{e.summary}</p>
      {e.paths.length > 0 && (
        <details open className="text-sm">
          <summary className="cursor-pointer text-[13px] font-bold text-muted">응시 경로 {e.paths.length}개 (Q-Net 원문)</summary>
          <ul aria-label="응시 경로" className="mt-2 flex flex-col gap-1.5">
            {e.paths.map((p, i) => (
              <li key={i} className="flex gap-2 leading-[1.5]">
                <span className="mt-0.5 h-fit min-w-14 shrink-0 rounded bg-panel px-1.5 py-0.5 text-center text-[11px] font-bold text-muted ring-1 ring-line">{KIND[p.kind]}</span>
                <span className="text-ink">
                  {p.label}
                  {!p.judgeable && <span className="ml-1 text-[11px] text-muted">(안내만)</span>}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
      {e.definitions && e.definitions.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer text-[13px] font-bold text-muted">용어 정의 {e.definitions.length}개</summary>
          <ul className="mt-2 flex flex-col gap-1.5 text-[13px] leading-[1.6] text-muted">
            {e.definitions.map((d, i) => (
              <li key={i}>{d.text}</li>
            ))}
          </ul>
        </details>
      )}
      <p className="text-xs leading-[1.5] text-muted">
        {e.related_depts_text && <>관련 학과: {e.related_depts_text} · </>}학생별 응시 가능 여부는 판정하지 않아요 ·{" "}
        {url ? (
          <a href={url} target="_blank" rel="noreferrer" className="underline underline-offset-2">
            출처 Q-Net
          </a>
        ) : (
          "출처"
        )}{" "}
        ({checked})
      </p>
    </section>
  );
}
