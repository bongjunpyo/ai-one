import { useEffect, useId, useState } from "react";
import { ApiError, PREFIX } from "@/api/client";
import { useAdminVerifications, useApproveVerification, useRejectVerification } from "@/api/queries";
import type { AdminVerification } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { cx } from "@/lib/cx";
import { docLabel, formatDateTime, Icon } from "@/features/verify/shared";

// FE-14 마이페이지 관리자 '학교 인증 승인' 탭 (C35 · C40, 시안 a2 · a3 → 시안 D A2(C46)). 승인 = 가입 승인 — 승인 전 학생은 서류 인증 화면만 쓴다.
// 서류 글자 확인(학교 · 이름 일치)은 참고만, 결정은 관리자가 한다(제품 원칙 1).

type Status = AdminVerification["status"];
const FILTERS: { key: Status; label: string }[] = [
  { key: "pending", label: "대기" },
  { key: "approved", label: "승인" },
  { key: "rejected", label: "반려" },
];
const STATUS_CHIP: Record<Status, [string, string]> = {
  pending: ["대기", "bg-warn-soft text-warn"],
  approved: ["승인", "bg-good-soft text-good"],
  rejected: ["반려", "bg-bad-soft text-bad"],
};
/** 자주 쓰는 반려 사유 — 누르면 사유 칸에 넣는다(학생에게 그대로 보임) */
export const REASONS = ["사진이 흐려서 글자를 읽을 수 없어요. 밝은 곳에서 다시 찍어 주세요.", "학교 이름이 보이지 않아요. 서류 전체가 나오게 다시 찍어 주세요.", "서류의 이름과 입력한 이름이 달라요.", "다른 학교 서류예요."];
const REASON_CHIPS = ["사진이 흐려요", "학교 이름이 안 보여요", "이름이 달라요", "다른 학교 서류예요"];
const MAX_REASON = 200;

function Match({ ok, label }: { ok: boolean; label: string }) {
  return <span className={cx("fd-chip", ok ? "bg-good-soft text-good" : "bg-bad-soft text-bad")}>{`${label} ${ok ? "일치" : "불일치"}`}</span>;
}

