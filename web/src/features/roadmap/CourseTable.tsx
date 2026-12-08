import { useId, useState } from "react";
import { Link } from "react-router";
import type { CourseHelp, RoadmapCourse } from "@/api/types";
import { cx } from "@/lib/cx";
import { onlySemester } from "./unscheduled";

// 시안 D2 수강 과목 표. 마지막 칸은 "관련 자격증 시험과목" — 도움이 되는 시험과목만 보여 주고 확인 여부(✓ · 추정/확정)는 표시하지 않는다(C36, 제품 원칙 §2).
// Figma의 "이 직무에 필요한 이유" 칸은 근거 자료가 없어 쓰지 않는다(판정은 코드 — dj 10-28).
const PHASE: Record<CourseHelp["phase"], string> = { written: "필기", practical: "실기", section: "과목별", required_course: "이수형" };
const SESSION: Record<string, string> = { summer: "여름 계절", winter: "겨울 계절" };
const SHOWN = 2;

// 칩 글자는 "자격증 · 시험과목(필기/실기)"만(dj 10-30). 보조는 점선이고, title · aria-label에 핵심/보조를 붙인다.
const helpText = (h: CourseHelp) => `${h.cert_name} · ${h.subject_name}(${PHASE[h.phase]})`;
const labels = (h: CourseHelp) => ` · ${h.strength === "core" ? "핵심" : "보조"}`;
// 핵심을 먼저, 같으면 사람이 확인한 연결을 앞으로(순서만 — 표시는 하지 않는다)
const rank = (h: CourseHelp) => (h.strength === "core" ? 0 : 2) + (h.confidence === "confirmed" ? 0 : 1);

type Props = { title: string; courses: RoadmapCourse[]; empty: string; badge?: string };

export function CourseTable({ title, courses, empty, badge }: Props) {
  const id = useId();
  return (
    <section className="fd-box">
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <h2 id={id} className="fd-h2">
          {title}
        </h2>
        {badge && <span className="inline-flex h-[30px] items-center rounded-full bg-lav px-3.5 text-[13.5px] font-bold text-navy">{badge}</span>}
        {/* 칩의 실선 · 점선 뜻(점검표 #28) */}
        {courses.some((c) => c.helps.length > 0) && (
          <p className="flex items-center gap-1.5 text-[12.5px] text-muted sm:ml-auto">
            관련 자격증
            <span aria-hidden className="inline-block h-3.5 w-6 rounded-full border border-[#d2c8f6] bg-[#f6f3ff]" /> 핵심 시험과목
            <span aria-hidden className="inline-block h-3.5 w-6 rounded-full border border-dashed border-line bg-panel" /> 보조
          </p>
        )}
      </div>
      <CourseGrid labelledBy={id} courses={courses} empty={empty} />
    </section>
  );
}

/** 과목 표 — 학기 표와 학기 미정 묶음(FE-15)이 같이 쓴다. unscheduled면 「1학기만」 · 「2학기만」을 단다(학기 표에서는 학기가 곧 그 학기라 뺀다). */
export function CourseGrid({ courses, empty, labelledBy, label, unscheduled = false }: { courses: RoadmapCourse[]; empty: string; labelledBy?: string; label?: string; unscheduled?: boolean }) {
  return (
    <div className="overflow-x-auto rounded-[14px] border border-line">
      {/* 좁은 화면에서는 표를 옆으로 밀어야 했고 「관련 자격증」 열이 아예 안 보였다(점검표 #07) — sm 미만은 과목마다 한 덩어리로 쌓는다 */}
      {/* 학기 미정은 묶음마다 표가 따로라 열 너비를 고정해 줄을 맞춘다 */}
      <table aria-labelledby={labelledBy} aria-label={label} className={cx("w-full border-collapse text-[15px] max-sm:block sm:min-w-[720px]", unscheduled && "sm:table-fixed")}>
        <thead className="bg-bg text-left text-sm text-sub max-sm:hidden">
          <tr>
            <th className="px-[18px] py-3 font-medium">과목명</th>
            <th className="w-28 px-3 py-3 font-medium">이수 구분</th>
            <th className="w-24 px-3 py-3 font-medium">학점</th>
            <th className={cx("px-3 py-3 font-medium", unscheduled && "w-[34%]")}>관련 자격증 시험과목</th>
          </tr>
        </thead>
        <tbody className="max-sm:block">
          {courses.length === 0 ? (
            <tr>
              <td colSpan={4} className="px-4 py-8 text-center text-muted max-sm:block">
                {empty}
              </td>
            </tr>
          ) : (
            courses.map((c) => <Row key={c.course_id} c={c} unscheduled={unscheduled} />)
          )}
        </tbody>
      </table>
    </div>
  );
}

