import { useEffect, useState } from "react";
import { ApiError } from "@/api/client";
import { useMe, usePatchMe, useRoadmap } from "@/api/queries";
import type { Me } from "@/api/types";
import { PageStatus } from "@/components/PageStatus";
import { Button } from "@/components/ui/Button";
import { DeptJobSelector } from "@/features/catalog/DeptJobSelector";
import { useCatalogParams } from "@/features/catalog/useCatalogParams";
import { CourseTable } from "@/features/roadmap/CourseTable";
import { TermChips } from "@/features/roadmap/TermChips";

// Figma 03a · 03b — 학기별 로드맵 (계획서 FE-06 · 명세 A3 · A5 · C13 · C31).
// 학과 과목 전부를 학기 칩으로 보여 주고, 고른 직무의 과목을 강조한다. 학기 칩 범위는 응답의 terms(C31)를 그대로 쓴다.
const defaultTerm = (me: Me, mine: boolean) => (mine && me.cur_year && me.cur_semester ? `${me.cur_year}-${me.cur_semester}` : "1-1");

export function RoadmapPage() {
  const me = useMe();
  if (!me.data) return <PageStatus kind="loading" />;
  return <Roadmap me={me.data} />;
}

function Roadmap({ me }: { me: Me }) {
  const params = useCatalogParams(me);
  const { deptId, entryYear, job, mine, set } = params;
  const roadmap = useRoadmap({ deptId, entryYear, job });
  const patch = usePatchMe();
  const [saved, setSaved] = useState(false);

  // 이 학과에 없는 직무(INVALID_JOB)면 직무를 비우고 다시
  const err = roadmap.error;
  useEffect(() => {
    if (err instanceof ApiError && err.code === "INVALID_JOB") set({ job: "" });
  }, [err, set]);

  const r = roadmap.data;
  const terms = r?.terms ?? [];
  const wanted = params.term ?? defaultTerm(me, mine);
  const current = terms.find((t) => t.term === wanted) ?? terms[0];
  const myYear = entryYear === undefined || entryYear === me.entry_year;
  const canSave = mine && myYear && !!job && job !== (me.target_job?.job_key ?? null);

  return (
    <section className="mx-auto flex max-w-[1200px] flex-col gap-6 px-4 py-10">
      <div>
        <h1 className="text-[32px] font-bold leading-[1.4] text-ink">로드맵</h1>
        <p className="mt-1 text-[15px] text-muted">학과와 희망 직무를 고르면 학기별로 들어야 할 과목을 보여드려요.</p>
      </div>

      <DeptJobSelector
        me={me}
        params={params}
        resolvedYear={r?.entry_year}
        extra={
          r && (
            <span className="mb-2 rounded-full bg-accent-soft px-3 py-1 text-[13px] font-bold text-accent">
              {r.dept.years}년제 · {terms.length}학기
            </span>
          )
        }
      />

      {!mine && (
        <div role="status" className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg bg-accent-soft px-4 py-3 text-sm text-ink">
          <span>다른 학과를 보는 중이에요. 내 정보에는 저장되지 않아요.</span>
          <button type="button" onClick={() => set({ dept: null, year: null, job: null, term: null })} className="font-bold text-accent underline underline-offset-2">
            내 학과로 돌아가기
          </button>
        </div>
      )}
      {(canSave || saved) && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-line bg-panel px-4 py-3 text-sm">
          {canSave ? (
            <>
              <span className="text-ink">이 직무를 내 직무로 저장하면 다음에 열 때도 이 직무로 보여요.</span>
              <Button
                size="sm"
                loading={patch.isPending}
                onClick={() => patch.mutate({ target_job: job }, { onSuccess: () => setSaved(true) })}
                className="ml-auto"
              >
                내 직무로 저장
              </Button>
            </>
          ) : (
            <span role="status" className="text-good">
              내 직무로 저장했어요.
            </span>
          )}
        </div>
      )}

      {roadmap.isPending ? (
        <PageStatus kind="loading" />
      ) : roadmap.isError && !(err instanceof ApiError && err.code === "INVALID_JOB") ? (
        <PageStatus kind="error" onRetry={() => roadmap.refetch()} />
      ) : r && current ? (
        <>
          <section className="rounded-2xl border border-line bg-panel p-5 sm:p-6">
            <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-lg font-bold text-ink">학기별 로드맵</h2>
              <p className="text-[13px] text-muted">학기를 누르면 해당 학기 과목이 아래에 표시돼요</p>
            </div>
            <TermChips terms={terms} selected={current.term} withJob={!!r.job} onSelect={(t) => set({ term: t })} />
          </section>

          <CourseTable
            title={`${current.term}학기 수강 과목`}
            badge={`${current.courses.length}과목 · ${current.credits}학점`}
            courses={current.courses}
            empty="이 학기에 편성된 과목이 없어요."
          />
          {r.unscheduled.length > 0 && <CourseTable title="학기 미정 과목" courses={r.unscheduled} empty="" />}

          <p className="text-xs leading-[1.6] text-muted">
            {r.data_as_of.curriculum_title ?? `${r.entry_year}학년도 교과과정표`} 기준 · 학교 공식 문서가 아니에요 · 관련 자격증 시험과목 칩은 모두 규칙으로 찾은 "추정"이고 사람이 확인한 것만 ✓확정 · 점선 칩은 보조 과목이에요.
          </p>
        </>
      ) : null}
    </section>
  );
}
