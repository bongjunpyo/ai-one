import { useState } from "react";
import { Link } from "react-router";
import type { CertDetail } from "@/api/types";
import { cx } from "@/lib/cx";
import { singleStage } from "@/lib/stages";
import { EligibilityBlock } from "./EligibilityBlock";
import { defaultRound, issuerOf, qnetUrl, sourceKind } from "./format";
import { RoundsBlock } from "./RoundsBlock";
import { SubjectsBlock } from "./SubjectsBlock";

// 시안 D3(C46) · Figma 04 상세 — 카드 아래 전체 폭, 보라 2px 테두리. 머리(종류 · 발급기관 · 연 n회 · 큐넷 · 캘린더에 추가) · 자격 단계 · 응시 요건 · 시험 과목 · 접수 일정.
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
    <section className="rounded-[22px] border-2 border-accent bg-panel p-5 shadow-box sm:px-[30px] sm:py-7">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-[26px] font-bold text-ink sm:text-[30px]">{d.name}</h2>
          <p className="mt-1 text-[15px] text-sub">{sub}</p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          {qnet && (
            <a
              href={qnet}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-11 items-center rounded-full border border-[#ddd] bg-panel px-5 text-sm font-medium text-ink hover:border-accent hover:text-accent focus-visible:outline-2 focus-visible:outline-accent"
            >
              큐넷 바로가기
            </a>
          )}
          <Link to={calendar} className="inline-flex h-11 items-center gap-2 rounded-full bg-accent px-5 text-sm font-bold text-white shadow-lift hover:bg-accent/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
            <svg aria-hidden viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round"><path d="M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4" /></svg>
            캘린더에 추가
          </Link>
        </div>
      </div>

      {d.ladder && d.ladder.length > 0 && (
        <div className="mt-[18px] flex flex-wrap items-center gap-2.5 text-sm">
          <span className="mr-1 text-sm text-muted">자격 단계</span>
          {/* 좁은 화면에서 칩이 쌓이면 둘째부터 → 만큼 밀렸다(점검표 #17) — sm 미만은 세로 목록 + ↓ */}
          <ol aria-label="자격 단계" className="flex flex-col items-start gap-1 sm:flex-row sm:flex-wrap sm:items-center sm:gap-2">
            {d.ladder.map((l, i) => {
              const cur = l.cert_id === d.cert_id;
              return (
                <li key={l.cert_id} className="flex flex-col items-start gap-1 sm:flex-row sm:items-center sm:gap-2">
                  {i > 0 && (
                    <span aria-hidden className="text-faint">
                      <span className="pl-5 sm:hidden">↓</span>
                      <span className="max-sm:hidden">→</span>
                    </span>
                  )}
                  <button
                    type="button"
                    aria-current={cur ? "true" : undefined}
                    disabled={cur}
                    onClick={() => onLadder(l.cert_id)}
                    className={cx(
                      "inline-flex h-9 items-center rounded-full px-4 focus-visible:outline-2 focus-visible:outline-accent",
                      cur ? "bg-accent font-bold text-white" : "border border-line bg-panel font-medium text-ink hover:border-accent",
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

      <div className="mt-6 grid items-start gap-[18px] lg:grid-cols-3">
        <EligibilityBlock e={d.eligibility} />
        <SubjectsBlock subjects={d.subjects} loggedIn={loggedIn} />
        <RoundsBlock rounds={d.rounds} selected={round} onSelect={setRoundId} today={today} single={singleStage(d, d.rounds)} score={d.kind === "score"} />
      </div>
    </section>
  );
}
