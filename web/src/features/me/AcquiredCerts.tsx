import { useId, useState } from "react";
import { useDeleteMyCert, useMyCerts, usePutMyCert } from "@/api/queries";
import type { UserCert } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { CertSearch } from "@/features/calendar/CertSearch";
import type { CertPick } from "@/features/calendar/eventForm";
import { sourceChip } from "@/features/certs/format";
import { todayISO } from "@/lib/calendar";
import { cx } from "@/lib/cx";

// 시안 D5(C46) · Figma 08b 취득 자격증 (계획서 FE-10). 목록(이름 · '자기 기재' · 취득일) · 그 자리 2단계 삭제 · 카드 안에서 추가(PUT /me/certs/{id} status=acquired).
// 증빙은 확인하지 않는다(제품 원칙 §3 — 사용자가 적은 값은 "자기 기재").
const dot = (d: string) => d.replaceAll("-", ".");

export function AcquiredCerts() {
  const id = useId();
  const certs = useMyCerts();
  const del = useDeleteMyCert();
  const [adding, setAdding] = useState(false);
  const [confirm, setConfirm] = useState<string | null>(null);
  const acquired = (certs.data ?? []).filter((c) => c.status === "acquired").sort((a, b) => (b.acquired_on ?? "").localeCompare(a.acquired_on ?? ""));

  return (
    <section aria-labelledby={id} className="fd-box flex flex-col gap-3">
      <h2 id={id} className="fd-h2">
        취득 자격증
      </h2>
      {certs.isPending ? (
        <p role="status" className="text-sm text-muted">
          불러오는 중이에요
        </p>
      ) : certs.isError ? (
        <p role="alert" className="text-sm text-muted">
          자격증 목록을 불러오지 못했어요.
        </p>
      ) : (
        <ul aria-label="취득 자격증 목록" className="flex flex-col divide-y divide-[#f0edf5]">
          {acquired.length === 0 && <li className="py-3 text-[13px] text-muted">아직 적은 자격증이 없어요.</li>}
          {acquired.map((c) =>
            confirm === c.cert.cert_id ? (
              <li key={c.cert.cert_id} className="flex flex-col gap-2 py-3">
                <p className="text-sm text-ink">
                  ‘<b>{c.cert.name}</b>’을 목록에서 지울까요?
                </p>
                {del.isError && <p className="text-[13px] text-bad">지우지 못했어요. 다시 시도해 주세요.</p>}
                <div className="flex gap-2">
                  <Button size="sm" variant="secondary" onClick={() => setConfirm(null)}>
                    취소
                  </Button>
                  <Button size="sm" variant="danger" loading={del.isPending} onClick={() => del.mutate(c.cert.cert_id, { onSuccess: () => setConfirm(null) })}>
                    삭제
                  </Button>
                </div>
              </li>
            ) : (
              <CertItem key={c.cert.cert_id} c={c} onDelete={() => (del.reset(), setConfirm(c.cert.cert_id))} />
            ),
          )}
        </ul>
      )}
      {adding ? (
        <AddCertForm existing={certs.data ?? []} onDone={() => setAdding(false)} />
      ) : (
        <Button variant="secondary" size="sm" className="mt-1 h-12 border-[1.5px] border-dashed border-[#c8bfe3] bg-[#fbfaff] text-accent! hover:border-accent" onClick={() => setAdding(true)}>
          + 취득 자격증 추가
        </Button>
      )}
    </section>
  );
}

function CertItem({ c, onDelete }: { c: UserCert; onDelete: () => void }) {
  return (
    <li className="flex items-start gap-2 py-3.5">
      <div className="min-w-0 flex-1">
        <p className="flex flex-wrap items-center gap-2 text-base font-medium text-ink">
          {c.cert.name}
          <span className="fd-chip bg-bg text-sub">자기 기재</span>
        </p>
        <p className="mt-0.5 text-[13px] text-sub">{[c.acquired_on && `취득일 ${dot(c.acquired_on)}`, c.cert.grade, sourceChip(c.cert.source)].filter(Boolean).join(" · ")}</p>
      </div>
      <button
        type="button"
        onClick={onDelete}
        aria-label={`${c.cert.name} 삭제`}
        className="grid size-8 shrink-0 place-items-center rounded-full text-muted hover:bg-bg hover:text-bad focus-visible:outline-2 focus-visible:outline-accent"
      >
        <svg aria-hidden width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
        </svg>
      </button>
    </li>
  );
}

function AddCertForm({ existing, onDone }: { existing: UserCert[]; onDone: () => void }) {
  const dateId = useId();
  const put = usePutMyCert();
  const today = todayISO();
  const [cert, setCert] = useState<CertPick | null>(null);
  const [date, setDate] = useState("");
  const [errors, setErrors] = useState<{ cert?: string; date?: string; form?: string }>({});

  function submit() {
    const old = existing.find((c) => c.cert.cert_id === cert?.cert_id);
    const e: typeof errors = {};
    if (!cert?.cert_id) e.cert = "자격증을 골라 주세요.";
    // PUT은 덮어쓰기 — 이미 취득으로 적은 자격증을 말없이 바꾸지 않는다
    else if (old?.status === "acquired") e.cert = "이미 목록에 있는 자격증이에요. 날짜를 바꾸려면 지우고 다시 추가해 주세요.";
    if (!date) e.date = "취득일을 골라 주세요.";
    else if (date > today) e.date = "오늘보다 뒤는 고를 수 없어요.";
    setErrors(e);
    if (Object.keys(e).length || !cert?.cert_id) return;
    // 준비 중 등으로 적어 둔 자격증이면 점수는 지키고(점수형), 목표 회차는 취득했으니 비운다
    const body = { status: "acquired" as const, acquired_on: date, score: old?.score ?? null, score_expires_on: old?.score_expires_on ?? null };
    put.mutate({ certId: cert.cert_id, body }, { onSuccess: onDone, onError: () => setErrors({ form: "저장하지 못했어요. 다시 시도해 주세요." }) });
  }

  return (
    <div role="group" aria-label="취득 자격증 추가" className="fd-inbox flex flex-col gap-3 p-4">
      <CertSearch value={cert} onChange={(c) => (setCert(c), setErrors((x) => ({ ...x, cert: undefined })))} error={errors.cert} allowFree={false} hint="이름 · 옛 이름으로 찾아요." />
      <Field id={dateId} label="취득일" hint="오늘보다 뒤는 고를 수 없어요." error={errors.date}>
        {(p) => <input {...p} type="date" value={date} max={today} onChange={(e) => (setDate(e.target.value), setErrors((x) => ({ ...x, date: undefined })))} className={cx(p.className, !date && "text-faint!")} />}
      </Field>
      {errors.form && (
        <p role="alert" className="text-[13px] text-bad">
          {errors.form}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button size="sm" variant="secondary" onClick={onDone}>
          취소
        </Button>
        <Button size="sm" loading={put.isPending} onClick={submit}>
          추가
        </Button>
      </div>
    </div>
  );
}
