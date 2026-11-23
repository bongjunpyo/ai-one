import { useSearchParams } from "react-router";
import { useMe } from "@/api/queries";
import { PageStatus } from "@/components/PageStatus";
import { PageTop } from "@/components/PageTop";
import { ProgressTab } from "@/features/me/ProgressTab";
import { SettingsTab } from "@/features/me/SettingsTab";
import { PortfolioButton } from "@/features/portfolio/PortfolioButton";
import { Icon } from "@/features/verify/shared";

// 시안 D5(C46) · Figma 08a · 08b — 마이페이지. 위 띠: 제목 · 학교 인증 완료 · 포트폴리오 PDF(FE-11) · 이름 줄 · 탭(설정 · 내 진행).
// 고른 탭은 주소(?tab=progress)가 정본. 왼쪽 메뉴가 아니라 위 띠의 탭으로 고른다(11-03 dj).
const TABS = [
  { key: null, label: "설정" },
  { key: "progress", label: "내 진행" },
] as const;

export function MyPage() {
  const me = useMe();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") === "progress" ? "progress" : null;
  if (me.isPending) return <PageStatus kind="loading" />;
  if (!me.data) return null; // RequireAuth가 먼저 막는다
  const m = me.data;
  const sub = [m.name && `${m.name} 님`, m.email, m.school.name, `${m.dept.name} ${m.entry_year}학번`].filter(Boolean).join(" · ");

  return (
    <>
      <PageTop
        className="pb-0! sm:pb-0!"
        title="마이페이지"
        titleExtra={
          m.verification.status === "approved" && (
            <span className="inline-flex h-[30px] items-center gap-1 rounded-full bg-accent-soft px-3 text-[13.5px] font-bold text-accent">
              <Icon name="check" className="size-3.5" />
              학교 인증 완료
            </span>
          )
        }
        actions={<PortfolioButton me={m} />}
        desc={sub}
      >
        <div role="tablist" aria-label="마이페이지" className="fd-tabs">
          {TABS.map((t) => {
            const on = t.key === tab;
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
              </button>
            );
          })}
        </div>
      </PageTop>
      <div role="tabpanel" aria-label={tab ? "내 진행" : "설정"} className="fd-wrap pb-16 pt-8">
        {tab ? <ProgressTab me={m} /> : <SettingsTab me={m} />}
      </div>
    </>
  );
}
