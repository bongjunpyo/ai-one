import { useEffect, useMemo, useState } from "react";
import { useBlocker } from "react-router";
import { ApiError } from "@/api/client";
import { useMyCourses, useReplaceMyCourses, useRoadmap } from "@/api/queries";
import type { Me, RoadmapCourse, UserCourse } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { cx } from "@/lib/cx";

// 시안 D5(C43) · Figma 08b 이수 체크 (계획서 FE-10 · C16). 내 학과 · 입학년도 교과과정을 학기 탭으로 하나씩, 바꾼 것은 모아 두었다가 "저장"으로 PUT /me/courses 전체.
// 계획(planned) 과목은 화면에 없지만 서버에 있으면 그대로 돌려보낸다. 저장 안 한 채 다른 화면 · 탭으로 가면 한 번 묻는다.
const LEAVE = "저장하지 않은 이수 체크가 있어요. 그래도 나갈까요?";

export function CompletedCoursesEditor({ me }: { me: Me }) {
  // 내 직무가 있으면 직무 과목에 '직무' 꼬리표(시안 D5)
  const roadmap = useRoadmap({ deptId: me.dept.dept_id, entryYear: me.entry_year, job: me.target_job?.job_key });
  const mine = useMyCourses();
  const [tab, setTab] = useState<string | null>(null);
  const replace = useReplaceMyCourses();
  const saved = useMemo(() => new Set(mine.data?.filter((c) => c.status === "completed").map((c) => c.course_id)), [mine.data]);
  const [checked, setChecked] = useState<Set<string> | null>(null);
  const [dropped, setDropped] = useState(0);
  useEffect(() => {
    if (mine.data && checked === null) setChecked(new Set(saved));
  }, [mine.data, saved, checked]);

  const now = checked ?? saved;
  const changed = (id: string) => now.has(id) !== saved.has(id);
  const diff = new Set([...now, ...saved]).size - [...now].filter((id) => saved.has(id)).length;
  const dirty = diff > 0;

  const blocker = useBlocker(dirty);
  useEffect(() => {
    if (blocker.state !== "blocked") return;
    if (window.confirm(LEAVE)) blocker.proceed();
    else blocker.reset();
  }, [blocker]);
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  function toggle(ids: string[], on: boolean) {
    replace.reset();
    setChecked((prev) => {
      const next = new Set(prev ?? saved);
      for (const id of ids) {
        if (on) next.add(id);
        else next.delete(id);
      }
      return next;
    });
  }
  function save() {
    const prev = new Map((mine.data ?? []).map((c) => [c.course_id, c]));
    // PUT은 통째로 교체 — 서버에 있던 이수 연도 · 학기와 계획 과목은 그대로 돌려보내야 지워지지 않는다
    const items = (skip: Set<string>): UserCourse[] => [
      ...[...now].filter((id) => !skip.has(id)).map((id) => ({ ...(prev.get(id) ?? { course_id: id }), status: "completed" as const })),
      ...(mine.data ?? []).filter((c) => c.status === "planned" && !now.has(c.course_id) && !skip.has(c.course_id)),
    ];
    const done = (result: UserCourse[]) => setChecked(new Set(result.filter((c) => c.status === "completed").map((c) => c.course_id)));
    setDropped(0);
    replace.mutate(items(new Set()), {
      onSuccess: done,
      onError: (err) => {
        // 교과과정 자료에서 없어진 과목(UNKNOWN_COURSE)은 화면에 없어 뺄 수도 없다 — 빼고 한 번 더 저장한다
        const ids = err instanceof ApiError && err.code === "UNKNOWN_COURSE" ? (err.details?.course_ids as string[] | undefined) : undefined;
        if (ids?.length) replace.mutate(items(new Set(ids)), { onSuccess: (r) => (setDropped(ids.length), done(r)) });
      },
    });
  }

  const current = me.cur_year && me.cur_semester ? `${me.cur_year}-${me.cur_semester}` : null;
  const groups = [
    ...(roadmap.data?.terms.map((t) => ({ key: t.term, courses: t.courses })) ?? []),
    ...(roadmap.data?.unscheduled.length ? [{ key: "학기 미정", courses: roadmap.data.unscheduled }] : []),
  ].filter((g) => g.courses.length);
  const active = groups.find((g) => g.key === tab) ?? groups.find((g) => g.key === current) ?? groups[0];

  return (
    <section aria-labelledby="completed-title" className="fd-box flex flex-col gap-4">
      <div>
        <div className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1">
          <h2 id="completed-title" className="fd-h2">
            이수 체크
          </h2>
          <span aria-hidden className="text-lg text-[#aaa]">
            /
          </span>
          <span className="text-lg font-medium text-sub">학기별 내 교육과정</span>
        </div>
        <p className="mt-1.5 text-[13px] text-muted">
          {roadmap.data?.data_as_of?.curriculum_title?.replaceAll("_", " · ") ?? `${me.entry_year}학년도 교과과정 · ${me.dept.name}`}. 체크한 뒤 <b>저장</b>해야 로드맵과
          진행률에 반영돼요.
        </p>
      </div>

      {roadmap.isPending || mine.isPending ? (
        <p role="status" className="py-6 text-center text-sm text-muted">
          불러오는 중이에요
        </p>
      ) : roadmap.isError || mine.isError ? (
        <p role="alert" className="py-6 text-center text-sm text-muted">
          교과과정을 불러오지 못했어요.
        </p>
      ) : (
        <div className="flex flex-col gap-4">
          <div role="tablist" aria-label="학기" className="flex flex-wrap gap-2">
            {groups.map((g) => {
              const on = g === active;
              const done = g.courses.filter((c) => now.has(c.course_id)).length;
              return (
                <button
                  key={g.key}
                  type="button"
                  role="tab"
                  aria-selected={on}
                  onClick={() => setTab(g.key)}
                  className={cx(
                    "inline-flex h-10 items-center gap-1.5 rounded-full border px-[18px] text-[15px] font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
                    on ? "border-accent bg-accent text-white" : "border-line bg-panel text-ink hover:border-accent/50",
                  )}
                >
                  <span className={/\d/.test(g.key) ? "fd-num" : undefined}>{g.key}</span>
                  <small className={cx("fd-num text-xs font-normal", on ? "text-white/85" : "text-muted")}>
                    {done}/{g.courses.length}
                  </small>
                </button>
              );
            })}
          </div>
          {active && (
            <TermGroup
              key={active.key}
              term={active.key}
              courses={active.courses}
              current={active.key === current}
              isOn={(id) => now.has(id)}
              changed={changed}
              onToggle={toggle}
              disabled={replace.isPending}
            />
          )}
        </div>
      )}

      <div className="sticky bottom-3 flex flex-wrap items-center justify-end gap-3 rounded-2xl border border-line bg-panel/95 px-3 py-2.5 shadow-soft backdrop-blur">
        <p role="status" className="mr-auto pl-1 text-sm text-muted">
          {replace.isError ? (
            <span className="text-bad">저장하지 못했어요. 다시 시도해 주세요.</span>
          ) : dirty ? (
            <>
              <b className="text-warn">바뀐 과목 {diff}개</b> · 저장하지 않았어요
            </>
          ) : replace.isSuccess ? (
            dropped ? `저장했어요 · 교과과정에 없는 과목 ${dropped}개는 뺐어요` : "저장했어요"
          ) : (
            "바뀐 과목 없음"
          )}
        </p>
        {dirty && (
          <Button variant="secondary" size="sm" disabled={replace.isPending} onClick={() => (replace.reset(), setChecked(new Set(saved)))}>
            되돌리기
          </Button>
        )}
        <Button size="sm" className="px-6" disabled={!dirty} loading={replace.isPending} onClick={save}>
          저장
        </Button>
      </div>
    </section>
  );
}

