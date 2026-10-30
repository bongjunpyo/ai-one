import { useId, useState } from "react";
import { Link } from "react-router";
import type { CourseHelp, RoadmapCourse } from "@/api/types";
import { cx } from "@/lib/cx";

// Figma 03a 수강 과목 표 · CourseRow(7:116). 마지막 칸은 "관련 자격증 시험과목" — 규칙으로 찾은 연결은 "추정", 사람이 확인한 것만 "확정"(제품 원칙 §2).
// Figma의 "이 직무에 필요한 이유" 칸은 근거 자료가 없어 쓰지 않는다(판정은 코드 — dj 10-28).
const PHASE: Record<CourseHelp["phase"], string> = { written: "필기", practical: "실기", section: "과목별", required_course: "이수형" };
const SESSION: Record<string, string> = { summer: "여름 계절", winter: "겨울 계절" };
const SHOWN = 2;

// 칩 글자는 "자격증 · 시험과목(필기/실기)"만(dj 10-30). 보조는 점선, 확정만 ✓확정 — "추정"을 포함한 전체 글은 title · aria-label로(제품 원칙 §2, 화면 아래 설명 줄은 dj 10-30에 뺌)
const helpText = (h: CourseHelp) => `${h.cert_name} · ${h.subject_name}(${PHASE[h.phase]})`;
const labels = (h: CourseHelp) => ` · ${h.strength === "core" ? "핵심" : "보조"} · ${h.confidence === "confirmed" ? "확정" : "추정"}`;
// 핵심 · 확정을 먼저
const rank = (h: CourseHelp) => (h.strength === "core" ? 0 : 2) + (h.confidence === "confirmed" ? 0 : 1);

type Props = { title: string; courses: RoadmapCourse[]; empty: string; badge?: string };

export function CourseTable({ title, courses, empty, badge }: Props) {
  const id = useId();
  return (
    <section className="rounded-2xl border border-line bg-panel p-5 sm:p-6">
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <h2 id={id} className="text-lg font-bold text-ink">
          {title}
        </h2>
        {badge && <span className="rounded-full bg-accent-soft px-2.5 py-0.5 text-[13px] font-bold text-accent">{badge}</span>}
      </div>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table aria-labelledby={id} className="w-full min-w-[720px] border-collapse text-sm">
          <thead className="bg-bg text-left text-[13px] text-muted">
            <tr>
              <th className="px-4 py-2.5 font-medium">과목명</th>
              <th className="w-24 px-3 py-2.5 font-medium">이수 구분</th>
              <th className="w-20 px-3 py-2.5 font-medium">학점</th>
              <th className="px-3 py-2.5 font-medium">관련 자격증 시험과목</th>
            </tr>
          </thead>
          <tbody>
            {courses.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-muted">
                  {empty}
                </td>
              </tr>
            ) : (
              courses.map((c) => <Row key={c.course_id} c={c} />)
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Row({ c }: { c: RoadmapCourse }) {
  const [all, setAll] = useState(false);
  const helps = [...c.helps].sort((a, b) => rank(a) - rank(b));
  const shown = all ? helps : helps.slice(0, SHOWN);
  return (
    <tr data-job-match={c.job_match} className={cx("border-t border-line align-top", c.job_match && "bg-accent-soft/40")}>
      <td className={cx("border-l-4 px-4 py-3", c.job_match ? "border-l-accent" : "border-l-transparent")}>
        <div className="flex flex-wrap items-center gap-1.5">
          <span data-name className="font-bold text-ink">
            {c.name}
          </span>
          {c.job_match && <Tag className="bg-accent text-white">직무 과목</Tag>}
          {c.my_status === "completed" && <Tag className="bg-good-soft text-good">이수</Tag>}
          {c.my_status === "planned" && <Tag className="bg-bg text-muted">이수 예정</Tag>}
          {c.session && <Tag className="bg-warn-soft text-warn">{SESSION[c.session] ?? "계절"}</Tag>}
          {c.ncs && <Tag className="border border-line text-muted">NCS</Tag>}
          {c.field_based && <Tag className="border border-line text-muted">현장실습</Tag>}
        </div>
      </td>
      <td className="px-3 py-3">{c.category ? <Tag className={c.category === "전공" ? "bg-accent-soft text-accent" : "bg-bg text-muted"}>{c.category}</Tag> : "—"}</td>
      <td className="px-3 py-3 text-ink">{c.credits != null ? `${c.credits}학점` : "—"}</td>
      <td className="px-3 py-3">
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
                className={cx(
                  "rounded-md border px-2 py-0.5 text-xs hover:border-accent",
                  h.strength !== "core" && "border-dashed",
                  h.confidence === "confirmed" ? "border-accent/40 bg-accent-soft text-accent" : "border-line bg-panel text-ink",
                )}
              >
                {helpText(h)}
                {h.confidence === "confirmed" && <span className="ml-1 font-bold">✓확정</span>}
              </Link>
            ))}
            {helps.length > SHOWN && (
              <button type="button" onClick={() => setAll(!all)} className="text-xs text-muted underline underline-offset-2 hover:text-ink">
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
  <span className={cx("inline-block whitespace-nowrap rounded px-1.5 py-0.5 text-[11px] font-bold", className)}>{children}</span>
);
