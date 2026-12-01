import { useMemo, useRef, useState } from "react";
import { useCert, useCertSearch, useDeptCerts, useDepts, useMe, useMyCerts } from "@/api/queries";
import type { CertCard, Me } from "@/api/types";
import { PageStatus } from "@/components/PageStatus";
import { PageTop } from "@/components/PageTop";
import { DeptJobSelector } from "@/features/catalog/DeptJobSelector";
import { useCatalogParams } from "@/features/catalog/useCatalogParams";
import { CertCardGrid, NoDetailList, svgIcon } from "@/features/certs/CertCardGrid";
import { CertDetailPanel } from "@/features/certs/CertDetailPanel";

// 시안 D3(C46) · Figma 04 — 자격증 (계획서 FE-07 · 명세 A6 · A7 · C19 · C24). 학과 소개 페이지가 안내한 자격을 직무 관련도 순으로,
// 카드를 고르면 아래에 상세. 고른 자격은 ?cert — 로드맵의 시험과목 칩 · 자격 단계에서 학과 목록에 없는 자격으로도 온다.
// 검색 칸(시안 D3): "추천 안에서"는 카드 이름으로 거르고, "전체 자격증"은 기존 GET /certs?q=(일정 추가 창과 같은 API)로 찾아 상세를 연다.
export function CertsPage() {
  const me = useMe();
  if (!me.data) return <PageStatus kind="loading" />;
  return <Certs me={me.data} />;
}

type Scope = "mine" | "all";
const norm = (s: string) => s.replace(/\s/g, "").toLowerCase();
const I_SEARCH = "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-4-4";

function Certs({ me }: { me: Me }) {
  const params = useCatalogParams(me);
  const { deptId, entryYear, job, mine, set } = params;
  const list = useDeptCerts({ deptId, entryYear, job });
  const myCerts = useMyCerts();
  const [q, setQ] = useState("");
  const [scope, setScope] = useState<Scope>("mine");
  const cards = list.data?.items ?? [];
  const withDetail = cards.filter((c) => c.has_detail && c.cert_id);
  const filtered: CertCard[] = scope === "mine" && q.trim() ? cards.filter((c) => norm(c.name).includes(norm(q)) || norm(c.raw_name).includes(norm(q))) : cards;
  const selected = params.cert ?? withDetail[0]?.cert_id ?? null;
  const detail = useCert(selected, { deptId, entryYear, job }, { ensureSession: true });
  const detailRef = useRef<HTMLDivElement>(null);
  const acquired = useMemo(() => new Set((myCerts.data ?? []).filter((u) => u.status === "acquired").map((u) => u.cert.cert_id)), [myCerts.data]);
  const depts = useDepts();
  const deptName = depts.data?.find((d) => d.dept_id === deptId)?.name ?? me.dept.name;
  const jobName = list.data?.job?.name ?? null;

  function pick(certId: string) {
    set({ cert: certId });
    detailRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" });
  }

  return (
    <>
      <PageTop title="자격증" desc="희망 직무에 필요한 자격증을 추천해 드려요. 카드를 누르면 응시 요건과 일정을 볼 수 있어요.">
        <div className="mt-6">
          <DeptJobSelector me={me} params={params} resolvedYear={list.data?.entry_year} />
        </div>
      </PageTop>

      <div className="fd-wrap flex flex-col gap-6 pb-16 pt-8">
        {!mine && (
          <div role="status" className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-2xl bg-lav px-5 py-3.5 text-sm text-navy">
            <span>다른 학과를 보는 중이에요. 내 정보에는 저장되지 않아요.</span>
            <button type="button" onClick={() => set({ dept: null, year: null, job: null, cert: null })} className="font-bold text-accent underline underline-offset-2">
              내 학과로 돌아가기
            </button>
          </div>
        )}

        {list.isPending ? (
          <PageStatus kind="loading" />
        ) : list.isError ? (
          <PageStatus kind="error" onRetry={() => list.refetch()} />
        ) : (
          <>
            <section aria-labelledby="certs-title" className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
                <h2 id="certs-title" className="m-0 text-[15px] font-medium text-ink">
                  {deptName}
                  {jobName ? ` · ${jobName}` : ""} — 추천 자격증 총 <b className="text-accent">{withDetail.length}개</b>
                  <span className="ml-2 text-[13px] font-normal text-muted">직무 관련도 순 · 학과 소개 페이지가 안내한 자격증</span>
                </h2>
                <SearchBar q={q} setQ={setQ} scope={scope} setScope={setScope} onPick={(id) => { pick(id); setQ(""); }} />
              </div>
              {/* 카드의 점 3개가 무슨 뜻인지 화면 어디에도 없었다(점검표 #28) */}
              <p className="flex flex-wrap items-center gap-x-1.5 text-[13px] text-muted">
                <span aria-hidden className="inline-flex gap-[3px]">
                  {[0, 1, 2].map((k) => (
                    <i key={k} className={k < 2 ? "size-2 rounded-full bg-accent" : "size-2 rounded-full bg-[#e2dcf2]"} />
                  ))}
                </span>
                관련도 — 시험과목과 이어진 과목(특히 직무 과목)이 많을수록 점이 늘어요
              </p>
              {list.data?.note && <p className="text-[13px] text-muted">{list.data.note}</p>}
              {withDetail.length ? (
                filtered.some((c) => c.has_detail && c.cert_id) ? (
                  <CertCardGrid cards={filtered} selected={selected} onSelect={pick} acquired={acquired} />
                ) : (
                  <p className="rounded-2xl border border-line bg-panel px-4 py-6 text-center text-sm text-muted">추천 자격증 중 '{q.trim()}'이(가) 든 이름이 없어요. 전체 자격증에서 찾아보세요.</p>
                )
              ) : (
                <p className="rounded-2xl border border-line bg-panel px-4 py-6 text-center text-sm text-muted">이 학과가 안내한 자격증 중 상세 자료가 있는 자격증이 아직 없어요.</p>
              )}
            </section>

            <div ref={detailRef} className="scroll-mt-24">
              {selected &&
                (detail.isPending ? (
                  <PageStatus kind="loading" />
                ) : detail.isError ? (
                  <p className="rounded-2xl border border-line bg-panel px-4 py-6 text-center text-sm text-muted">자격증 정보를 불러오지 못했어요.</p>
                ) : (
                  detail.data && <CertDetailPanel key={detail.data.cert_id} detail={detail.data} loggedIn onLadder={pick} />
                ))}
            </div>

            <NoDetailList cards={cards} />
          </>
        )}
      </div>
    </>
  );
}

