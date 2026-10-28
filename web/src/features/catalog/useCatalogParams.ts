import { useSearchParams } from "react-router";
import type { Me } from "@/api/types";

// 로드맵 · 자격증 화면의 학과 · 입학년도 · 직무 · 학기 · 자격증. 주소(?dept&year&job&term&cert)가 정본이고, 없으면 내 정보가 기본값(계획서 FE-06 · FE-07).
// job= (빈 값)은 "직무 선택 안 함"을 직접 고른 것 — 내 직무로 돌아가지 않는다.
export type CatalogKey = "dept" | "year" | "job" | "term" | "cert";

export function useCatalogParams(me: Me) {
  const [sp, setSp] = useSearchParams();
  const deptId = sp.get("dept") || me.dept.dept_id;
  const mine = deptId === me.dept.dept_id;
  const year = sp.get("year");
  // 다른 학과는 입학년도를 비워 두면 서버가 정한다(B5 — 최신 교육과정)
  const entryYear = year ? Number(year) : mine ? me.entry_year : undefined;
  const j = sp.get("job");
  const job = j !== null ? j || null : mine ? (me.target_job?.job_key ?? null) : null;

  function set(patch: Partial<Record<CatalogKey, string | null>>) {
    const next = new URLSearchParams(sp);
    for (const [k, v] of Object.entries(patch)) {
      if (v === null || v === undefined) next.delete(k);
      else next.set(k, v);
    }
    setSp(next, { replace: true });
  }

  return { deptId, entryYear, job, mine, term: sp.get("term"), cert: sp.get("cert"), set };
}

export type CatalogParams = ReturnType<typeof useCatalogParams>;
