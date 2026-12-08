import { NavLink, useNavigate } from "react-router";
import { useLogout, useMe } from "@/api/queries";
import { canUseService } from "@/lib/access";
import { cx } from "@/lib/cx";
import { Logo } from "./Logo";

// 시안 D(C46, Figma 172:954) 머리 — 로고 | 로드맵 · 자격증 · 캘린더 큰 탭 | 오른쪽 알약 버튼.
// 로그인 뒤: "{이름} 님"(→ 마이페이지) · 로그아웃. 로그인 전: 로그인 · 회원가입. 마이페이지는 탭이 아니라 이름 버튼으로 간다(11-03 dj).
export const NAV_TABS = [
  { to: "/roadmap", label: "로드맵" },
  { to: "/certs", label: "자격증" },
  { to: "/calendar", label: "캘린더" },
] as const;

const tabClass = ({ isActive }: { isActive: boolean }) =>
  cx(
    "relative flex h-12 items-center justify-center whitespace-nowrap px-4 text-[16px] sm:h-[70px] sm:text-[18px] lg:w-[150px] lg:px-0 lg:text-[20px]",
    "focus-visible:outline-2 focus-visible:outline-offset-[-6px] focus-visible:outline-accent",
    isActive
      ? "font-bold text-accent after:absolute after:inset-x-6 after:bottom-0 after:h-[3px] after:rounded-full after:bg-accent lg:after:inset-x-10"
      : "font-medium text-ink hover:text-accent",
  );

const PILL = "inline-flex h-10 items-center gap-2 whitespace-nowrap rounded-full border px-4 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent sm:h-11 sm:px-[22px]";
const icon = (d: string) => (
  <svg aria-hidden viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);
const I_USER = "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8z M4 21a8 8 0 0 1 16 0";
const I_OUT = "M15 4h4v16h-4 M10 8l-4 4 4 4 M6 12h10";
const I_LOCK = "M6 11h12v10H6z M8 11V7a4 4 0 0 1 8 0v4";

export function Header() {
  const me = useMe();
  const logout = useLogout();
  const navigate = useNavigate();
  const user = me.data;
  // 학생 인증 승인 전이면 탭을 눌러도 /verify로 돌아오니 로그아웃만 둔다 (C40)
  const full = !!user && canUseService(user);

  // 좁은 화면(sm 미만)에서는 두 줄 — 위: 로고 · 버튼, 아래: 탭. sm부터는 한 줄(로고 | 탭 | 버튼).
  // sm ~ lg(640 ~ 1023px)는 탭 · 로고 칸을 글자 폭만큼 줄이고 이름 버튼은 아이콘만 — 고정 폭이면 841px 아래에서 로그아웃이 화면 밖으로 나갔다(점검표 #01)
  return (
    <header className="sticky top-0 z-40 border-b border-[#efeef4] bg-panel">
      <div className="fd-wrap grid grid-cols-[1fr_auto] items-center sm:grid-cols-[auto_1fr_auto]">
        <div className="flex h-14 items-center sm:h-[70px] sm:pr-4 lg:w-[200px] lg:pr-0">
          <Logo to={user ? "/roadmap" : "/"} />
        </div>
        {full ? (
          <nav aria-label="주요 메뉴" className="order-last col-span-2 -mx-5 flex justify-center border-t border-line sm:order-none sm:col-span-1 sm:mx-0 sm:justify-start sm:border-t-0">
            {NAV_TABS.map((t) => (
              <NavLink key={t.to} to={t.to} className={tabClass}>
                {t.label}
              </NavLink>
            ))}
          </nav>
        ) : (
          <div className="hidden sm:block" />
        )}
        <div className="flex items-center justify-end gap-2 sm:gap-2.5">
          {me.isPending ? null : user ? (
            <>
              {full && (
                <NavLink
                  to="/me"
                  className={({ isActive }) =>
                    cx(PILL, isActive ? "border-accent bg-accent-soft font-bold text-accent" : "border-[#ddd] bg-panel text-ink hover:border-accent hover:text-accent")
                  }
                >
                  {icon(I_USER)}
                  <span className="hidden lg:inline">{user.name ? `${user.name} 님` : "내 정보"}</span>
                  <span className="sr-only"> 마이페이지</span>
                </NavLink>
              )}
              <button
                type="button"
                disabled={logout.isPending}
                aria-busy={logout.isPending || undefined}
                onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/", { replace: true }) })}
                className={cx(PILL, "border-[#ddd] bg-panel text-ink hover:border-accent hover:text-accent disabled:opacity-50")}
              >
                {icon(I_OUT)}
                로그아웃
              </button>
            </>
          ) : (
            <>
              <button type="button" onClick={() => navigate("/?login=1")} className={cx(PILL, "border-[#ddd] bg-panel text-ink hover:border-accent hover:text-accent")}>
                {icon(I_LOCK)}
                로그인
              </button>
              <button type="button" onClick={() => navigate("/signup")} className={cx(PILL, "border-accent bg-accent font-bold text-white hover:bg-accent/90")}>
                회원가입
              </button>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
