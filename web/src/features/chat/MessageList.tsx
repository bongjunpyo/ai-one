import type { ReactNode } from "react";
import type { ChatOut, ChatSource } from "@/api/types";
import { SourceList } from "./SourceList";

// 시안 12b ~ 12e — 내 질문은 오른쪽(보라), 답은 왼쪽(흰 말풍선) + 출처. 기다리는 동안 「공지를 찾고 답을 쓰는 중이에요」.
export type ChatMessage =
  | { id: number; role: "user"; text: string }
  | { id: number; role: "bot"; out: ChatOut }
  | { id: number; role: "error"; text: string };

/** 답 속 [번호]를 출처 링크로 — 번호는 1부터, [1] = sources[0] (명세). 출처에 없는 번호는 글자 그대로 */
function withCitations(text: string, sources: ChatSource[]): ReactNode[] {
  return text.split(/(\[\d+\])/g).map((part, i) => {
    const m = part.match(/^\[(\d+)\]$/);
    const s = m ? sources[Number(m[1]) - 1] : undefined;
    if (!m || !s) return part;
    const cls = "fd-num mx-0.5 inline-flex h-[18px] min-w-[18px] items-center justify-center rounded-md bg-lav px-1 align-[1px] text-[11px] font-bold text-navy";
    return s.url ? (
      <a key={i} href={s.url} target="_blank" rel="noreferrer" title={s.title} aria-label={`출처 ${m[1]}: ${s.title} (새 탭)`} className={`${cls} hover:bg-accent hover:text-white`}>
        {m[1]}
      </a>
    ) : (
      <span key={i} title={s.title} className={cls}>
        {m[1]}
      </span>
    );
  });
}

function BotBubble({ out }: { out: ChatOut }) {
  const n = out.sources.length;
  const body =
    out.mode === "ai" && out.answer
      ? withCitations(out.answer, out.sources)
      : n
        ? `관련 글 ${n}건을 찾았어요. 원문에서 확인해 주세요.`
        : "관련 공지를 찾지 못했어요. 다른 말로 물어보거나 학사지원팀에 문의해 주세요.";
  return (
    <div className="max-w-[88%] self-start rounded-[18px_18px_18px_4px] border border-[#ece8f6] bg-panel px-3.5 py-3 text-sm leading-relaxed text-ink shadow-[0_4px_14px_rgba(74,32,121,0.05)]">
      <p className="whitespace-pre-line">{body}</p>
      {n > 0 && <SourceList sources={out.sources} />}
    </div>
  );
}

/** 이만큼 넘게 기다리면 한 줄 더 — 운영 제한 시간이 30초이고, 한동안 안 쓴 뒤 첫 질문은 15초쯤 걸린다(#126) */
export const SLOW_MS = 8000;

export function MessageList({ messages, pending, slow = false }: { messages: ChatMessage[]; pending: boolean; slow?: boolean }) {
  return (
    <>
      {messages.map((m) =>
        m.role === "user" ? (
          <p key={m.id} className="max-w-[78%] self-end whitespace-pre-line break-words rounded-[18px_18px_4px_18px] bg-accent px-3.5 py-2.5 text-sm text-white">
            {m.text}
          </p>
        ) : m.role === "bot" ? (
          <BotBubble key={m.id} out={m.out} />
        ) : (
          <p key={m.id} role="alert" className="self-center rounded-2xl bg-bad-soft px-3.5 py-2 text-center text-[12.5px] font-medium text-bad">
            {m.text}
          </p>
        ),
      )}
      {pending && (
        <div role="status" className="flex flex-col gap-1 self-start rounded-[18px_18px_18px_4px] border border-[#ece8f6] bg-panel px-3.5 py-3 text-sm text-sub">
          <p className="flex items-center gap-2">
            <span aria-hidden className="flex gap-1">
              {[0, 1, 2].map((i) => (
                <span key={i} className="size-1.5 animate-bounce rounded-full bg-accent/70" style={{ animationDelay: `${i * 150}ms` }} />
              ))}
            </span>
            공지를 찾고 답을 쓰는 중이에요
          </p>
          {slow && <p className="text-[12.5px] text-muted">조금 오래 걸리고 있어요. AI가 늦으면 찾은 글만 먼저 보여 드려요.</p>}
        </div>
      )}
    </>
  );
}
