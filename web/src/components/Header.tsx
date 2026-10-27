import { NavLink, useNavigate } from "react-router";
import { useLogout, useMe } from "@/api/queries";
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
    "relative flex h-16 items-center px-4 text-[15px] focus-visible:outline-2 focus-visible:outline-offset-[-4px] focus-visible:outline-accent",
    isActive ? "font-bold text-ink after:absolute after:inset-x-3 after:bottom-0 after:h-[3px] after:rounded-full after:bg-accent" : "font-medium text-muted hover:text-ink",
  );

export function Header() {
  const me = useMe();
  const logout = useLogout();
  const navigate = useNavigate();
  const user = me.data;
  // 서류를 아직 안 냈으면(C33) 탭을 눌러도 /verify로 돌아오니 로그아웃만 둔다 (Figma 10a)
  const full = !!user && user.verification.status !== "none";

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-panel">
      <div className="mx-auto grid h-16 max-w-[1200px] grid-cols-[1fr_auto_1fr] items-center px-4">
        <div>
          <Logo to={user ? "/roadmap" : "/"} />
        </div>
        <nav aria-label="주요 메뉴" className="flex">
          {full && NAV_TABS.map((t) => (
            <NavLink key={t.to} to={t.to} className={tabClass}>
              {t.label}
            </NavLink>
          ))}
        </nav>
        <div className="flex items-center justify-end gap-2">
          {me.isPending ? null : user ? (
            <>
              {full && (
                <NavLink to="/me" className={({ isActive }) => cx("rounded-lg px-3 py-2 text-sm hover:bg-bg focus-visible:outline-2 focus-visible:outline-accent", isActive ? "font-bold text-ink" : "font-medium text-ink")}>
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
