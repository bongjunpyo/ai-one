import { useSearchParams } from "react-router";
import { useAdminVerifications, useMe } from "@/api/queries";
import { PageStatus } from "@/components/PageStatus";
import { PageTop } from "@/components/PageTop";
import { ApprovalsTab } from "@/features/admin/ApprovalsTab";
import { MembersTab } from "@/features/admin/MembersTab";
import { ProgressTab } from "@/features/me/ProgressTab";
import { SettingsTab } from "@/features/me/SettingsTab";
import { PortfolioButton } from "@/features/portfolio/PortfolioButton";
import { cx } from "@/lib/cx";
import { Icon } from "@/features/verify/shared";

// 시안 D5(C46) · Figma 08a · 08b — 마이페이지. 위 띠: 제목 · 학교 인증 완료 · 포트폴리오 PDF(FE-11) · 이름 줄 · 탭(설정 · 내 진행).
// 고른 탭은 주소(?tab=progress)가 정본. 왼쪽 메뉴가 아니라 위 띠의 탭으로 고른다(11-03 dj).
// 관리자(C41, FE-14 시안 a1~a5)는 "설정" · "학교 인증 승인"(?tab=approvals, 11-02~12-01 이름 「로그인 승인」 — 점검표 #25) · "회원 탈퇴 처리"(?tab=members). 내 진행 · PDF는 없다.
type Tab = { key: string | null; label: string };
const STUDENT_TABS: Tab[] = [
  { key: null, label: "설정" },
  { key: "progress", label: "내 진행" },
];
const ADMIN_TABS: Tab[] = [
  { key: null, label: "설정" },
  { key: "approvals", label: "학교 인증 승인" },
  { key: "members", label: "회원 탈퇴 처리" },
];

const pill = "inline-flex h-[30px] items-center gap-1 rounded-full px-3 text-[13.5px] font-bold";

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
    <>
      <PageTop
        className="pb-0! sm:pb-0!"
        title="마이페이지"
        titleExtra={
          admin ? (
            <span className={cx(pill, "bg-navy text-white")}>
              <Icon name="shield" className="size-3.5" />
              관리자
            </span>
          ) : (
            m.verification.status === "approved" && (
              <span className={cx(pill, "bg-accent-soft text-accent")}>
                <Icon name="check" className="size-3.5" />
                학교 인증 완료
              </span>
            )
          )
        }
        actions={admin ? undefined : <PortfolioButton me={m} />}
        desc={sub}
      >
        <div role="tablist" aria-label="마이페이지" className="fd-tabs">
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
                className="fd-tab hover:text-accent focus-visible:outline-2 focus-visible:outline-accent"
              >
                {t.label}
                {badge && (
                  <span
                    aria-label={`대기 ${pendingCount}건`}
                    className="fd-num ml-1.5 inline-grid h-[22px] min-w-[22px] place-items-center rounded-full bg-accent px-1.5 align-[2px] text-xs font-bold text-white"
                  >
                    {pendingCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </PageTop>
      <div role="tabpanel" aria-label={tab.label} className="fd-wrap pb-16 pt-8">
        {tab.key === "progress" ? <ProgressTab me={m} /> : tab.key === "approvals" ? <ApprovalsTab /> : tab.key === "members" ? <MembersTab /> : <SettingsTab me={m} />}
      </div>
    </>
  );
}
