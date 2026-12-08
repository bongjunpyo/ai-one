import { Outlet } from "react-router";
import { useMe } from "@/api/queries";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { ChatLauncher } from "@/features/chat/ChatLauncher";
import { canUseService } from "@/lib/access";

const MOCK = import.meta.env.MODE === "mock" || import.meta.env.VITE_USE_MOCKS === "true";

// 시안 D — 흰 바탕 · 위 머리 · 아래 짙은 회색 푸터
export function AppShell() {
  const me = useMe();
  const chat = !!me.data && canUseService(me.data);
  return (
    <div className="flex min-h-dvh flex-col bg-panel">
      <Header />
      {/* 챗봇 버튼이 있으면 화면 끝 내용이 버튼에 가리지 않게 아래를 띄운다(점검표 #29) */}
      <main className={chat ? "flex-1 pb-16" : "flex-1"}>
        <Outlet />
      </main>
      <Footer />
      {/* 챗봇(FE-12) — 로그인 · 승인 뒤에만(C40). 사용자가 바뀌면 대화도 새로(key) */}
      {chat && me.data && <ChatLauncher key={me.data.user_id} me={me.data} />}
      {MOCK && (
        <p className="fixed bottom-3 left-3 z-50 rounded-md bg-warn-soft px-2.5 py-1 text-xs font-bold text-warn" title="npm run dev:mock — 화면의 데이터는 web/src/mocks의 예시예요">
          목 데이터
        </p>
      )}
    </div>
  );
}
