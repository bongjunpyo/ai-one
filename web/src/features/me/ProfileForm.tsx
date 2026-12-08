import { useEffect, useState, type FormEvent } from "react";
import { ApiError } from "@/api/client";
import { useDepts, useJobs, usePatchMe, type MePatch } from "@/api/queries";
import type { Dept, Me } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { gradesOf } from "@/lib/grades";

// Figma 08a 학업 정보 — 학과 · 입학년도 · 지금 학년·학기 · 직무 → PATCH /me (바뀐 필드만, 계획서 FE-05).
// 학과를 바꾸면 직무를 비우고, 그 교육과정의 학년 수(C31)를 넘는 학년도 비운다 — 서버는 자동으로 지우지 않고 400을 준다.
const PROGRAM: Record<Dept["program"], string> = { regular: "일반", advanced: "전공심화", contract: "계약학과" };
type Fields = Partial<Record<"dept" | "entryYear" | "term" | "job", string>>;
const termOf = (me: Me) => (me.cur_year && me.cur_semester ? `${me.cur_year}-${me.cur_semester}` : "");

export function ProfileForm({ me }: { me: Me }) {
  const depts = useDepts();
  const patch = usePatchMe();
  const [deptId, setDeptId] = useState(me.dept.dept_id);
  const [entryYear, setEntryYear] = useState(String(me.entry_year));
  const [term, setTerm] = useState(termOf(me));
  const [job, setJob] = useState(me.target_job?.job_key ?? "");
  const [fields, setFields] = useState<Fields>({});
  const [alert, setAlert] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const list = depts.data ?? [me.dept];
  const dept = list.find((d) => d.dept_id === deptId);
  const years = dept ? [...dept.entry_years].sort((a, b) => b - a) : [];
  const grades = dept && entryYear ? gradesOf(dept, Number(entryYear)) : 0;
  const terms = Array.from({ length: grades * 2 }, (_, i) => `${Math.floor(i / 2) + 1}-${(i % 2) + 1}`);
  const jobs = useJobs(dept && entryYear ? deptId : undefined, entryYear ? Number(entryYear) : undefined);

  // 그 교육과정에 없는 직무는 비운다 (입학년도를 바꿔도 직무 목록이 달라질 수 있다)
  useEffect(() => {
    if (jobs.data && job && !jobs.data.items.some((j) => j.job_key === job)) setJob("");
  }, [jobs.data, job]);

  function choose(nextDept: string, nextYear: string) {
    const d = list.find((x) => x.dept_id === nextDept);
    const y = d && d.entry_years.includes(Number(nextYear)) ? nextYear : "";
    if (nextDept !== deptId) setJob(""); // 학과를 바꾸면 직무 초기화
    setDeptId(nextDept);
    setEntryYear(y);
    if (term && (!d || !y || Number(term.split("-")[0]) > gradesOf(d, Number(y)))) setTerm("");
    setSaved(false);
  }

  const [curYear, curSemester] = term ? term.split("-").map(Number) : [null, null];
  const diff: MePatch = {};
  if (deptId !== me.dept.dept_id) diff.dept_id = deptId;
  if (entryYear && Number(entryYear) !== me.entry_year) diff.entry_year = Number(entryYear);
  if (curYear !== me.cur_year || curSemester !== me.cur_semester) {
    diff.cur_year = curYear;
    diff.cur_semester = curSemester as 1 | 2 | null;
  }
  if (job !== (me.target_job?.job_key ?? "")) diff.target_job = job || null;
  const dirty = Object.keys(diff).length > 0;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    setAlert(null);
    if (!entryYear) return setFields({ entryYear: "입학년도를 골라 주세요." });
    setFields({});
    patch.mutate(diff, {
      onSuccess: () => setSaved(true),
      onError: (err) => {
        if (!(err instanceof ApiError)) return setAlert("잠시 후 다시 시도해 주세요.");
        if (err.code === "INVALID_DEPT") setFields({ dept: err.message });
        else if (err.code === "INVALID_ENTRY_YEAR") setFields({ entryYear: err.message });
        else if (err.code === "INVALID_JOB") setFields({ job: err.message });
        else if (err.code === "VALIDATION_FAILED" && err.fields) {
          const f = err.fields;
          setFields({ dept: f.dept_id, entryYear: f.entry_year, term: f.cur_year ?? f.cur_semester, job: f.target_job });
        } else if (err.code === "NETWORK") setAlert("연결을 확인해 주세요.");
        else setAlert(err.message);
      },
    });
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <Select
        label="학과"
        value={deptId}
        onChange={(id) => choose(id, entryYear)}
        error={fields.dept}
        options={list.map((d) => ({ value: d.dept_id, label: `${d.name} · ${PROGRAM[d.program]} (${d.years}년제)`, group: PROGRAM[d.program] }))}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label="입학년도"
          value={entryYear}
          onChange={(y) => choose(deptId, y)}
          placeholder="입학년도"
          error={fields.entryYear}
          options={years.map((y) => ({ value: String(y), label: `${y}학번` }))}
        />
        <Select
          label="지금 학년 · 학기"
          value={term}
          onChange={(t) => {
            setTerm(t);
            setSaved(false);
          }}
          disabled={!entryYear}
          error={fields.term}
          options={[{ value: "", label: "선택 안 함" }, ...terms.map((t) => ({ value: t, label: `${t[0]}학년 ${t[2]}학기` }))]}
        />
      </div>
      <Select
        label="직무"
        value={job}
        onChange={(j) => {
          setJob(j);
          setSaved(false);
        }}
        disabled={!jobs.data}
        error={fields.job}
        options={[{ value: "", label: "선택 안 함" }, ...(jobs.data?.items ?? []).map((j) => ({ value: j.job_key, label: j.name }))]}
      />
      <p className="rounded-lg bg-warn-soft px-3.5 py-2.5 text-[13px] leading-[1.5] text-ink">
        학과를 바꾸면 그 학과에 없는 직무는 초기화돼요. 로드맵 화면에서 다른 학과를 볼 때는 여기에 저장되지 않아요.
      </p>
      {alert && (
        <p role="alert" className="rounded-lg bg-bad-soft px-3.5 py-2.5 text-sm text-bad">
          {alert}
        </p>
      )}
      <div className="flex items-center justify-end gap-3">
        {saved && !dirty && (
          <span role="status" className="text-sm text-good">
            저장했어요.
          </span>
        )}
        <Button type="submit" size="sm" loading={patch.isPending} disabled={!dirty}>
          저장
        </Button>
      </div>
    </form>
  );
}
