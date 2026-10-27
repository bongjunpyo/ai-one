import { Outlet } from "react-router";
import { Header } from "@/components/Header";
import { StatusBanner } from "@/features/verify/StatusBanner";

const MOCK = import.meta.env.MODE === "mock" || import.meta.env.VITE_USE_MOCKS === "true";

export function AppShell() {
  return (
    <div className="min-h-dvh bg-bg">
      <Header />
      <StatusBanner />
      <main>
        <Outlet />
      </main>
      {MOCK && (
        <p className="fixed bottom-3 left-3 z-50 rounded-md bg-warn-soft px-2.5 py-1 text-xs font-bold text-warn" title="npm run dev:mock — 화면의 데이터는 web/src/mocks의 예시예요">
          목 데이터
        </p>
      )}
    </div>
  );
}