// 시안 D3 검색 칸 — [범위 ⌄ | 자격증 이름으로 찾기 | 🔍]. "전체 자격증"일 때만 아래에 결과 목록을 연다.
function SearchBar({ q, setQ, scope, setScope, onPick }: { q: string; setQ: (v: string) => void; scope: Scope; setScope: (s: Scope) => void; onPick: (certId: string) => void }) {
  const all = useCertSearch(scope === "all" ? q : "");
  const open = scope === "all" && q.trim().length > 0;
  return (
    <div className="relative w-full sm:ml-auto sm:w-auto">
      <div role="search" className="flex h-[46px] overflow-hidden rounded-lg border border-line bg-panel focus-within:outline-2 focus-within:outline-accent">
        <label className="sr-only" htmlFor="cert-scope">
          찾을 범위
        </label>
        <span className="relative flex shrink-0 border-r border-line">
          <select
            id="cert-scope"
            value={scope}
            onChange={(e) => setScope(e.target.value as Scope)}
            className="appearance-none bg-panel pl-4 pr-9 text-[15px] text-ink focus-visible:outline-none"
          >
            <option value="mine">직무 추천</option>
            <option value="all">전체 자격증</option>
          </select>
          {/* 기본 화살표는 테두리에 붙어 보였다(점검표 #41) — 공통 Select와 같은 꺾쇠 */}
          <svg aria-hidden viewBox="0 0 24 24" className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-sub" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="m6 9 6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </span>
        <label className="sr-only" htmlFor="cert-q">
          자격증 이름으로 찾기
        </label>
        <input
          id="cert-q"
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="자격증 이름으로 찾기"
          className="w-full min-w-0 px-4 text-[15px] text-ink placeholder:text-faint focus-visible:outline-none sm:w-[260px]"
        />
        <span aria-hidden className="grid w-[46px] shrink-0 place-items-center bg-accent text-white">
          {svgIcon(I_SEARCH, "size-[18px]")}
        </span>
      </div>
      {open && (
        <div className="absolute right-0 z-20 mt-2 w-full overflow-hidden rounded-2xl border border-line bg-panel shadow-[0_20px_50px_rgba(30,20,70,0.18)] sm:w-[420px]">
          {all.isPending ? (
            <p className="px-4 py-4 text-sm text-muted">찾는 중이에요</p>
          ) : all.isError ? (
            <p className="px-4 py-4 text-sm text-muted">지금은 찾을 수 없어요. 잠시 후 다시 시도해 주세요.</p>
          ) : (all.data ?? []).length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted">'{q.trim()}'이(가) 든 자격증이 없어요.</p>
          ) : (
            <ul aria-label="찾은 자격증" className="max-h-80 overflow-y-auto py-1.5">
              {(all.data ?? []).slice(0, 20).map((c) => (
                <li key={c.cert_id}>
                  <button type="button" onClick={() => onPick(c.cert_id)} className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[15px] hover:bg-bg focus-visible:bg-bg focus-visible:outline-none">
                    <span className="font-medium text-ink">{c.name}</span>
                    {c.grade && <span className="text-[13px] text-muted">{c.grade}</span>}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
