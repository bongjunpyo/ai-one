import { useSearchParams } from "react-router";
import { useMe } from "@/api/queries";
import { PageStatus } from "@/components/PageStatus";
import { ProgressTab } from "@/features/me/ProgressTab";
import { SettingsTab } from "@/features/me/SettingsTab";
import { PortfolioButton } from "@/features/portfolio/PortfolioButton";
import { cx } from "@/lib/cx";
import { Icon } from "@/features/verify/shared";

// Figma 08a · 08b — 마이페이지. 탭은 "설정" · "내 진행"(FE-10), 고른 탭은 주소(?tab=progress)가 정본. 포트폴리오 PDF 버튼은 FE-11.
const TABS = [
  { key: null, label: "설정" },
  { key: "progress", label: "내 진행" },
] as const;
// 학교 인증이 끝났으면 제목 옆에 "학교 인증 완료"(Figma 10e ③). 대기 · 반려는 헤더 아래 배너가 알려 준다.
export function MyPage() {
  const me = useMe();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") === "progress" ? "progress" : null;
  if (me.isPending) return <PageStatus kind="loading" />;
  if (!me.data) return null; // RequireAuth가 먼저 막는다
  const m = me.data;
  const sub = [m.name && `${m.name} 님`, m.email, m.school.name, `${m.dept.name} ${m.entry_year}학번`].filter(Boolean).join(" · ");

  return (
    <section className="mx-auto max-w-[1200px] px-4 py-10">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-[32px] font-bold leading-[1.4] text-ink">마이페이지</h1>
        {m.verification.status === "approved" && (
          <span className="inline-flex items-center gap-1 rounded-full bg-accent-soft px-2.5 py-1 text-[13px] font-bold text-accent">
            <Icon name="check" className="size-3.5" />
            학교 인증 완료
          </span>
        )}
        <PortfolioButton me={m} />
      </div>
      <p className="mt-1 text-[15px] text-muted">{sub}</p>
      <div role="tablist" aria-label="마이페이지" className="mb-6 mt-6 flex gap-6 border-b border-line">
        {TABS.map((t) => {
          const on = t.key === tab;
          return (
            <button
              key={t.label}
              type="button"
              role="tab"
              aria-selected={on}
              onClick={() => !on && setSp(t.key ? { tab: t.key } : {}, { replace: true })}
              className={cx(
                "relative px-1 pb-3 text-[15px] focus-visible:outline-2 focus-visible:outline-accent",
                on ? "font-bold text-ink after:absolute after:inset-x-0 after:-bottom-px after:h-[3px] after:rounded-full after:bg-accent" : "font-medium text-muted hover:text-ink",
              )}
            >
              {t.label}
            </button>
          );
        })}
      </div>
      <div role="tabpanel" aria-label={tab ? "내 진행" : "설정"}>{tab ? <ProgressTab me={m} /> : <SettingsTab me={m} />}</div>
    </section>
  );
}
