import { useId, useState } from "react";
import type { CertDetail, ExamSubject, LinkedCourse } from "@/api/types";
import { cx } from "@/lib/cx";

// Figma 04 시험 과목 — 과목마다 이 학과에서 도움이 되는 과목(학기 · 핵심/보조 · 추정/확정). 직무 과목은 강조하고 먼저.
// 칩 글자는 "학기 과목명"만(dj 10-30 — 꼬리표가 많아 읽기 어려움). 보조는 점선, 확정만 ✓확정, 나머지는 아래 한 줄이 "추정"이라고 알린다(제품 원칙 §2).
// 핵심/보조 · 추정/확정 전체 글은 마우스를 올리면(title) · 화면 읽기 프로그램(sr-only)에 그대로 남긴다.
// 로그인 전이면 서버가 연결 과목을 비워서 주므로, "없음"과 구분되게 로그인 안내를 보여 준다(이슈 #57).
const SHOWN = 3;
const rank = (c: LinkedCourse) => (c.job_match ? 0 : 2) + (c.strength === "core" ? 0 : 1);
const term = (c: LinkedCourse) => (c.year && c.semester ? `${c.year}-${c.semester}` : "학기 미정");
const labels = (c: LinkedCourse) => ` · ${c.strength === "core" ? "핵심" : "보조"} · ${c.confidence === "confirmed" ? "확정" : "추정"}`;

export function SubjectsBlock({ subjects, loggedIn }: { subjects: CertDetail["subjects"]; loggedIn: boolean }) {
  const id = useId();
  const groups: [string, ExamSubject[]][] = [
    ["필기", subjects.written],
    ["실기", subjects.practical],
    ["기타", subjects.other ?? []],
  ];
  const any = groups.some(([, list]) => list.length);
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3 rounded-xl bg-bg p-4">
      <h3 id={id} className="font-bold text-accent">
        시험 과목
      </h3>
      {!any && <p className="text-sm text-muted">시험과목 자료가 없어요.</p>}
      {groups
        .filter(([, list]) => list.length)
        .map(([title, list]) => (
          <div key={title}>
            <p className="text-[13px] text-muted">{title}</p>
            <ul aria-label={title} className="mt-1.5 flex flex-col gap-2">
              {list.map((s) => (
                <Subject key={s.subject_id} s={s} loggedIn={loggedIn} />
              ))}
            </ul>
          </div>
        ))}
      {any && (
        <p className="text-xs leading-[1.5] text-muted">
          과목 아래 칩 = 이 학과에서 도움이 되는 과목(학기) · 점선은 보조 과목 · 모두 규칙으로 찾은 "추정"이고, 사람이 확인한 것만 ✓확정이에요.
        </p>
      )}
    </section>
  );
}

function Subject({ s, loggedIn }: { s: ExamSubject; loggedIn: boolean }) {
  const [all, setAll] = useState(false);
  const linked = [...s.linked_courses].sort((a, b) => rank(a) - rank(b));
  const shown = all ? linked : linked.slice(0, SHOWN);
  return (
    <li className="text-sm text-ink">
      <span>• </span>
      <span data-subject>{s.name}</span>
      <div className="mt-1 flex flex-wrap items-center gap-1 pl-3">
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
                  "rounded border px-1.5 py-0.5 text-[11px]",
                  c.strength !== "core" && "border-dashed",
                  c.job_match ? "border-accent/40 bg-accent-soft font-bold text-accent" : "border-line bg-panel text-ink",
                )}
              >
                {term(c)} {c.name}
                {c.confidence === "confirmed" && <span className="ml-1 font-bold text-accent">✓확정</span>}
                <span className="sr-only">{labels(c)}</span>
              </span>
            ))}
            {linked.length > SHOWN && (
              <button type="button" onClick={() => setAll(!all)} className="text-[11px] text-muted underline underline-offset-2 hover:text-ink">
                {all ? "접기" : `+${linked.length - SHOWN}개 더`}
              </button>
            )}
          </>
        )}
      </div>
    </li>
  );
}
