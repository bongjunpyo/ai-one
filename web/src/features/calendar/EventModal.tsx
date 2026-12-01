import { useEffect, useId, useMemo, useRef, useState, type FormEvent } from "react";
import { ApiError } from "@/api/client";
import { useCert, useCreateEvent, useDeleteEvent, useRounds, useUpdateEvent } from "@/api/queries";
import type { CalendarEvent } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { md } from "@/lib/calendar";
import { cx } from "@/lib/cx";
import { singleStage } from "@/lib/stages";
import { CertSearch } from "./CertSearch";
import {
  emptyForm, fromEvent, phaseName, phaseOptions, roundName, studyPeriod, toInput, toPatch, validate,
  type Form, type FormErrors, type Phase, type PhaseOption,
} from "./eventForm";
import { RoundPicker } from "./RoundPicker";

// Figma 09a · 09b — 일정 추가 · 수정 창 (계획서 FE-09). 캘린더 주소 ?add=cert|project(&cert_id&round_id&phase&date) · ?edit=<id>로 열린다.
export type AddInit = { kind: Form["kind"]; certId?: string | null; roundId?: number | null; phase?: Phase | null; date?: string | null };
type Props = { today: string; onClose: () => void } & ({ mode: "add"; init: AddInit } | { mode: "edit"; event: CalendarEvent });

