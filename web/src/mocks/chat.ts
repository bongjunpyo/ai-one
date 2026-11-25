// 목 챗봇 (FE-12) — 서버 server/services/chat.py와 같은 순서로 답한다: 찾기 → 동의 없음(no_consent) → 찾은 글 없음(고정 문구) → AI 답.
// 공지 · 학사일정은 화면 확인용 가짜 글이다(제목 · 날짜만 그럴듯하게, 주소는 example.com). 실제 공지 수집은 DATA-02 · 서버 몫.
import type { ChatIn, ChatOut, ChatSource } from "@/api/types";

export const NOT_FOUND = "공지에서 찾지 못했어요. 학사지원팀에 문의해 주세요.";
type Notice = ChatSource & { body: string };

const url = (n: number) => `https://example.com/mjc-notice/${n}`;
const NOTICES: Notice[] = [
  { title: "2026학년도 동계 계절학기 수강신청 안내", url: url(1), posted_on: "2026-11-10", source: "academic", period: null, body: "동계 계절학기 수강신청은 11월 25일부터 27일까지 학사 시스템에서 해요. 개강은 12월 22일이에요." },
  { title: "2026학년도 2학기 기말고사 일정 안내", url: url(2), posted_on: "2026-11-03", source: "academic", period: null, body: "2학기 기말고사는 12월 8일부터 14일까지예요. 시험 시간표는 학과 공지를 확인해 주세요." },
  { title: "2026학년도 후기 졸업사정 일정 안내", url: url(3), posted_on: "2026-10-12", source: "academic", period: null, body: "후기 졸업 예정자의 졸업사정은 성적 확정 뒤 진행해요. 이수 학점을 미리 확인해 주세요." },
  { title: "휴학 · 복학 신청 방법 안내", url: url(4), posted_on: "2026-09-15", source: "notice", period: null, body: "휴학은 휴학원서를 작성해 학사지원팀에 내면 돼요. 복학은 학기 시작 전에 신청해요." },
  { title: "2027학년도 1학기 국가장학금 1차 신청 안내", url: url(5), posted_on: "2026-11-18", source: "scholarship", period: null, body: "국가장학금 1차 신청은 한국장학재단 누리집에서 해요. 신청 기간을 꼭 확인해 주세요." },
  { title: "겨울방학 현장실습 참여 학생 모집", url: url(6), posted_on: "2026-11-05", source: "jobs", period: null, body: "겨울방학 현장실습에 참여할 학생을 모집해요. 학과 사무실로 신청서를 내 주세요." },
];
const SCHEDULE: Notice[] = [
  { title: "동계 계절학기 수강신청", url: null, posted_on: null, source: "schedule", period: { start: "2026-11-25", end: "2026-11-27" }, body: "" },
  { title: "2학기 기말고사", url: null, posted_on: null, source: "schedule", period: { start: "2026-12-08", end: "2026-12-14" }, body: "" },
  { title: "겨울방학 시작", url: null, posted_on: null, source: "schedule", period: { start: "2026-12-15", end: "2026-12-15" }, body: "" },
  { title: "동계 계절학기 수업", url: null, posted_on: null, source: "schedule", period: { start: "2026-12-22", end: "2027-01-12" }, body: "" },
];

// 서버처럼 조사 · 어미를 떼고 물음말은 뺀다(간단히)
const STOP = new Set(["언제", "어떻게", "뭐", "무엇", "알려줘", "알려", "줘", "있어", "해", "돼", "이번", "학기"]);
const JOSA = /(은|는|이|가|을|를|에|에서|으로|로|의|도|만|이야|야|요|해|해요|어때)$/;
export const words = (q: string) =>
  q
    .replace(/[?!.,]/g, " ")
    .split(/\s+/)
    .map((w) => w.replace(JOSA, ""))
    .filter((w) => w.length >= 2 && !STOP.has(w));
const WHEN = /언제|기간|일정|날짜|수강신청|방학|시험|개강|종강/;

function search(q: string): ChatSource[] {
  const ws = words(q);
  const score = (n: Notice) => ws.reduce((s, w) => s + (n.title.includes(w) ? 0.3 : 0) + (n.body.includes(w) ? 0.2 : 0), 0);
  const notices = NOTICES.map((n) => ({ n, s: score(n) }))
    .filter((x) => x.s > 0)
    .sort((a, b) => b.s - a.s)
    .slice(0, 5)
    .map((x) => x.n);
  const asked = SCHEDULE.filter((n) => ws.some((w) => n.title.includes(w)));
  const schedule = WHEN.test(q) ? (asked.length ? asked : SCHEDULE).slice(0, 5) : asked;
  return [...notices, ...schedule].map(({ body: _b, ...s }) => s);
}

const range = (s: ChatSource) => (s.period ? (s.period.start === s.period.end ? s.period.start : `${s.period.start} ~ ${s.period.end}`) : null);
/** 가짜 AI 답 — 찾은 글의 제목 · 기간을 문장으로 잇고 [번호]를 단다(1부터, [1] = sources[0]) */
function fakeAnswer(sources: ChatSource[]): string {
  const parts = sources.slice(0, 2).map((s, i) => (range(s) ? `「${s.title}」은 ${range(s)}예요 [${i + 1}].` : `「${s.title}」를 확인해 보세요 [${i + 1}].`));
  return `찾은 공지로 정리하면, ${parts.join(" ")} 자세한 내용은 아래 출처의 원문에서 확인해 주세요.`;
}

/** consentAi · aiUp(맥 Gemma가 켜져 있는지) — 목에서는 aiUp을 바꿔 ai_unavailable도 볼 수 있다 */
export function mockChat(body: ChatIn, opts: { consentAi: boolean; aiUp: boolean }): ChatOut {
  const sources = search(body.question);
  if (!opts.consentAi) return { mode: "search_only", answer: null, reason: "no_consent", sources };
  if (!sources.length) return { mode: "ai", answer: NOT_FOUND, reason: null, sources };
  if (!opts.aiUp) return { mode: "search_only", answer: null, reason: "ai_unavailable", sources };
  return { mode: "ai", answer: fakeAnswer(sources), reason: null, sources };
}
