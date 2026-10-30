import { useProgress, useRoadmap } from "@/api/queries";
import type { Me, Progress } from "@/api/types";
import { cx } from "@/lib/cx";
import { AcquiredCerts } from "./AcquiredCerts";
import { CompletedCoursesEditor } from "./CompletedCoursesEditor";

// Figma 08b — 마이페이지 '내 진행' (계획서 FE-10 · C3 · C16). 졸업요건 진행률 · 이수 체크 · 취득 자격증.
// 판정은 서버(GET /me/progress)가 한 것만 보여 준다 — 판정 항목은 ✓/남은 양, 나머지는 '안내만'(제품 원칙 §2). 포트폴리오 PDF 카드는 FE-11.
export function ProgressTab({ me }: { me: Me }) {
  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_340px] lg:gap-6">
      <div className="flex min-w-0 flex-col gap-5">
        <GradProgress me={me} />
        <CompletedCoursesEditor me={me} />
      </div>
      <aside className="flex flex-col gap-5">
        <AcquiredCerts />
      </aside>
    </div>
  );
}

const unit = (key: string) => (key === "min_semesters" ? "학기" : "학점");

function GradProgress({ me }: { me: Me }) {
  const p = useProgress();
  // 지정 교양필수 과목이 교과과정에 없으면 체크로 채울 수 없다 — 그렇게 알려 준다.
  // 명지는 서버가 두 과목을 학기 미정 교양 과목으로 넣으므로(결정 13 · jp #71 답) 보통은 안 보이고, 그 과목이 없는 교과과정에서만 나온다
  const roadmap = useRoadmap({ deptId: me.dept.dept_id, entryYear: me.entry_year });
  const courses = roadmap.data ? [...roadmap.data.terms.flatMap((t) => t.courses), ...roadmap.data.unscheduled] : [];
  const uncheckable = (it: Progress["items"][number]) => {
    if (it.key !== "liberal_required_min" || it.ok || !roadmap.data) return undefined;
    // 이름에 과목이 적혀 있으면("지정 교양필수 (인성채플 · 성경과삶)") 그 과목이 있는지, 없으면 교양 과목이 하나라도 있는지
    const names = it.label.match(/\(([^)]+)\)/)?.[1].split("·").map((s) => s.trim()).filter(Boolean);
    if (names?.length) return courses.some((c) => names.includes(c.name)) ? undefined : "교과과정표 자료에 이 과목들이 없어 아직 체크할 수 없어요.";
    return courses.some((c) => c.category === "교양") ? undefined : "교과과정표 자료에 교양 과목이 없어 아직 체크할 수 없어요.";
  };

  return (
    <section aria-labelledby="grad-title" className="flex flex-col gap-4 rounded-2xl border border-line bg-panel p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-2">
        <h2 id="grad-title" className="text-lg font-bold text-ink">
          졸업요건
        </h2>
        <span className="rounded bg-bg px-1.5 py-0.5 text-[11px] font-bold text-muted ring-1 ring-line">체크한 과목 기준</span>
      </div>
      {p.isPending ? (
        <p role="status" className="text-sm text-muted">
          불러오는 중이에요
        </p>
      ) : p.isError ? (
        <p role="alert" className="text-sm text-muted">
          진행률을 불러오지 못했어요.
        </p>
      ) : (
        <>
          {p.data.items.length ? (
            <ul aria-label="졸업요건 항목" className="flex flex-col gap-4">
              {p.data.items.map((it) => (
                <ProgressItem key={it.key} it={it} hint={uncheckable(it)} />
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">이 입학년도의 졸업요건 자료가 아직 없어요.</p>
          )}
          {p.data.advisory.map((a, i) => (
            <p key={i} className="flex gap-2 rounded-lg bg-bg px-3 py-2.5 text-[13px] text-ink">
              <span className="h-fit shrink-0 rounded bg-panel px-1.5 py-0.5 text-[11px] font-bold text-muted ring-1 ring-line">안내만</span>
              <span>
                <b>{a.label}</b>
                {a.note && <> — {a.note}</>}
              </span>
            </p>
          ))}
          <p className="text-xs text-muted">
            졸업요건 자료{p.data.rule.checked_at && `(확인 ${p.data.rule.checked_at})`} 기준 · 체크한 과목으로 센 값이에요 · 학교 공식 졸업사정이 아니에요.
          </p>
        </>
      )}
    </section>
  );
}

function ProgressItem({ it, hint }: { it: Progress["items"][number]; hint?: string }) {
  const pct = it.required ? Math.min(100, Math.round((it.done / it.required) * 100)) : 100;
  return (
    <li className="flex flex-col gap-1.5">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <b className="text-ink">{it.label}</b>
        <span className="flex items-center gap-2">
          <span className="tabular-nums text-ink">
            <b>{it.done}</b> / {it.required}
          </span>
          <span className={cx("rounded px-1.5 py-0.5 text-[11px] font-bold", it.ok ? "bg-good-soft text-good" : "bg-bg text-muted ring-1 ring-line")}>
            {it.ok ? "충족 ✓" : `${it.required - it.done}${unit(it.key)} 남음`}
          </span>
        </span>
      </div>
      <div role="progressbar" aria-label={it.label} aria-valuemin={0} aria-valuemax={it.required} aria-valuenow={Math.min(it.done, it.required)} className="h-2 overflow-hidden rounded-full bg-bg ring-1 ring-line">
        <div className={cx("h-full rounded-full", it.ok ? "bg-good" : "bg-accent")} style={{ width: `${pct}%` }} />
      </div>
      {hint && <p className="text-[12px] text-muted">{hint}</p>}
    </li>
  );
}