export function EventModal(props: Props) {
  const { today, onClose } = props;
  const edit = props.mode === "edit" ? props.event : null;
  const init = props.mode === "add" ? props.init : null;
  const initial = useMemo(() => {
    if (edit) return fromEvent(edit);
    const f = emptyForm(init!.kind);
    if (init!.date && init!.kind === "cert") return { ...f, key: init!.date, ...periodOf(init!.date) };
    if (init!.date) return { ...f, key: init!.date };
    return f;
  }, [edit, init]);
  const [form, setForm] = useState<Form>(initial);
  const [errors, setErrors] = useState<FormErrors>({});
  // 기본값이 따라가는 동안만 자동으로 바꾼다 — 사용자가 직접 고치면 그 값 유지
  // 수정할 때도 원래 마감일이 기간 끝과 같았던 프로젝트는 마감일이 기간 끝을 따라간다(jp #66 리뷰 · dj 선택)
  const auto = useRef({ period: !edit, due: edit ? edit.kind === "project" && !!edit.key_date && edit.key_date === edit.period?.end : !init?.date });
  const [confirmDel, setConfirmDel] = useState(false);

  // 자격증 화면 "캘린더에 추가"로 왔으면 자격증 · 회차를 채운다 — 한 번만(사용자가 지우고 다시 고를 수 있게)
  const certFilled = useRef(false);
  const prefill = useCert(init?.certId ?? null);
  useEffect(() => {
    const c = prefill.data;
    if (!c || certFilled.current) return;
    certFilled.current = true;
    setForm((f) => (f.cert ? f : { ...f, cert: { cert_id: c.cert_id, name: c.name, grade: c.grade ?? null, source: c.source } }));
  }, [prefill.data]);

  const certId = form.kind === "cert" && form.cert?.cert_id ? form.cert.cert_id : null;
  const rounds = useRounds(certId, { upcoming: true });
  // 단계가 하나뿐인 시험(토익 · ADsP …)은 회차 줄 · 일정 이름에 "필기"를 쓰지 않는다 (#74)
  const single = form.kind === "cert" && !!form.cert && form.cert.cert_id !== null && singleStage(form.cert, rounds.data);
  const options = useMemo(() => {
    const o = phaseOptions(rounds.data ?? [], today, single);
    // 수정 중인 일정의 회차가 이미 지났으면 그 회차도 그대로 보여 준다
    if (edit?.round && edit.cert?.cert_id === certId && !o.some((x) => x.round_id === edit.round!.round_id && x.phase === edit.round!.phase)) {
      const label = single && edit.round.phase === "written" ? roundName(edit.round.label) : `${roundName(edit.round.label)} · ${phaseName(edit.round.phase)}`;
      o.unshift({ round_id: edit.round.round_id, phase: edit.round.phase, year: 0, label, reg: null, regExtra: null, exam: null, status: "closed" });
    }
    return o;
  }, [rounds.data, today, edit, certId, single]);
  const chosen = form.round ? options.find((o) => o.round_id === form.round!.round_id && o.phase === form.round!.phase) : undefined;

  const prefilled = useRef(false);
  const [missed, setMissed] = useState(false);
  useEffect(() => {
    if (prefilled.current || !init?.roundId || !rounds.data || form.cert?.cert_id !== init.certId) return;
    prefilled.current = true;
    const o = options.find((x) => x.round_id === init.roundId && (!init.phase || x.phase === init.phase));
    if (o) pickRound(o);
    else setMissed(true);
    // 처음 한 번만 — 회차가 오고 자격증이 채워진 뒤
  }, [rounds.data, form.cert]);

  const create = useCreateEvent();
  const update = useUpdateEvent();
  const del = useDeleteEvent();
  const saving = create.isPending || update.isPending;

  function patch(p: Partial<Form>) {
    setForm((f) => ({ ...f, ...p }));
    setErrors((e) => ({ ...e, form: undefined, ...Object.fromEntries(Object.keys(p).map((k) => [errKey(k), undefined])) }));
  }
  function setKey(key: string) {
    patch(form.kind === "cert" && auto.current.period && key ? { key, ...periodOf(key) } : { key });
  }
  function pickRound(o: PhaseOption | null) {
    const key = o?.exam?.start;
    patch({ round: o && { round_id: o.round_id, phase: o.phase }, ...(key ? { key, ...(auto.current.period ? periodOf(key) : {}) } : {}) });
    setErrors((e) => ({ ...e, round: undefined, key: undefined }));
  }
  function setPeriod(which: "start" | "end", v: string) {
    if (form.kind === "cert") auto.current.period = false;
    patch(form.kind === "project" && which === "end" && auto.current.due ? { end: v, key: v } : { [which]: v });
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    const errs = validate(form, chosen);
    setErrors(errs);
    if (Object.keys(errs).length) return;
    const done = { onSuccess: onClose, onError: (err: unknown) => setErrors(serverErrors(err, form.kind)) };
    if (!edit) return create.mutate(toInput(form, single), done);
    const p = toPatch(initial, form, single);
    if (!Object.keys(p).length) return onClose();
    update.mutate({ id: edit.event_id, patch: p }, done);
  }

  const kindId = useId();
  const keyId = useId();
  const titleId = useId();
  const dueId = useId();
  const cert = form.kind === "cert";
  return (
    <Modal open onClose={onClose} title={edit ? "일정 수정" : "일정 추가"} width={520}>
      <form onSubmit={submit} noValidate className="flex flex-col gap-4">
        {edit ? (
          <p className="text-[13px] text-muted">
            <span className={cx("fd-chip mr-1.5", cert ? "bg-accent-soft text-accent" : "bg-project-soft text-project")}>{cert ? "자격증 일정" : "프로젝트 일정"}</span>
            종류는 바꿀 수 없어요. 바꾸려면 지우고 새로 만들어 주세요.
          </p>
        ) : (
          <div role="radiogroup" aria-labelledby={kindId} className="fd-seg self-start">
            <span id={kindId} className="sr-only">
              종류
            </span>
            {(["cert", "project"] as const).map((k) => (
              <button
                key={k}
                type="button"
                role="radio"
                aria-checked={form.kind === k}
                onClick={() => (setForm((f) => ({ ...f, kind: k })), setErrors({}))}
                className={cx(
                  "min-w-[88px] justify-center focus-visible:outline-2 focus-visible:outline-accent",
                  form.kind !== k && "hover:text-ink",
                )}
              >
                {k === "cert" ? "자격증" : "프로젝트"}
              </button>
            ))}
          </div>
        )}

        {cert ? (
          <>
            <CertSearch value={form.cert} onChange={(c) => (setMissed(false), patch({ cert: c, round: null }))} error={errors.cert} />
            {!form.cert ? (
              <p className="rounded-lg bg-bg px-3 py-2.5 text-[13px] text-muted">자격증을 고르면 회차가 나와요.</p>
            ) : certId && rounds.isPending ? (
              <p role="status" className="px-1 text-[13px] text-muted">
                회차를 불러오는 중이에요
              </p>
            ) : certId ? (
              <RoundPicker options={options} value={form.round} onChange={pickRound} nextYear={Number(today.slice(0, 4)) + 1} missed={missed} error={errors.round} />
            ) : null}
            <Field
              id={keyId}
              label="응시일"
              hint={chosen?.exam ? `시험 기간 ${md(chosen.exam.start)} ~ ${md(chosen.exam.end)} 안에서 고를 수 있어요` : undefined}
              error={errors.key}
            >
              {(p) => <input {...p} type="date" value={form.key} min={chosen?.exam?.start} max={chosen?.exam?.end} onChange={(e) => setKey(e.target.value)} className={cx(p.className, "min-[420px]:w-[calc(50%-6px)]", !form.key && "text-faint!")} />}
            </Field>
            <PeriodField label="공부 기간" form={form} onChange={setPeriod} hint="기본: 응시일 30일 전 ~ 응시일" error={errors.period} />
          </>
        ) : (
          <>
            <Field id={titleId} label="프로젝트 이름" error={errors.title}>
              {(p) => <input {...p} value={form.title} maxLength={60} onChange={(e) => patch({ title: e.target.value })} />}
            </Field>
            <PeriodField label="프로젝트 기간" form={form} onChange={setPeriod} error={errors.period} />
            <Field id={dueId} label="마감일" hint="기본: 기간 마지막 날" error={errors.key}>
              {(p) => (
                <input
                  {...p}
                  type="date"
                  value={form.key}
                  onChange={(e) => ((auto.current.due = false), patch({ key: e.target.value }))}
                  className={cx(p.className, "min-[420px]:w-[calc(50%-6px)]", !form.key && "text-faint!")}
                />
              )}
            </Field>
            <p className="-mt-1 text-[12px] text-muted">기간과 마감일 중 하나는 있어야 해요. 기간이 겹치는 날일수록 캘린더 칸이 진해져요.</p>
          </>
        )}

        <MemoField value={form.memo} onChange={(memo) => patch({ memo })} />

        {errors.form && (
          <p role="alert" className="rounded-lg bg-bad-soft px-3 py-2 text-[13px] text-bad">
            {errors.form}
          </p>
        )}

        {confirmDel && edit ? (
          <div role="alert" className="flex flex-col gap-2 rounded-xl border border-bad/30 bg-bad-soft p-3">
            <p className="text-sm text-ink">
              ‘<b>{edit.title}</b>’ 일정을 삭제할까요? 되돌릴 수 없어요.
            </p>
            {del.isError && <p className="text-[13px] text-bad">삭제하지 못했어요. 다시 시도해 주세요.</p>}
            <div className="flex justify-end gap-2">
              <Button size="sm" variant="secondary" onClick={() => setConfirmDel(false)}>
                취소
              </Button>
              <Button size="sm" variant="danger" loading={del.isPending} onClick={() => del.mutate(edit.event_id, { onSuccess: onClose })}>
                삭제
              </Button>
            </div>
          </div>
        ) : (
          <div className="mt-2 flex items-center justify-between gap-2">
            {edit ? (
              <button type="button" onClick={() => (del.reset(), setConfirmDel(true))} className="h-10 rounded-lg px-2 text-sm font-bold text-bad hover:bg-bad-soft focus-visible:outline-2 focus-visible:outline-accent">
                삭제
              </button>
            ) : (
              <span />
            )}
            <div className="flex gap-2">
              <Button variant="secondary" size="sm" className="h-10 px-4" onClick={onClose}>
                취소
              </Button>
              <Button type="submit" size="sm" className="h-10 px-4" loading={saving}>
                저장
              </Button>
            </div>
          </div>
        )}
      </form>
    </Modal>
  );
}

