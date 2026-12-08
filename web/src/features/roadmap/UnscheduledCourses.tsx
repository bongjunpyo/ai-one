import { useId, useState } from "react";
import type { RoadmapCourse } from "@/api/types";
import { Chevron } from "@/components/ui/Chevron";
import { svgIcon } from "@/features/certs/CertCardGrid";
import { cx } from "@/lib/cx";
import { CourseGrid } from "./CourseTable";
import { type CourseGroup, groupUnscheduled, nameMatches, OPEN_UP_TO } from "./unscheduled";

// FE-15 (C43) 로드맵 「학기 미정 과목」 — 교양필수 / 대면 / 원격 / 일반선택 묶음, 묶음 접기, 과목명 찾기.
// 공통 교양이 교육과정마다 74 ~ 117개라 한 표로는 읽기 어렵다(DATA-05 ⑤). 큰 묶음은 접어 두고, 찾는 동안에는 찾은 과목이 있는 묶음을 다 편다.
const I_SEARCH = "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-4-4";

export function UnscheduledCourses({ courses }: { courses: RoadmapCourse[] }) {
  const id = useId();
  const [q, setQ] = useState("");
  const groups = groupUnscheduled(courses);
  const [open, setOpen] = useState(() => new Set(groups.filter((g) => g.courses.length <= OPEN_UP_TO).map((g) => g.key)));
  const searching = q.trim().length > 0;
  const shown = groups.map((g) => ({ ...g, courses: g.courses.filter((c) => nameMatches(c, q)) })).filter((g) => g.courses.length > 0);
  const found = shown.reduce((n, g) => n + g.courses.length, 0);
  const allOpen = groups.every((g) => open.has(g.key));
  const toggle = (key: string) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });

  return (
    <section aria-labelledby={id} className="fd-box">
      <div className="mb-2 flex flex-wrap items-center gap-3">
        <h2 id={id} className="fd-h2">
          학기 미정 과목
        </h2>
        <span className="inline-flex h-[30px] items-center rounded-full bg-lav px-3.5 text-[13.5px] font-bold text-navy">
          <span className="fd-num mr-0.5">{courses.length}</span>과목
        </span>
        <div role="search" className="relative w-full sm:ml-auto sm:w-[280px]">
          <span aria-hidden className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-muted">
            {svgIcon(I_SEARCH, "size-[17px]")}
          </span>
          <label htmlFor={`${id}-q`} className="sr-only">
            학기 미정 과목 찾기
          </label>
          <input
            id={`${id}-q`}
            type="search"
            value={q}
            maxLength={40}
            onChange={(e) => setQ(e.target.value)}
            placeholder="과목명으로 찾기"
            className="h-[42px] w-full rounded-xl border border-line bg-panel pl-10 pr-3.5 text-[15px] text-ink shadow-soft placeholder:text-faint focus-visible:outline-2 focus-visible:outline-accent"
          />
        </div>
      </div>
      <div className="mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13.5px] text-sub">
        <p>교과과정표에 학기가 정해지지 않은 과목과 재학 중에 들을 수 있는 공통 교양이에요. 묶음을 눌러 펼쳐 보세요.</p>
        {!searching && groups.length > 1 && (
          <button
            type="button"
            onClick={() => setOpen(allOpen ? new Set() : new Set(groups.map((g) => g.key)))}
            className="ml-auto font-medium text-accent underline underline-offset-[3px] hover:text-navy"
          >
            {allOpen ? "모두 접기" : "모두 펼치기"}
          </button>
        )}
      </div>
      {searching && (
        <p role="status" className="mb-3 text-[13.5px] text-sub">
          {found ? (
            <>
              「{q.trim()}」 찾은 과목 <b className="fd-num text-navy">{found}</b>개
            </>
          ) : (
            `「${q.trim()}」이(가) 들어간 과목이 없어요.`
          )}
        </p>
      )}
      <div className="flex flex-col gap-2.5">
        {shown.map((g) => (
          <Group key={g.key} group={g} total={groups.find((x) => x.key === g.key)!.courses.length} open={searching || open.has(g.key)} onToggle={searching ? undefined : () => toggle(g.key)} />
        ))}
      </div>
    </section>
  );
}

function Group({ group, total, open, onToggle }: { group: CourseGroup; total: number; open: boolean; onToggle?: () => void }) {
  const panelId = useId();
  const done = group.courses.filter((c) => c.my_status === "completed").length;
  return (
    <div className={cx("rounded-2xl border", open ? "border-line-strong" : "border-line")}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`${group.label} ${group.courses.length}과목${done ? ` · 이수 ${done}` : ""}`}
        aria-describedby={group.hint ? `${panelId}-hint` : undefined}
        disabled={!onToggle}
        onClick={onToggle}
        className="flex w-full items-center gap-3 rounded-2xl px-4 py-3 text-left enabled:hover:bg-sky-1 focus-visible:outline-2 focus-visible:outline-accent sm:px-5"
      >
        {/* 글자는 왼쪽 한 덩어리로 줄바꿈하고, 꺾쇠는 오른쪽 가운데에 — 설명 길이에 따라 꺾쇠가 오르내렸다(점검표 #16) */}
        <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
          <span className="text-base font-bold text-navy">{group.label}</span>
          <span className="fd-chip fd-num bg-lav text-navy">{group.courses.length === total ? total : `${group.courses.length} / ${total}`}</span>
          {done > 0 && <span className="fd-chip bg-accent-soft text-accent">이수 {done}</span>}
          {group.hint && (
            <span id={`${panelId}-hint`} className="text-[13px] text-muted">
              {group.hint}
            </span>
          )}
        </span>
        {onToggle && <Chevron open={open} />}
      </button>
      {open && (
        <div id={panelId} className="px-3 pb-3 sm:px-4 sm:pb-4">
          <CourseGrid courses={group.courses} empty="" label={`${group.label} 과목`} unscheduled />
        </div>
      )}
    </div>
  );
}
