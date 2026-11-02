import { useSearchParams } from "react-router";
import { useAdminVerifications, useMe } from "@/api/queries";
import { PageStatus } from "@/components/PageStatus";
import { ApprovalsTab } from "@/features/admin/ApprovalsTab";
import { MembersTab } from "@/features/admin/MembersTab";
import { ProgressTab } from "@/features/me/ProgressTab";
import { SettingsTab } from "@/features/me/SettingsTab";
import { PortfolioButton } from "@/features/portfolio/PortfolioButton";
import { cx } from "@/lib/cx";
import { Icon } from "@/features/verify/shared";

// Figma 08a · 08b — 마이페이지. 탭은 "설정" · "내 진행"(FE-10), 고른 탭은 주소(?tab=progress)가 정본. 포트폴리오 PDF 버튼은 FE-11.
// 관리자(C41, FE-14 시안 a1~a5)는 "설정" · "로그인 승인"(?tab=approvals) · "회원 탈퇴 처리"(?tab=members). 내 진행 · PDF는 없다.
type Tab = { key: string | null; label: string };
const STUDENT_TABS: Tab[] = [
  { key: null, label: "설정" },
  { key: "progress", label: "내 진행" },
];
const ADMIN_TABS: Tab[] = [
  { key: null, label: "설정" },
  { key: "approvals", label: "로그인 승인" },
  { key: "members", label: "회원 탈퇴 처리" },
];

// 학교 인증이 끝났으면 제목 옆에 "학교 인증 완료"(Figma 10e ③). 관리자는 "관리자".
export function MyPage() {
  const me = useMe();
  const admin = !!me.data?.is_admin;
  const pending = useAdminVerifications("pending", admin);
  const [sp, setSp] = useSearchParams();
  const tabs = admin ? ADMIN_TABS : STUDENT_TABS;
  const tab = tabs.find((t) => t.key !== null && t.key === sp.get("tab")) ?? tabs[0];
  if (me.isPending) return <PageStatus kind="loading" />;
  if (!me.data) return null; // RequireAuth가 먼저 막는다
  const m = me.data;
  const sub = admin
    ? [m.email, m.school.name].join(" · ")
    : [m.name && `${m.name} 님`, m.email, m.school.name, `${m.dept.name} ${m.entry_year}학번`].filter(Boolean).join(" · ");
  const pendingCount = pending.data?.length ?? 0;

  return (
    <section className="mx-auto max-w-[1200px] px-4 py-10">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-[32px] font-bold leading-[1.4] text-ink">마이페이지</h1>
        {admin ? (
          <span className="inline-flex items-center gap-1 rounded-full bg-ink px-2.5 py-1 text-[13px] font-bold text-white">
            <Icon name="shield" className="size-3.5" />
            관리자
          </span>
        ) : (
          m.verification.status === "approved" && (
            <span className="inline-flex items-center gap-1 rounded-full bg-accent-soft px-2.5 py-1 text-[13px] font-bold text-accent">
              <Icon name="check" className="size-3.5" />
              학교 인증 완료
            </span>
          )
        )}
        {!admin && <PortfolioButton me={m} />}
      </div>
      <p className="mt-1 text-[15px] text-muted">{sub}</p>
      <div role="tablist" aria-label="마이페이지" className="mb-6 mt-6 flex gap-6 border-b border-line">
        {tabs.map((t) => {
          const on = t.key === tab.key;
          const badge = t.key === "approvals" && pendingCount > 0;
          return (
            <button
              key={t.label}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => !on && setSp(t.key ? { tab: t.key } : {}, { replace: true })}
              className={cx(
                "relative inline-flex shrink-0 items-center px-1 pb-3 text-[15px] focus-visible:outline-2 focus-visible:outline-accent",
                on ? "font-bold text-ink after:absolute after:inset-x-0 after:-bottom-px after:h-[3px] after:rounded-full after:bg-accent" : "font-medium text-muted hover:text-ink",
              )}
            >
              {t.label}
              {badge && (
                <span aria-label={`대기 ${pendingCount}건`} className={cx("ml-1.5 rounded-full px-1.5 py-px text-[11px] font-bold", on ? "bg-accent text-white" : "bg-warn-soft text-warn")}>
                  {pendingCount}
                </span>
              )}
            </button>
          );
        })}
      </div>
      <div role="tabpanel" aria-label={tab.label}>
        {tab.key === "progress" ? <ProgressTab me={m} /> : tab.key === "approvals" ? <ApprovalsTab /> : tab.key === "members" ? <MembersTab /> : <SettingsTab me={m} />}
      </div>
    </section>
  );
}