const periodOf = (key: string) => {
  const p = studyPeriod(key);
  return { start: p.start, end: p.end };
};
const errKey = (k: string) => (k === "start" || k === "end" ? "period" : k);

function PeriodField({ label, form, onChange, hint, error }: { label: string; form: Form; onChange: (w: "start" | "end", v: string) => void; hint?: string; error?: string }) {
  const msgId = useId();
  const cls = cx(
    "h-[52px] w-full min-w-0 rounded-xl border bg-panel px-4 text-[15px] min-[420px]:flex-1 shadow-soft focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent",
    error ? "border-bad" : "border-line",
  );
  const a11y = { "aria-invalid": error ? true : undefined, "aria-describedby": hint || error ? msgId : undefined };
  return (
    <fieldset className="flex flex-col gap-1.5">
      <legend className="mb-2 text-sm font-bold text-navy">{label}</legend>
      {/* 날짜 칸은 브라우저가 정한 최소 폭이 있어 좁은 화면(420px 미만)에서는 위아래로 */}
      <div className="flex flex-col gap-2 min-[420px]:flex-row min-[420px]:items-center">
        <input type="date" aria-label={`${label} 시작`} value={form.start} onChange={(e) => onChange("start", e.target.value)} className={cx(cls, form.start ? "text-ink" : "text-faint")} {...a11y} />
        {/* 위아래로 쌓여도 「~」를 남긴다(점검표 #34) */}
        <span aria-hidden className="text-center leading-none text-muted min-[420px]:inline">
          ~
        </span>
        <input type="date" aria-label={`${label} 끝`} value={form.end} min={form.start || undefined} onChange={(e) => onChange("end", e.target.value)} className={cx(cls, form.end ? "text-ink" : "text-faint")} {...a11y} />
      </div>
      {(error || hint) && (
        <p id={msgId} className={cx("text-[13px]", error ? "font-medium text-bad" : "text-muted")}>
          {error ?? hint}
        </p>
      )}
    </fieldset>
  );
}

