import { useState } from "react";
import { Link } from "react-router";
import type { CertDetail } from "@/api/types";
import { cx } from "@/lib/cx";
import { singleStage } from "@/lib/stages";
import { EligibilityBlock } from "./EligibilityBlock";
import { defaultRound, issuerOf, qnetUrl, sourceKind } from "./format";
import { RoundsBlock } from "./RoundsBlock";
import { SubjectsBlock } from "./SubjectsBlock";

// Figma 04 상세 — 카드 아래 전체 폭. 머리(종류 · 발급기관 · 연 n회 · 큐넷 · 캘린더에 추가) · 자격 단계 · 응시 요건 · 시험 과목 · 접수 일정.
type Props = {
  detail: CertDetail;
  /** 로그인 전이면 시험과목의 "이 학과 관련 과목" 자리에 로그인 안내(#57) */
  loggedIn: boolean;
  onLadder: (certId: string) => void;
  today?: string;
};

export function CertDetailPanel({ detail: d, loggedIn, onLadder, today = new Date().toISOString().slice(0, 10) }: Props) {
  const [roundId, setRoundId] = useState<number | null>(null);
  const round = d.rounds.find((r) => r.round_id === roundId) ?? defaultRound(d.rounds);
  const latestYear = Math.max(0, ...d.rounds.map((r) => r.impl_year));
  const perYear = d.rounds.filter((r) => r.impl_year === latestYear).length;
  const issuer = issuerOf(d.issuer, d.source);
  const sub = [sourceKind(d.source), issuer, perYear ? `연 ${perYear}회 시행` : null].filter(Boolean).join(" · ");
  const qnet = qnetUrl(d.cert_id, d.source);
  const calendar = `/calendar?${new URLSearchParams({ add: "cert", cert_id: d.cert_id, ...(round ? { round_id: String(round.round_id) } : {}) })}`;

  return (
    <section className="rounded-2xl border-[1.5px] border-accent bg-panel p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-ink">{d.name}</h2>
          <p className="mt-1 text-sm text-muted">{sub}</p>
        </div>
        <div className="flex gap-2">
          {qnet && (
            <a
              href={qnet}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-9 items-center rounded-lg border border-line bg-panel px-3.5 text-sm font-bold text-ink hover:bg-bg focus-visible:outline-2 focus-visible:outline-accent"
            >
              큐넷 바로가기
            </a>
          )}
          <Link to={calendar} className="inline-flex h-9 items-center rounded-lg bg-accent px-3.5 text-sm font-bold text-white hover:bg-accent/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
            캘린더에 추가
          </Link>
        </div>
      </div>

      {d.ladder && d.ladder.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-2 text-sm">
          <span className="mr-1 text-[13px] text-muted">자격 단계</span>
          <ol aria-label="자격 단계" className="flex flex-wrap items-center gap-2">
            {d.ladder.map((l, i) => {
              const cur = l.cert_id === d.cert_id;
              return (
                <li key={l.cert_id} className="flex items-center gap-2">
                  {i > 0 && <span aria-hidden className="text-muted">→</span>}
                  <button
                    type="button"
                    aria-current={cur ? "true" : undefined}
                    disabled={cur}
                    onClick={() => onLadder(l.cert_id)}
                    className={cx(
                      "rounded-full px-3 py-1 focus-visible:outline-2 focus-visible:outline-accent",
                      cur ? "bg-accent font-bold text-white" : "border border-line text-ink hover:border-accent",
                    )}
                  >
                    {l.grade} · {l.name}
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
      )}

      <div className="mt-5 grid gap-4 lg:grid-cols-3">
        <EligibilityBlock e={d.eligibility} />
        <SubjectsBlock subjects={d.subjects} loggedIn={loggedIn} />
        <RoundsBlock rounds={d.rounds} selected={round} onSelect={setRoundId} today={today} single={singleStage(d, d.rounds)} score={d.kind === "score"} />
      </div>
    </section>
  );
}
