import { useRef } from "react";
import { useCert, useDeptCerts, useMe } from "@/api/queries";
import type { Me } from "@/api/types";
import { PageStatus } from "@/components/PageStatus";
import { DeptJobSelector } from "@/features/catalog/DeptJobSelector";
import { useCatalogParams } from "@/features/catalog/useCatalogParams";
import { CertCardGrid, NoDetailList } from "@/features/certs/CertCardGrid";
import { CertDetailPanel } from "@/features/certs/CertDetailPanel";

// Figma 04 — 자격증 (계획서 FE-07 · 명세 A6 · A7 · C19 · C24). 학과 소개 페이지가 안내한 자격을 직무 관련도 순으로,
// 카드를 고르면 아래에 상세. 고른 자격은 ?cert — 로드맵의 시험과목 칩 · 자격 단계에서 학과 목록에 없는 자격으로도 온다.
// /certs는 11-06까지 로그인 뒤에만(dj 10-20). 로그인 전 공개는 그 뒤 라우트만 바꾸면 된다(상세는 이미 로그인 전 안내를 가짐 — #57).
export function CertsPage() {
  const me = useMe();
  if (!me.data) return <PageStatus kind="loading" />;
  return <Certs me={me.data} />;
}

function Certs({ me }: { me: Me }) {
  const params = useCatalogParams(me);
  const { deptId, entryYear, job, mine, set } = params;
  const list = useDeptCerts({ deptId, entryYear, job });
  const cards = list.data?.items ?? [];
  const withDetail = cards.filter((c) => c.has_detail && c.cert_id);
  const selected = params.cert ?? withDetail[0]?.cert_id ?? null;
  const detail = useCert(selected, { deptId, entryYear, job }, { ensureSession: true });
  const detailRef = useRef<HTMLDivElement>(null);

  function pick(certId: string) {
    set({ cert: certId });
    detailRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  }

  return (
    <section className="mx-auto flex max-w-[1200px] flex-col gap-6 px-4 py-10">
      <div>
        <h1 className="text-[32px] font-bold leading-[1.4] text-ink">자격증</h1>
        <p className="mt-1 text-[15px] text-muted">희망 직무에 필요한 자격증을 추천해 드려요. 카드를 누르면 응시 요건과 일정을 볼 수 있어요.</p>
      </div>

      <DeptJobSelector me={me} params={params} resolvedYear={list.data?.entry_year} />

      {!mine && (
        <div role="status" className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg bg-accent-soft px-4 py-3 text-sm text-ink">
          <span>다른 학과를 보는 중이에요. 내 정보에는 저장되지 않아요.</span>
          <button type="button" onClick={() => set({ dept: null, year: null, job: null, cert: null })} className="font-bold text-accent underline underline-offset-2">
            내 학과로 돌아가기
          </button>
        </div>
      )}

      {list.isPending ? (
        <PageStatus kind="loading" />
      ) : list.isError ? (
        <PageStatus kind="error" onRetry={() => list.refetch()} />
      ) : (
        <>
          <section className="flex flex-col gap-3">
            <h2 className="flex flex-wrap items-baseline gap-x-2 text-lg font-bold text-ink">
              <span>
                추천 자격증 <span className="text-accent">{withDetail.length}개</span>
              </span>
              <span className="text-[13px] font-normal text-muted">직무 관련도 순 · 학과 소개 페이지가 안내한 자격증</span>
            </h2>
            {list.data?.note && <p className="text-[13px] text-muted">{list.data.note}</p>}
            {withDetail.length ? (
              <CertCardGrid cards={cards} selected={selected} onSelect={pick} />
            ) : (
              <p className="rounded-xl border border-line bg-panel px-4 py-6 text-center text-sm text-muted">이 학과가 안내한 자격증 중 상세 자료가 있는 자격증이 아직 없어요.</p>
            )}
          </section>

          <div ref={detailRef} className="scroll-mt-24">
            {selected &&
              (detail.isPending ? (
                <PageStatus kind="loading" />
              ) : detail.isError ? (
                <p className="rounded-xl border border-line bg-panel px-4 py-6 text-center text-sm text-muted">자격증 정보를 불러오지 못했어요.</p>
              ) : (
                detail.data && <CertDetailPanel key={detail.data.cert_id} detail={detail.data} loggedIn onLadder={pick} />
              ))}
          </div>

          <NoDetailList cards={cards} />
          <p className="text-xs text-muted">학과 소개 페이지 · Q-Net 자료 기준 · 학교 공식 문서가 아니에요.</p>
        </>
      )}
    </section>
  );
}
