import { useId, useState } from "react";
import type { CertDetail, ExamSubject, LinkedCourse } from "@/api/types";
import { cx } from "@/lib/cx";

// Figma 04 시험 과목 — 과목마다 이 학과에서 도움이 되는 과목(학기 · 핵심/보조). 직무 과목은 강조하고 먼저.
// 칩 글자는 "학기 과목명"만(dj 10-30 — 꼬리표가 많아 읽기 어려움). 보조는 점선이고, 핵심/보조는 title · 화면 읽기 프로그램(sr-only)에 남긴다.
// 확인 여부(✓ · 추정/확정)는 표시하지 않는다 — 데이터 confidence에만(C36, 제품 원칙 §2).
// 로그인 전이면 서버가 연결 과목을 비워서 주므로, "없음"과 구분되게 로그인 안내를 보여 준다(이슈 #57).
const SHOWN = 3;
const rank = (c: LinkedCourse) => (c.job_match ? 0 : 2) + (c.strength === "core" ? 0 : 1);
const term = (c: LinkedCourse) => (c.year && c.semester ? `${c.year}-${c.semester}` : "학기 미정");
const labels = (c: LinkedCourse) => ` · ${c.strength === "core" ? "핵심" : "보조"}`;

export function SubjectsBlock({ subjects, loggedIn }: { subjects: CertDetail["subjects"]; loggedIn: boolean }) {
  const id = useId();
  const groups: [string, ExamSubject[]][] = [
    ["필기", subjects.written],
    ["실기", subjects.practical],
    ["기타", subjects.other ?? []],
  ];
  const any = groups.some(([, list]) => list.length);
  return (
    <section aria-labelledby={id} className="fd-inbox flex flex-col gap-3">
      <h3 id={id} className="text-[19px] font-bold text-accent">
        시험 과목
      </h3>
      {!any && <p className="text-sm text-muted">시험과목 자료가 없어요.</p>}
      {groups
        .filter(([, list]) => list.length)
        .map(([title, list]) => (
          <div key={title}>
            <p className="text-[13px] text-muted">{title}</p>
            <ul aria-label={title} className="mt-2 flex flex-col gap-2">
              {list.map((s) => (
                <Subject key={s.subject_id} s={s} loggedIn={loggedIn} />
              ))}
            </ul>
          </div>
        ))}
    </section>
  );
}

function Subject({ s, loggedIn }: { s: ExamSubject; loggedIn: boolean }) {
  const [all, setAll] = useState(false);
  const linked = [...s.linked_courses].sort((a, b) => rank(a) - rank(b));
  const shown = all ? linked : linked.slice(0, SHOWN);
  return (
    <li className="rounded-xl bg-panel px-3.5 py-3 text-sm text-ink">
      <span data-subject className="text-[15px] font-bold">{s.name}</span>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        {!loggedIn ? (
          <span className="text-xs text-muted">이 학과 관련 과목을 보려면 로그인이 필요합니다</span>
        ) : linked.length === 0 ? (
          <span className="text-xs text-muted">이 학과 연결 과목 없음</span>
        ) : (
          <>
            {shown.map((c) => (
              <span
                key={c.course_id}
                title={`${term(c)} ${c.name}${labels(c)}`}
                className={cx(
                  "inline-flex h-7 items-center rounded-full border px-2.5 text-xs",
                  c.strength !== "core" && "border-dashed",
                  c.job_match ? "border-[#d2c8f6] bg-[#f6f3ff] font-medium text-accent" : "border-line bg-panel text-navy",
                )}
              >
                {term(c)} {c.name}
                <span className="sr-only">{labels(c)}</span>
              </span>
            ))}
            {linked.length > SHOWN && (
              <button type="button" onClick={() => setAll(!all)} className="text-xs font-medium text-accent underline underline-offset-[3px] hover:text-navy">
                {all ? "접기" : `+${linked.length - SHOWN}개 더`}
              </button>
            )}
          </>
        )}
      </div>
    </li>
  );
}
