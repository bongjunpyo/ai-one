import { NavLink, useNavigate } from "react-router";
import { useLogout, useMe } from "@/api/queries";
import { canUseService } from "@/lib/access";
import { cx } from "@/lib/cx";
import { Logo } from "./Logo";
import { Button } from "./ui/Button";

// Figma Header(5:89). 로그아웃: 로고 + 로그인 / 로그인: 로드맵·자격증·캘린더 탭(NavTab 5:6) + 마이페이지 + 로그아웃.
export const NAV_TABS = [
  { to: "/roadmap", label: "로드맵" },
  { to: "/certs", label: "자격증" },
  { to: "/calendar", label: "캘린더" },
] as const;

const tabClass = ({ isActive }: { isActive: boolean }) =>
  cx(
    "relative flex h-11 items-center whitespace-nowrap px-4 text-[15px] focus-visible:outline-2 focus-visible:outline-offset-[-4px] focus-visible:outline-accent sm:h-16",
    isActive ? "font-bold text-ink after:absolute after:inset-x-3 after:bottom-0 after:h-[3px] after:rounded-full after:bg-accent" : "font-medium text-muted hover:text-ink",
  );

export function Header() {
  const me = useMe();
  const logout = useLogout();
  const navigate = useNavigate();
  const user = me.data;
  // 학생 인증 승인 전이면 탭을 눌러도 /verify로 돌아오니 로그아웃만 둔다 (C40 · Figma 10a)
  const full = !!user && canUseService(user);

  // 좁은 화면(sm 미만)에서는 두 줄 — 위: 로고 · 버튼, 아래: 탭. sm부터는 한 줄(로고 | 탭 | 버튼)
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-panel">
      <div className="mx-auto grid max-w-[1200px] grid-cols-[1fr_auto] items-center px-4 sm:h-16 sm:grid-cols-[1fr_auto_1fr]">
        <div className="flex h-14 items-center sm:h-auto">
          <Logo to={user ? "/roadmap" : "/"} />
        </div>
        {full ? (
          <nav aria-label="주요 메뉴" className="order-last col-span-2 -mx-4 flex justify-center border-t border-line sm:order-none sm:col-span-1 sm:mx-0 sm:border-t-0">
            {NAV_TABS.map((t) => (
              <NavLink key={t.to} to={t.to} className={tabClass}>
                {t.label}
              </NavLink>
            ))}
          </nav>
        ) : (
          <div className="hidden sm:block" />
        )}
        <div className="flex items-center justify-end gap-2">
          {me.isPending ? null : user ? (
            <>
              {full && (
                <NavLink to="/me" className={({ isActive }) => cx("whitespace-nowrap rounded-lg px-3 py-2 text-sm hover:bg-bg focus-visible:outline-2 focus-visible:outline-accent", isActive ? "font-bold text-ink" : "font-medium text-ink")}>
                  마이페이지
                </NavLink>
              )}
              <Button variant="secondary" size="sm" loading={logout.isPending} onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/", { replace: true }) })}>
                로그아웃
              </Button>
            </>
          ) : (
            <Button size="sm" onClick={() => navigate("/?login=1")}>
              로그인
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}
