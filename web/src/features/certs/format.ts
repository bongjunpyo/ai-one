import type { CertCard, DateRange, Round, RoundBrief } from "@/api/types";

// 자격증 화면(Figma 04)에서 같이 쓰는 표기 — 종류 · 관련도 · 날짜 · 기본 회차 · 큐넷 주소.

const SOURCE: Record<string, { chip: string; kind: string; issuer?: string }> = {
  qnet_tech: { chip: "국가기술", kind: "국가기술자격", issuer: "한국산업인력공단" },
  korcham: { chip: "국가기술", kind: "국가기술자격", issuer: "대한상공회의소" },
  national_other: { chip: "국가자격", kind: "국가자격" },
  private_certified: { chip: "국가공인", kind: "국가공인 민간자격" },
  private: { chip: "민간", kind: "민간자격" },
  vendor: { chip: "벤더", kind: "벤더 자격" },
};
export const sourceChip = (source: string | null | undefined) => SOURCE[source ?? ""]?.chip ?? "자격증";
export const sourceKind = (source: string | null | undefined) => SOURCE[source ?? ""]?.kind ?? "자격증";
/** 발급기관 — 상세에 없으면(Q-Net 종목은 비어 있을 수 있음) 출처로 */
export const issuerOf = (issuer: string | null | undefined, source: string | null | undefined) => issuer ?? SOURCE[source ?? ""]?.issuer ?? null;

/**
 * 관련도(별 0~3) — 학과 과목과 이어진 정도를 코드로 센 값이지 추천 판정이 아니다.
 * 직무 과목 5개 이상 ★★★ · 직무 과목 1개 이상 또는 학과 과목 5개 이상 ★★ · 학과 과목 1개 이상 ★
 */
export function relevanceStars(r: CertCard["relevance"]) {
  if (r.job_linked_courses >= 5) return 3;
  if (r.job_linked_courses >= 1 || r.linked_courses >= 5) return 2;
  if (r.linked_courses >= 1) return 1;
  return 0;
}

const DOW = "일월화수목금토";
/** "2026-07-20" → "7.20 (월)" */
export function md(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return `${m}.${d} (${DOW[new Date(Date.UTC(y, m - 1, d)).getUTCDay()]})`;
}
export const span = (r: DateRange | null | undefined) => (!r ? "—" : r.start === r.end ? md(r.start) : `${md(r.start)} ~ ${md(r.end)}`);
const short = (iso: string) => iso.slice(5).replace("-", ".");

/** 카드의 다음 회차 — "접수 01.12~01.15 · 시험 01.30", 없으면 "2027 일정 공고 전"(C19) */
export function nextRoundText(nr: RoundBrief | null, thisYear = new Date().getFullYear()) {
  if (!nr) return `${thisYear + 1} 일정 공고 전`;
  return `${nr.phase === "practical" ? "실기 " : ""}접수 ${short(nr.reg.start)}~${short(nr.reg.end)}${nr.exam ? ` · 시험 ${short(nr.exam.start)}` : ""}`;
}

/** 기본 회차: 접수 중 → 접수 전 → 가장 최근 */
export const defaultRound = (rounds: Round[]) =>
  rounds.find((r) => r.status === "open") ?? rounds.find((r) => r.status === "upcoming") ?? rounds[rounds.length - 1] ?? null;

export const qnetUrl = (certId: string, source: string) =>
  source === "qnet_tech" && /^qnet-\d+$/.test(certId) ? `https://www.q-net.or.kr/crf005.do?id=crf00505&jmCd=${certId.slice(5)}` : null;