function MemoField({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="flex justify-between text-sm font-bold text-navy">
        메모 (선택)<span className="fd-num text-[12.5px] font-medium text-faint">{value.length} / 500</span>
      </label>
      <textarea
        id={id}
        rows={2}
        maxLength={500}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-h-[88px] resize-none rounded-xl border border-line bg-panel px-4 py-3 text-[15px] text-ink shadow-soft focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent"
      />
    </div>
  );
}

/** 서버 오류 → 입력 아래 문구(fields · 회차 코드), 그 밖은 저장 버튼 위 한 줄 */
function serverErrors(err: unknown, kind: Form["kind"]): FormErrors {
  if (!(err instanceof ApiError)) return { form: "저장하지 못했어요. 잠시 후 다시 시도해 주세요." };
  const f = err.fields ?? {};
  const e: FormErrors = {};
  if (f.title) e[kind === "project" ? "title" : "cert"] = f.title;
  const period = f.period ?? f["period.end"] ?? f["period.start"];
  if (period) e.period = period;
  if (f.key_date) e.key = f.key_date;
  if (f.round_phase || f.round_id) e.round = f.round_phase ?? f.round_id;
  if (err.code === "INVALID_CERT") e.cert = err.message;
  if (err.code === "INVALID_ROUND") e.round = err.message;
  if (err.code === "DATE_OUTSIDE_ROUND") e.key = err.message;
  if (!Object.keys(e).length) e.form = err.status === 0 ? err.message : err.fields ? err.message : "저장하지 못했어요. 잠시 후 다시 시도해 주세요.";
  return e;
}
