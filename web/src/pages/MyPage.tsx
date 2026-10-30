import { useMe } from "@/api/queries";
import { PageStatus } from "@/components/PageStatus";
import { SettingsTab } from "@/features/me/SettingsTab";
import { PortfolioButton } from "@/features/portfolio/PortfolioButton";
import { Icon } from "@/features/verify/shared";

// Figma 08a — 마이페이지. 탭은 "설정"만 — "내 진행"은 Phase 5(FE-10)에서 연다(계획서 FE-05). 포트폴리오 PDF 버튼도 FE-10에서.
// 학교 인증이 끝났으면 제목 옆에 "학교 인증 완료"(Figma 10e ③). 대기 · 반려는 헤더 아래 배너가 알려 준다.
export function MyPage() {
  const me = useMe();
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
      <div role="tablist" aria-label="마이페이지" className="mb-6 mt-6 flex border-b border-line">
        <span role="tab" aria-selected="true" className="relative px-1 pb-3 text-[15px] font-bold text-ink after:absolute after:inset-x-0 after:-bottom-px after:h-[3px] after:rounded-full after:bg-accent">
          설정
        </span>
      </div>
      <SettingsTab me={m} />
    </section>
  );
}
