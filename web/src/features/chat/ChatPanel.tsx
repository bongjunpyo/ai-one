import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router";
import { ApiError } from "@/api/client";
import { useAskChat } from "@/api/queries";
import type { ChatIn, ChatOut, Me } from "@/api/types";
import { svgIcon } from "@/features/certs/CertCardGrid";
import { cx } from "@/lib/cx";
import { type ChatMessage, MessageList, SLOW_MS } from "./MessageList";

// 시안 12a ~ 12e (C8 · C47) — 학교 공지 도우미. 대화는 이 컴포넌트 상태에만 두고(서버도 저장 안 함) 로그아웃하면 사라진다.
// AI 동의가 없거나 AI 서비스(C49 FactChat)가 멈추면 서버가 200 search_only로 찾은 글만 준다 — 오류가 아니라 배너로 알린다.
export const SUGGESTIONS = ["수강신청 기간이 언제야?", "졸업사정 안내 알려줘", "이번 학기 학사일정"];
const MAX = 300;
const I_X = "M18 6 6 18M6 6l12 12";
const I_SEND = "M5 12h13 M13 6l6 6-6 6";

/** 요청에 붙일 최근 대화 — 오래된 것부터 4개까지(명세 ChatIn.history). 답이 없는 search_only · 오류는 뺀다 */
export function recentHistory(messages: ChatMessage[]): NonNullable<ChatIn["history"]> {
  const turns = messages.flatMap((m): NonNullable<ChatIn["history"]> => {
    if (m.role === "user") return [{ role: "user", content: m.text.slice(0, 500) }];
    if (m.role === "bot" && m.out.mode === "ai" && m.out.answer) return [{ role: "assistant", content: m.out.answer.slice(0, 500) }];
    return [];
  });
  return turns.slice(-4);
}

const errorText = (e: unknown) => {
  if (e instanceof ApiError && e.code === "CHAT_RATE_LIMITED") {
    const sec = Number(e.details?.retry_after);
    return `질문이 많아요. ${sec > 0 ? `${sec}초 뒤에` : "잠시 후"} 다시 물어봐 주세요 (1분에 10번까지)`;
  }
  if (e instanceof ApiError && e.code === "NETWORK") return "연결을 확인해 주세요.";
  return "답을 받지 못했어요. 잠시 후 다시 물어봐 주세요.";
};

type Props = { me: Me; messages: ChatMessage[]; setMessages: (f: (prev: ChatMessage[]) => ChatMessage[]) => void; onClose: () => void };

