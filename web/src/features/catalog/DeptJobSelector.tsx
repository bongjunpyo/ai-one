import { useEffect, type ReactNode } from "react";
import { useDepts, useJobs } from "@/api/queries";
import type { Dept, Me } from "@/api/types";
import { Select } from "@/components/ui/Select";
import type { CatalogParams } from "./useCatalogParams";

// Figma 03a · 04 머리 — 학과 → 직무 (+ 입학년도). 로드맵(FE-06)과 자격증(FE-07)이 같이 쓴다.
// 다른 학과를 골라 구경하는 것은 저장하지 않는다(A5) — 값은 주소에만 남는다.
const PROGRAM: Record<Dept["program"], string> = { regular: "일반", advanced: "전공심화", contract: "계약학과" };

type Props = {
  me: Me;
  params: CatalogParams;
  /** 주소에 입학년도가 없을 때 서버가 실제로 쓴 연도(응답의 entry_year) */
  resolvedYear?: number;
  extra?: ReactNode;
};

export function DeptJobSelector({ me, params, resolvedYear, extra }: Props) {
  const depts = useDepts();
  const jobs = useJobs(params.deptId, params.entryYear);
  const list = depts.data ?? [me.dept];
  const dept = list.find((d) => d.dept_id === params.deptId);
  const year = params.entryYear ?? resolvedYear;

  // 그 학과 · 교육과정에 없는 직무는 "선택 안 함"으로 (입학년도를 바꾸면 직무 목록이 달라질 수 있다)
  const { job, set } = params;
  useEffect(() => {
    if (jobs.data && job && !jobs.data.items.some((j) => j.job_key === job)) set({ job: "" });
  }, [jobs.data, job, set]);

  return (
    <div className="flex flex-wrap items-end gap-x-3.5 gap-y-3">
      <Select
        label="학과"
        value={params.deptId}
        onChange={(id) => params.set({ dept: id === me.dept.dept_id ? null : id, year: null, job: null, term: null, cert: null })}
        options={list.map((d) => ({ value: d.dept_id, label: d.program === "regular" ? d.name : `${d.name} · ${PROGRAM[d.program]}`, group: PROGRAM[d.program] }))}
        className="w-full sm:w-[270px]"
      />
      <Select
        label="입학년도"
        value={year ? String(year) : ""}
        onChange={(y) => params.set({ year: y, term: null })}
        placeholder="입학년도"
        options={[...(dept?.entry_years ?? [])].sort((a, b) => b - a).map((y) => ({ value: String(y), label: `${y}학번` }))}
        className="w-[calc(50%-7px)] sm:w-[150px]"
      />
      <span aria-hidden className="hidden pb-3.5 text-xl text-faint sm:block">
        →
      </span>
      <Select
        label="직무"
        value={params.job ?? ""}
        onChange={(j) => params.set({ job: j })}
        disabled={!jobs.data}
        options={[{ value: "", label: "직무 선택 안 함" }, ...(jobs.data?.items ?? []).map((j) => ({ value: j.job_key, label: j.name }))]}
        className="w-full sm:w-[310px]"
      />
      {extra}
    </div>
  );
}