type GroupProps = {
  term: string;
  courses: RoadmapCourse[];
  current: boolean;
  isOn: (id: string) => boolean;
  changed: (id: string) => boolean;
  onToggle: (ids: string[], on: boolean) => void;
  /** 저장하는 동안 잠근다 — 그 사이 체크는 서버 응답에 덮여 사라지므로 */
  disabled: boolean;
};

function TermGroup({ term, courses, current, isOn, changed, onToggle, disabled }: GroupProps) {
  const on = courses.filter((c) => isOn(c.course_id));
  const all = on.length === courses.length;
  return (
    <div role="group" aria-label={`${term} 과목`} className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center gap-2 px-1 pb-1 text-[13px]">
        <b className="text-sm text-navy">{term}</b>
        {current && <span className="fd-chip bg-accent-soft text-accent">이번 학기</span>}
        <span className="text-sub">
          {courses.length}과목 중 {on.length}개 · {on.reduce((n, c) => n + (c.credits ?? 0), 0)}학점
        </span>
        <label className="ml-auto flex cursor-pointer items-center gap-1.5 text-sub">
          <input type="checkbox" checked={all} disabled={disabled} onChange={() => onToggle(courses.map((c) => c.course_id), !all)} aria-label={`${term} 전체`} className="size-[15px] accent-accent" />
          이 학기 전체
        </label>
      </div>
      {courses.map((c) => (
        <label key={c.course_id} className={cx("flex cursor-pointer items-center gap-3.5 rounded-lg border px-4 py-3.5 hover:border-accent/40 sm:px-5", changed(c.course_id) ? "border-[#f5d9b9] bg-warn-soft/60" : "border-line bg-panel")}>
          <input type="checkbox" checked={isOn(c.course_id)} disabled={disabled} onChange={(e) => onToggle([c.course_id], e.target.checked)} className="size-5 shrink-0 accent-accent" />
          <span className="min-w-0 flex-1 text-[15.5px] font-medium text-ink">
            {c.name}
            {c.job_match && <span className="fd-chip ml-1.5 h-5 bg-[#eeefff] px-2 text-[11px] text-[#5a62c9]">직무</span>}
            {changed(c.course_id) && <span className="ml-1.5 text-[11px] font-bold text-warn">바뀜</span>}
          </span>
          <span className="flex shrink-0 items-center gap-3 text-[13px] text-sub">
            {c.category && <span className="fd-chip bg-bg text-sub">{c.category}</span>}
            {c.credits != null && (
              <span>
                <span className="fd-num font-semibold">{c.credits}</span>학점
              </span>
            )}
          </span>
        </label>
      ))}
    </div>
  );
}