export function ChatPanel({ me, messages, setMessages, onClose }: Props) {
  const titleId = useId();
  const ask = useAskChat();
  const [text, setText] = useState("");
  const [slow, setSlow] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(messages.length + 1);
  const lastBot = [...messages].reverse().find((m): m is Extract<ChatMessage, { role: "bot" }> => m.role === "bot")?.out;
  // 머리 배지 — 마지막 답의 방식, 아직 없으면 동의 여부로 미리 알린다
  const mode: ChatOut["mode"] = lastBot?.mode ?? (me.consent_ai ? "ai" : "search_only");
  const reason = lastBot ? lastBot.reason : me.consent_ai ? null : "no_consent";

  // 오래 기다리면 안내를 한 줄 더
  useEffect(() => {
    if (!ask.isPending) {
      setSlow(false);
      return;
    }
    const t = setTimeout(() => setSlow(true), SLOW_MS);
    return () => clearTimeout(t);
  }, [ask.isPending]);
  // 열 때 · 답을 받은 뒤 입력 칸으로 (기다리는 동안은 잠가 둔다)
  useEffect(() => {
    if (!ask.isPending) inputRef.current?.focus();
  }, [ask.isPending]);
  // 새 말풍선이 보이게 아래로 — 최신 브라우저의 scrollIntoView는 Promise를 돌려주니 정리 함수로 넘기지 않게 중괄호로 감싼다
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages.length, ask.isPending]);

  function send(q: string) {
    const question = q.trim();
    if (!question || ask.isPending) return;
    const history = recentHistory(messages);
    const id = nextId.current;
    nextId.current += 2;
    setMessages((prev) => [...prev, { id, role: "user", text: question }]);
    setText("");
    ask.mutate(
      { question, history },
      {
        onSuccess: (out) => setMessages((prev) => [...prev, { id: id + 1, role: "bot", out }]),
        onError: (e) => setMessages((prev) => [...prev, { id: id + 1, role: "error", text: errorText(e) }]),
      },
    );
  }
  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // 한글 입력 중(조합 중) Enter는 글자 확정이라 보내지 않는다
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send(text);
    }
  }

  return (
    <>
      {/* 좁은 화면은 뒤 화면을 어둡게 덮는다 — 뒤 버튼이 패널 위로 비쳐 보였다(점검표 #31). 누르면 닫힌다 */}
      <div aria-hidden onClick={onClose} className="fixed inset-0 z-40 bg-[#140f29]/45 sm:hidden" />
      <section
        role="dialog"
        aria-labelledby={titleId}
        onKeyDown={(e) => e.key === "Escape" && onClose()}
        className="fixed inset-x-3 bottom-3 z-50 flex h-[min(620px,calc(100dvh-88px))] flex-col overflow-hidden rounded-3xl border border-[#ece8f6] bg-panel shadow-[0_30px_80px_rgba(30,20,70,0.25)] sm:inset-x-auto sm:bottom-6 sm:right-6 sm:h-[min(560px,calc(100dvh-120px))] sm:w-[400px]"
      >
        {/* 글자 왼쪽 시작점은 패널 끝에서 20px 하나로(제목 · 안내띠 · 소개 · 추천 질문이 23 · 19 · 21 · 17px로 달랐다, 점검표 #15) */}
        <header className="flex items-center gap-2.5 bg-gradient-to-r from-sky-1 to-sky-2 py-4 pl-5 pr-4">
          <h2 id={titleId} className="text-[17px] font-bold text-navy">
            학교 공지 도우미
          </h2>
          <span className={cx("inline-flex h-6 items-center rounded-full px-2.5 text-xs font-bold", mode === "ai" ? "bg-accent text-white" : "bg-warn-soft text-warn")}>
            {mode === "ai" ? "AI 답변" : "검색만"}
          </span>
          <button type="button" onClick={onClose} aria-label="챗봇 닫기" className="ml-auto grid size-8 place-items-center rounded-full bg-panel text-sub hover:text-ink focus-visible:outline-2 focus-visible:outline-accent">
            {svgIcon(I_X, "size-4")}
          </button>
        </header>
        {reason === "no_consent" && (
          <p className="bg-warn-soft px-5 py-2.5 text-[13px] leading-relaxed text-[#8a4a0c]">
            마이페이지에서 <b>AI 챗봇 답변 동의</b>를 켜면 AI 답변을 받을 수 있어요.{" "}
            <Link to="/me" onClick={onClose} className="font-bold underline underline-offset-2">
              동의하러 가기
            </Link>
          </p>
        )}
        {reason === "ai_unavailable" && <p className="bg-lav px-5 py-2.5 text-[13px] leading-relaxed text-navy">지금은 AI 답변을 쓸 수 없어요. 관련 공지를 찾아 드려요.</p>}

        <div aria-live="polite" className="flex flex-1 flex-col gap-3 overflow-y-auto bg-[#fcfbff] px-5 pb-2 pt-4">
          {messages.length === 0 && (
            <>
              <p className="pb-1 pt-1 text-sm leading-relaxed text-sub">명지전문대 공지사항 · 학사공지 · 학사일정에서 찾아 답해 드려요. 답 아래 출처를 눌러 원문을 확인하세요.</p>
              <div className="flex flex-col items-start gap-2">
                <p className="text-[12.5px] font-bold text-muted">이렇게 물어보세요</p>
                {SUGGESTIONS.map((s) => (
                  <button key={s} type="button" disabled={ask.isPending} onClick={() => send(s)} className="rounded-full border border-[#d2c8f6] bg-panel px-3.5 py-2 text-[13.5px] font-medium text-accent hover:bg-sky-1 focus-visible:outline-2 focus-visible:outline-accent">
                    {s}
                  </button>
                ))}
              </div>
            </>
          )}
          <MessageList messages={messages} pending={ask.isPending} slow={slow} />
          <div ref={endRef} />
        </div>

        <form
          className="border-t border-[#f0edf5] bg-panel px-3.5 pb-2.5 pt-3"
          onSubmit={(e) => {
            e.preventDefault();
            send(text);
          }}
        >
          <div className="flex items-end gap-2 rounded-3xl border border-line py-1.5 pl-4 pr-1.5 focus-within:border-accent">
            <label htmlFor={`${titleId}-q`} className="sr-only">
              질문
            </label>
            <textarea
              id={`${titleId}-q`}
              ref={inputRef}
              rows={1}
              maxLength={MAX}
              value={text}
              disabled={ask.isPending}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="궁금한 학교 공지를 물어보세요"
              className="max-h-28 min-h-9 flex-1 resize-none bg-transparent py-1.5 text-sm text-ink [field-sizing:content] placeholder:text-faint focus-visible:outline-none disabled:opacity-60"
            />
            <button type="submit" aria-label="보내기" disabled={!text.trim() || ask.isPending} className="grid size-9 shrink-0 place-items-center rounded-full bg-accent text-white hover:bg-accent/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-40">
              {svgIcon(I_SEND, "size-4")}
            </button>
          </div>
          <p className="fd-num mt-1.5 text-right text-[11.5px] font-medium text-faint">
            {text.length} / {MAX} · Enter 보내기 · Shift+Enter 줄바꿈
          </p>
        </form>
      </section>
    </>
  );
}
