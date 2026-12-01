import { useEffect, useRef, useState } from "react";
import type { Me } from "@/api/types";
import { svgIcon } from "@/features/certs/CertCardGrid";
import { ChatPanel } from "./ChatPanel";
import type { ChatMessage } from "./MessageList";

// 시안 12a — 오른쪽 아래 「AI 챗봇」 버튼 → 패널. 학생 인증이 승인된 사용자 · 관리자만(AppShell에서 거른다, C40).
// 대화는 여기 상태에 둬서 화면을 옮겨 다녀도 남고, 로그아웃하면(컴포넌트가 사라지면) 같이 사라진다(C8).
// 창(모달)이 열려 있으면 버튼은 숨긴다 — 창 뒤 어두운 배경 위로 떠 보이지 않게.
const I_CHAT = "M4 5h16v11H9l-5 4z M8 9h8 M8 12h5";

export function ChatLauncher({ me }: { me: Me }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const fabRef = useRef<HTMLButtonElement>(null);
  const wasOpen = useRef(false);
  // 닫으면 포커스를 버튼으로 돌려준다(키보드 사용자가 길을 잃지 않게)
  useEffect(() => {
    if (!open && wasOpen.current) fabRef.current?.focus();
    wasOpen.current = open;
  }, [open]);
  const close = () => setOpen(false);
  return open ? (
    <ChatPanel me={me} messages={messages} setMessages={setMessages} onClose={close} />
  ) : (
    <button
      ref={fabRef}
      type="button"
      aria-haspopup="dialog"
      onClick={() => setOpen(true)}
      className="fixed bottom-4 right-4 z-40 inline-flex size-[60px] items-center justify-center rounded-full bg-accent text-base font-bold text-white shadow-[0_16px_40px_rgba(91,63,209,0.38)] hover:bg-accent/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent sm:bottom-6 sm:right-6 sm:h-[58px] sm:w-auto sm:justify-start sm:gap-2.5 sm:pl-[18px] sm:pr-6 [body:has([aria-modal=true])_&]:hidden"
    >
      <span aria-hidden className="grid size-[34px] place-items-center rounded-full bg-white/20">
        {svgIcon(I_CHAT, "size-5")}
      </span>
      <span className="sr-only sm:not-sr-only">AI 챗봇</span>
    </button>
  );
}