export function ApprovalsTab() {
  const [status, setStatus] = useState<Status>("pending");
  const list = useAdminVerifications(status);
  const pendingCount = useAdminVerifications("pending").data?.length;
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const items = list.data ?? [];
  const selected = items.find((v) => v.verification_id === selectedId) ?? items[0] ?? null;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <div role="group" aria-label="요청 상태" className="fd-seg">
          {FILTERS.map((f) => (
            <button
              key={f.key}
              type="button"
              aria-pressed={f.key === status}
              onClick={() => {
                setStatus(f.key);
                setSelectedId(null);
                setDone(null);
              }}
              className={cx("focus-visible:outline-2 focus-visible:outline-accent", f.key !== status && "hover:text-accent")}
            >
              {f.label}
              {f.key === "pending" && pendingCount ? <span className="fd-num ml-1">{pendingCount}</span> : null}
            </button>
          ))}
        </div>
        <span className="text-sm text-sub">먼저 낸 것이 위 · 승인 전에는 학생이 서비스를 못 써요</span>
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[420px_minmax(0,1fr)]">
        <div className="flex flex-col gap-3">
          {done && (
            <p role="status" className="rounded-[14px] bg-good-soft px-4 py-3 text-sm font-medium text-good">
              {done}
            </p>
          )}
          {list.isPending ? (
            <p className="text-sm text-muted">불러오는 중이에요</p>
          ) : list.isError ? (
            <p role="alert" className="text-sm text-muted">
              요청 목록을 불러오지 못했어요.
            </p>
          ) : items.length === 0 ? (
            <p className="rounded-[20px] border border-dashed border-line-strong bg-panel px-4 py-10 text-center text-sm text-muted">
              {status === "pending" ? "기다리는 요청이 없어요." : status === "approved" ? "승인한 요청이 없어요." : "반려한 요청이 없어요."}
            </p>
          ) : (
            <ul aria-label="인증 요청" className="flex flex-col gap-3">
              {items.map((v) => {
                const on = v.verification_id === selected?.verification_id;
                return (
                  <li key={v.verification_id}>
                    <button
                      type="button"
                      aria-pressed={on}
                      onClick={() => setSelectedId(v.verification_id)}
                      className={cx(
                        "flex w-full flex-col gap-1.5 rounded-[20px] px-5 py-[18px] text-left focus-visible:outline-2 focus-visible:outline-accent",
                        on ? "border-2 border-accent bg-sky-1 shadow-[0_12px_30px_rgba(91,63,209,0.14)]" : "border border-line-strong bg-panel shadow-[0_6px_20px_rgba(74,32,121,0.05)] hover:border-accent/60",
                      )}
                    >
                      <span className="flex items-center justify-between gap-2">
                        <b className="text-[17px] font-bold text-ink">{v.claimed_name}</b>
                        <span className="fd-num text-[13px] font-medium text-muted">
                          #{v.verification_id} · {formatDateTime(v.created_at)}
                        </span>
                      </span>
                      <span className="text-[13.5px] text-sub">
                        {v.email} · {docLabel(v.doc_type)}
                      </span>
                      <span className="flex gap-1.5">
                        <Match ok={v.school_match} label="학교" />
                        <Match ok={v.name_match} label="이름" />
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
        {selected && <Detail key={selected.verification_id} v={selected} onDone={setDone} />}
      </div>
    </div>
  );
}

function Detail({ v, onDone }: { v: AdminVerification; onDone: (msg: string) => void }) {
  const approve = useApproveVerification();
  const reject = useRejectVerification();
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const reasonId = useId();
  const pending = v.status === "pending";
  useEffect(() => setError(null), [rejecting]);

  const fail = (err: unknown) => {
    if (err instanceof ApiError && err.code === "ALREADY_DECIDED") setError("이미 승인 · 반려된 요청이에요. 목록을 새로 불러왔어요.");
    else if (err instanceof ApiError && err.code === "NOT_FOUND") setError("요청을 찾을 수 없어요. 탈퇴한 학생일 수 있어요.");
    else setError(err instanceof ApiError && err.code === "NETWORK" ? "연결을 확인해 주세요." : err instanceof Error ? err.message : "처리하지 못했어요.");
  };
  const rows: [string, string][] = [
    ["이메일", v.email],
    ["학교", v.school.name],
    ["서류", docLabel(v.doc_type)],
    ["입력한 이름", v.claimed_name],
    ["낸 시각", formatDateTime(v.created_at)],
    ...(v.decided_at ? ([["처리 시각", formatDateTime(v.decided_at)]] as [string, string][]) : []),
    ...(v.reject_reason ? ([["반려 사유", v.reject_reason]] as [string, string][]) : []),
  ];
  const trimmed = reason.trim();

  return (
    <aside aria-label={`요청 #${v.verification_id} ${v.claimed_name}`} className="fd-box flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="mr-1 text-2xl font-bold text-ink">
            #{v.verification_id} {v.claimed_name}
          </h2>
          <span className={cx("fd-chip", STATUS_CHIP[v.status][1])}>{STATUS_CHIP[v.status][0]}</span>
          <Match ok={v.school_match} label="학교" />
          <Match ok={v.name_match} label="이름" />
        </div>
        <p className="text-[13px] text-muted">서류 글자에서 자동으로 찾은 결과 · 참고만</p>
      </div>
      {v.has_image ? (
        <div className="grid place-items-center rounded-2xl bg-[repeating-linear-gradient(45deg,#f3f0fb_0_12px,#ece7f8_12px_24px)] p-5">
          <img src={`${PREFIX}/admin/verifications/${v.verification_id}/image`} alt={`${v.claimed_name}의 가린 서류 사진`} className="max-h-[340px] w-auto max-w-full rounded-xl bg-panel object-contain shadow-[0_10px_30px_rgba(59,42,140,0.15)]" />
        </div>
      ) : (
        <p className="flex items-center gap-2 rounded-2xl bg-bg px-4 py-6 text-[13.5px] text-muted">
          <Icon name="eyeOff" className="size-[15px] shrink-0" />
          승인 · 반려해서 사진을 지웠어요.
        </p>
      )}
      <dl aria-label="요청 정보" role="list" className="grid grid-cols-[110px_1fr] gap-x-4 gap-y-3 text-[15px]">
        {rows.map(([k, val]) => (
          <div key={k} role="listitem" className="contents">
            <dt className="text-muted">{k}</dt>
            <dd className="break-all font-medium text-ink">{val}</dd>
          </div>
        ))}
      </dl>
      {error && (
        <p role="alert" className="rounded-[14px] bg-bad-soft px-4 py-3 text-sm text-bad">
          {error}
        </p>
      )}
      {pending && !rejecting && (
        <div className="mt-2 flex gap-2.5">
          <Button variant="danger" className="flex-1" onClick={() => setRejecting(true)}>
            반려
          </Button>
          <Button
            className="flex-1"
            loading={approve.isPending}
            onClick={() => approve.mutate(v.verification_id, { onSuccess: () => onDone(`${v.claimed_name} 학생을 승인했어요. 결과는 메일로 가요.`), onError: fail })}
          >
            승인
          </Button>
        </div>
      )}
      {pending && rejecting && (
        <form
          className="mt-2 flex flex-col gap-3 rounded-2xl border border-bad/40 bg-bad-soft p-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (!trimmed) return;
            reject.mutate({ id: v.verification_id, reason: trimmed }, { onSuccess: () => onDone(`${v.claimed_name} 학생을 반려했어요. 사유는 메일과 서류 인증 화면으로 가요.`), onError: fail });
          }}
        >
          <label htmlFor={reasonId} className="text-sm font-bold text-bad">
            반려 사유
          </label>
          <textarea
            id={reasonId}
            data-autofocus
            rows={3}
            maxLength={MAX_REASON}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            className="resize-none rounded-xl border border-line-strong bg-panel px-3.5 py-2.5 text-[15px] leading-[1.5] text-ink focus-visible:outline-2 focus-visible:outline-accent"
          />
          <span className="flex justify-between gap-2 text-[12px] text-muted">
            <span>학생에게 메일과 서류 인증 화면으로 그대로 보여요.</span>
            <span className="fd-num">
              {reason.length} / {MAX_REASON}
            </span>
          </span>
          <div role="group" aria-label="자주 쓰는 사유" className="flex flex-wrap gap-1.5">
            {REASON_CHIPS.map((c, i) => (
              <button key={c} type="button" onClick={() => setReason(REASONS[i])} className="rounded-full border border-line-strong bg-panel px-3 py-1 text-[12.5px] text-ink hover:border-accent hover:text-accent focus-visible:outline-2 focus-visible:outline-accent">
                {c}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" className="flex-1" onClick={() => setRejecting(false)}>
              취소
            </Button>
            <Button type="submit" variant="danger" className="flex-1" disabled={!trimmed} loading={reject.isPending}>
              반려하기
            </Button>
          </div>
        </form>
      )}
      <p className="flex items-start justify-end gap-2 text-[13px] leading-[1.5] text-muted">
        <Icon name="eyeOff" className="mt-0.5 size-[14px] shrink-0" />
        승인하거나 반려하면 사진은 바로 지워져요. 결과는 학생에게 메일로 가요.
      </p>
    </aside>
  );
}
