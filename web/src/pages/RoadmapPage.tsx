import { useEffect, useState } from "react";
import { ApiError } from "@/api/client";
import { useMe, usePatchMe, useRoadmap } from "@/api/queries";
import type { Me } from "@/api/types";
import { PageStatus } from "@/components/PageStatus";
import { PageTop } from "@/components/PageTop";
import { Button } from "@/components/ui/Button";
import { DeptJobSelector } from "@/features/catalog/DeptJobSelector";
import { useCatalogParams } from "@/features/catalog/useCatalogParams";
import { CourseTable } from "@/features/roadmap/CourseTable";
import { UnscheduledCourses } from "@/features/roadmap/UnscheduledCourses";
import { TermChips } from "@/features/roadmap/TermChips";

// 시안 D2(C46) · Figma 03a · 03b — 학기별 로드맵 (계획서 FE-06 · 명세 A3 · A5 · C13 · C31).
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
    <>
      <PageTop title="로드맵" desc="학과와 희망 직무를 고르면 학기별로 들어야 할 과목을 보여드려요.">
        <div className="mt-6">
          <DeptJobSelector
            me={me}
            params={params}
            resolvedYear={r?.entry_year}
            extra={
              r && (
                <span className="mb-2 inline-flex h-9 items-center rounded-full bg-lav px-4 text-sm font-bold text-navy">
                  {r.dept.years}년제 · {terms.length}학기
                </span>
              )
            }
          />
        </div>
      </PageTop>
      <div className="fd-wrap flex flex-col gap-6 pb-16 pt-8">

      {!mine && (
        <div role="status" className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-2xl bg-lav px-5 py-3.5 text-sm text-navy">
          <span>다른 학과를 보는 중이에요. 내 정보에는 저장되지 않아요.</span>
          <button type="button" onClick={() => set({ dept: null, year: null, job: null, term: null })} className="font-bold text-accent underline underline-offset-2">
            내 학과로 돌아가기
          </button>
        </div>
      )}
      {(canSave || saved) && (
        <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-line-strong bg-panel px-5 py-3.5 text-sm shadow-box">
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
          <section className="fd-box">
            <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="fd-h2">학기별 로드맵</h2>
              <p className="text-sm text-sub">학기를 누르면 해당 학기 과목이 아래에 표시돼요</p>
            </div>
            <TermChips terms={terms} selected={current.term} withJob={!!r.job} onSelect={(t) => set({ term: t })} />
          </section>

          <CourseTable
            title={`${current.term}학기 수강 과목`}
            badge={`${current.courses.length}과목 · ${current.credits}학점`}
            courses={current.courses}
            empty="이 학기에 편성된 과목이 없어요."
          />
          {r.unscheduled.length > 0 && <UnscheduledCourses key={`${r.dept.dept_id}-${r.entry_year}`} courses={r.unscheduled} />}
        </>
      ) : null}
      </div>
    </>
  );
}
