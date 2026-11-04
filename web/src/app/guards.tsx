import { Navigate, Outlet, useLocation, useSearchParams } from "react-router";
import { useMe } from "@/api/queries";
import { PageStatus } from "@/components/PageStatus";
import { canUseService } from "@/lib/access";

/** ?next= 는 같은 사이트 안의 경로만 받는다 — //evil.com 같은 외부 주소로 보내지 않게. */
export function safeNext(raw: string | null): string | null {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) return null;
  return raw;
}

/** 로그인해야 보는 화면. 로그아웃 상태면 소개 페이지로 보내 로그인 모달을 열고(?login=1) 돌아올 곳을 ?next에 남긴다 (게스트 모드 없음, 결정 9). */
export function RequireAuth() {
  const me = useMe();
  const loc = useLocation();
  if (me.isPending) return <PageStatus kind="loading" />;
  if (me.isError) return <PageStatus kind="error" onRetry={() => me.refetch()} />;
  if (!me.data) return <Navigate replace to={`/?login=1&next=${encodeURIComponent(loc.pathname + loc.search)}`} />;
  // 학생 인증이 승인되기 전(안 냄 · 대기 · 반려)에는 어느 화면이든 서류 인증으로 — 관리자는 예외 (C40 · C41, C33을 바꿈)
  if (!canUseService(me.data) && loc.pathname !== "/verify") return <Navigate replace to="/verify" />;
  return <Outlet />;
}

/** 소개·가입·비밀번호 재설정. 이미 로그인했으면 ?next 또는 /roadmap으로 (C4: 로그인 후 홈 없음). */
export function RedirectIfAuthed() {
  const me = useMe();
  const [sp] = useSearchParams();
  if (me.isPending) return <PageStatus kind="loading" />;
  if (me.data) return <Navigate replace to={safeNext(sp.get("next")) ?? "/roadmap"} />;
  return <Outlet />;
}
