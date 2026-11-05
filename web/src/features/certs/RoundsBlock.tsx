import { useId } from "react";
import type { DateRange, Round } from "@/api/types";
import { cx } from "@/lib/cx";
import { md, span } from "./format";

// Figma 04 접수 일정 — 회차를 고르면 단계별 날짜. 지금 접수 중인 단계는 초록으로(빈자리 추가접수도 접수 중 — C29).
const STATUS: Record<Round["status"], [string, string]> = {
  open: ["접수 중", "bg-good-soft text-good"],
  upcoming: ["접수 전", "bg-accent-soft text-accent"],
  closed: ["마감", "bg-panel text-sub shadow-[inset_0_0_0_1px_#d9d5e6]"],
};
const within = (today: string, r: DateRange | null | undefined) => !!r && r.start <= today && today <= r.end;
// 단계가 하나뿐인 시험(토익 · ADsP …, #74)은 "필기"를 빼고, 점수로 보는 시험(토익)은 합격 대신 성적 발표
const TWO = { reg: "필기 원서접수", extra: "빈자리 추가접수", exam: "필기 시험", pass: "필기 합격 발표" };
const oneStage = (score: boolean) => ({ reg: "원서접수", extra: "추가접수", exam: "시험", pass: score ? "성적 발표" : "합격 발표" });

type Props = { rounds: Round[]; selected: Round | null; onSelect: (roundId: number) => void; today: string; single?: boolean; score?: boolean };

export function RoundsBlock({ rounds, selected, onSelect, today, single = false, score = false }: Props) {
  const id = useId();
  const selId = useId();
  const allClosed = rounds.length > 0 && rounds.every((r) => r.status === "closed");
  const r = selected;
  const w = single ? oneStage(score) : TWO;
  const rows: [string, string, boolean][] = r
    ? ([
        [w.reg, span(r.written_reg), within(today, r.written_reg)],
        r.written_reg_extra ? [w.extra, span(r.written_reg_extra), within(today, r.written_reg_extra)] : null,
        r.written_exam ? [w.exam, span(r.written_exam), false] : null,
        r.written_pass ? [w.pass, md(r.written_pass), false] : null,
        r.practical_reg ? ["실기 원서접수", span(r.practical_reg), within(today, r.practical_reg)] : null,
        r.practical_exam ? ["실기 시험", span(r.practical_exam), false] : null,
        r.practical_pass ? ["최종 합격 발표", md(r.practical_pass), false] : null,
      ].filter(Boolean) as [string, string, boolean][]).filter(([, v], i) => i > 0 || v !== "—")
    : [];
  return (
    <section aria-labelledby={id} className="fd-inbox flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 id={id} className="text-[19px] font-bold text-accent">
          접수 일정
        </h3>
        {rounds.length > 0 && (
          <span className="flex items-center gap-1.5">
            <label htmlFor={selId} className="sr-only">
              회차
            </label>
            <select
              id={selId}
              value={r?.round_id ?? ""}
              onChange={(e) => onSelect(Number(e.target.value))}
              className="h-9 rounded-full border-0 bg-panel px-3.5 text-[13.5px] font-semibold text-ink shadow-[inset_0_0_0_1px_var(--color-line)] focus-visible:outline-2 focus-visible:outline-accent"
            >
              {rounds.map((x) => (
                <option key={x.round_id} value={x.round_id}>
                  {x.impl_year}년 {x.impl_seq}회
                </option>
              ))}
            </select>
          </span>
        )}
      </div>
      {r ? (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <span className={cx("fd-chip", STATUS[r.status][1])}>{STATUS[r.status][0]}</span>
            {allClosed && <span className="text-[13px] text-muted">{r.impl_year}년 회차는 모두 끝났어요</span>}
          </div>
          <dl className="flex flex-col gap-1.5 text-sm">
            {rows.map(([k, v, now]) => (
              <div key={k} className={cx("flex items-center justify-between gap-3 rounded-xl px-3.5 py-3", now ? "bg-good-soft" : "bg-panel")}>
                <dt className="font-bold text-ink">{k}</dt>
                <dd className={cx("fd-num text-right text-[13.5px] font-medium", now ? "font-bold text-good" : "text-sub")}>{v}</dd>
              </div>
            ))}
          </dl>
        </>
      ) : (
        <p className="text-sm text-muted">회차 정보가 없어요.</p>
      )}
    </section>
  );
}
