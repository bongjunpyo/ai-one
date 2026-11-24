import { useProgress, useRoadmap } from "@/api/queries";
import type { Me, Progress } from "@/api/types";
import { cx } from "@/lib/cx";
import { AcquiredCerts } from "./AcquiredCerts";
import { CompletedCoursesEditor } from "./CompletedCoursesEditor";

// 시안 D5(C46) · Figma 08b — 마이페이지 '내 진행' (계획서 FE-10 · C3 · C16). 졸업요건 진행률 카드 · 참고 요건 · 이수 체크(학기 탭) · 취득 자격증.
// 판정은 서버(GET /me/progress)가 한 것만 보여 준다 — 판정 항목은 충족/남은 양(✓ 없이 — C36), 나머지(advisory)는 진행 막대 없이 글로만(제품 원칙 §2).
// advisory에는 '안내만' 꼬리표를 붙이지 않는다 — 서버 문구가 이미 "판정하지 않음"을 말해 겹친다(dj 11-04). 그래서 시안의 "안내만 하는 요건" 제목도 "참고 요건"으로.
export function ProgressTab({ me }: { me: Me }) {
  return (
    <div className="flex flex-col gap-[30px]">
      <GradProgress me={me} />
      <div className="grid items-start gap-[22px] lg:grid-cols-[minmax(0,1fr)_400px]">
        <CompletedCoursesEditor me={me} />
        <AcquiredCerts />
      </div>
    </div>
  );
}

const unit = (key: string) => (key === "min_semesters" ? "학기" : "학점");
const COLORS = ["bg-c-teal", "bg-c-violet", "bg-c-orange", "bg-c-green", "bg-c-pink"];
const ICONS = [
  "M4 20V10 M10 20V4 M16 20v-7 M22 20H2",
  "M4 5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2z M4 21V5 M8 7h7",
  "M12 3 2 8l10 5 10-5z M2 13l10 5 10-5 M2 17l10 5 10-5",
  "M12 2a6 6 0 1 0 0 12 6 6 0 0 0 0-12z M8.5 13 7 22l5-3 5 3-1.5-9",
  "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3 2",
];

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
    <section aria-labelledby="grad-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline gap-3">
        <h2 id="grad-title" className="fd-h2">
          졸업요건 진행률
        </h2>
        <span className="ml-auto text-sm text-ink">체크한 과목 기준</span>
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
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[repeat(auto-fit,minmax(200px,1fr))]">
          {p.data.items.length ? (
            <ul aria-label="졸업요건 항목" className="contents">
              {p.data.items.map((it, i) => (
                <ProgressItem key={it.key} it={it} i={i} hint={uncheckable(it)} />
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">이 입학년도의 졸업요건 자료가 아직 없어요.</p>
          )}
          {p.data.advisory.length > 0 && (
            <div className="flex flex-col gap-2.5 rounded-[30px] bg-bg px-[22px] py-5 sm:col-span-2 xl:col-span-1">
              <b className="text-[15px] text-ink">참고 요건</b>
              {p.data.advisory.map((a, i) => (
                <p key={i} className="text-[13px] leading-relaxed text-sub">
                  <b className="text-ink">{a.label}</b>
                  {a.note && <> — {a.note}</>}
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

function ProgressItem({ it, i, hint }: { it: Progress["items"][number]; i: number; hint?: string }) {
  const pct = it.required ? Math.min(100, Math.round((it.done / it.required) * 100)) : 100;
  // "지정 교양필수 (인성채플 · 성경과삶)" → 제목 "지정 교양필수" + 작은 글씨 "인성채플 · 성경과삶"
  const [title, detail] = [it.label.replace(/\s*\(.+\)$/, ""), it.label.match(/\((.+)\)$/)?.[1]];
  return (
    <li className="fd-scard flex flex-col gap-1">
      <span className={cx("fd-ic mb-3", COLORS[i % COLORS.length])}>
        <svg aria-hidden viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
          <path d={ICONS[i % ICONS.length]} />
        </svg>
      </span>
      <b className="text-base font-medium text-ink">{title}</b>
      <span className="text-sm text-[#555]">{detail ?? "졸업요건 기준"}</span>
      <span className="mt-2.5 text-ink">
        <span className="fd-num text-[23px] font-bold">{it.done}</span>
        <span className="fd-num text-[13px] font-medium"> / {it.required}</span>
        <span className="text-[13px] font-medium">{unit(it.key)}</span>
      </span>
      <div role="progressbar" aria-label={it.label} aria-valuemin={0} aria-valuemax={it.required} aria-valuenow={Math.min(it.done, it.required)} className="mt-3 h-2 overflow-hidden rounded-full bg-[#ebe6f8]">
        <div className={cx("h-full rounded-full", it.ok ? "bg-good" : "bg-accent")} style={{ width: `${pct}%` }} />
      </div>
      <span className={cx("mt-2 text-[13px] font-bold", it.ok ? "text-good" : "text-warn")}>{it.ok ? "충족" : `${it.required - it.done}${unit(it.key)} 남음`}</span>
      {hint && <p className="text-[12px] text-muted">{hint}</p>}
    </li>
  );
}