function Row({ c, unscheduled }: { c: RoadmapCourse; unscheduled: boolean }) {
  const only = unscheduled ? onlySemester(c) : null;
  const [all, setAll] = useState(false);
  const helps = [...c.helps].sort((a, b) => rank(a) - rank(b));
  const shown = all ? helps : helps.slice(0, SHOWN);
  return (
    <tr data-job-match={c.job_match} className={cx("border-t border-[#f0edf5] align-middle first:border-t-0 max-sm:flex max-sm:flex-wrap max-sm:items-center max-sm:gap-x-2 max-sm:border-l-4 max-sm:px-3.5 max-sm:py-3", c.job_match ? "bg-sky-1 max-sm:border-l-accent" : "max-sm:border-l-transparent")}>
      <td className={cx("px-[18px] py-3.5 max-sm:block max-sm:w-full max-sm:p-0 sm:border-l-4", c.job_match ? "sm:border-l-accent" : "sm:border-l-transparent")}>
        <div className="flex flex-wrap items-center gap-2">
          <span data-name className="text-base font-bold text-ink">
            {c.name}
          </span>
          {c.job_match && <Tag className="bg-accent text-white">직무 과목</Tag>}
          {c.my_status === "completed" && <Tag className="bg-accent-soft text-accent">이수</Tag>}
          {c.my_status === "planned" && <Tag className="bg-bg text-muted">이수 예정</Tag>}
          {c.session && <Tag className="bg-warn-soft text-warn">{SESSION[c.session] ?? "계절"}</Tag>}
          {c.ncs && <Tag className="bg-panel text-sub shadow-[inset_0_0_0_1px_#d9d5e6]">NCS</Tag>}
          {c.field_based && <Tag className="bg-panel text-sub shadow-[inset_0_0_0_1px_#d9d5e6]">현장실습</Tag>}
          {only && <Tag className="bg-lav text-navy">{only}</Tag>}
        </div>
        {c.liberal?.note && <p className="mt-1 text-[13px] leading-snug text-sub">{c.liberal.note}</p>}
      </td>
      <td className="px-3 py-3.5 max-sm:mt-2 max-sm:block max-sm:p-0">{c.category ? <Tag className={c.category === "전공" ? "bg-good-soft text-good" : "bg-bg text-sub"}>{c.category}</Tag> : "—"}</td>
      <td className="px-3 py-3.5 text-ink max-sm:mt-2 max-sm:block max-sm:p-0">{c.credits != null ? <><span className="fd-num font-semibold">{c.credits}</span><span className="ml-0.5 text-[13px] text-sub">학점</span></> : "—"}</td>
      <td className={cx("px-3 py-3.5 max-sm:block max-sm:w-full max-sm:p-0", helps.length > 0 && "max-sm:mt-2.5", helps.length === 0 && "max-sm:hidden")}>
        {helps.length === 0 ? (
          <span className="text-muted">—</span>
        ) : (
          <div className="flex flex-wrap items-center gap-1.5">
            {shown.map((h, i) => (
              <Link
                key={`${h.cert_id}-${h.phase}-${h.subject_name}-${i}`}
                to={`/certs?cert=${encodeURIComponent(h.cert_id)}`}
                title={helpText(h) + labels(h)}
                aria-label={helpText(h) + labels(h)}
                className={cx("inline-flex h-[30px] items-center whitespace-nowrap rounded-full border px-3 text-[13px] text-navy hover:border-accent", h.strength === "core" ? "border-[#d2c8f6] bg-[#f6f3ff]" : "border-dashed border-line bg-panel")}
              >
                {helpText(h)}
              </Link>
            ))}
            {helps.length > SHOWN && (
              <button type="button" onClick={() => setAll(!all)} className="text-[13px] font-medium text-accent underline underline-offset-[3px] hover:text-navy">
                {all ? "접기" : `+${helps.length - SHOWN}개 더`}
              </button>
            )}
          </div>
        )}
      </td>
    </tr>
  );
}

const Tag = ({ className, children }: { className: string; children: React.ReactNode }) => (
  <span className={cx("inline-flex h-6 items-center whitespace-nowrap rounded-full px-2.5 text-xs font-bold", className)}>{children}</span>
);
