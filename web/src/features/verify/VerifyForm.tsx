import { useEffect, useId, useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ApiError } from "@/api/client";
import { qk, useSubmitVerification } from "@/api/queries";
import type { DocType } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { cx } from "@/lib/cx";
import { formatWait } from "@/lib/useCountdown";
import { DOC_TYPES, Icon, PhotoPolicy } from "./shared";

// Figma 10a · 10b · 10d 양식 — 서류 종류 · 이름 · 학교 이름 · 서류 사진 → POST /me/verification (multipart).
// 학교는 가입 때 고른 것(C32)이라 보여 주기만 한다. 서버는 서류 글자에 그 학교 이름과 입력한 이름이 있는지 확인한다.
const MAX_BYTES = 10 * 1024 * 1024;
const TYPES = ["image/jpeg", "image/png"];
const PHOTO_HINT: Record<DocType, string> = {
  student_card: "학생증은 사진이 있는 앞면 전체가 보이게 찍어 주세요.",
  enrollment_cert: "학교 이름과 이름이 보이게 서류 전체를 찍어 주세요.",
  admission_letter: "학교 이름과 이름이 보이게 서류 전체를 찍어 주세요.",
};
const SERVER_PHOTO_ERROR: Record<string, string> = {
  DOC_UNREADABLE: "서류 글자를 읽지 못했어요. 흔들리지 않게, 서류 전체가 보이게 다시 찍어 주세요.",
  DOC_FACE_NOT_FOUND: "얼굴 사진을 찾지 못했어요. 학생증 앞면 전체가 보이게 밝은 곳에서 다시 찍어 주세요.",
  FILE_TYPE: "JPEG · PNG 사진만 낼 수 있어요.",
  FILE_TOO_LARGE: "10MB 이하 사진만 낼 수 있어요.",
};

const sizeText = (bytes: number) => (bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)}MB` : `${Math.max(1, Math.round(bytes / 1024))}KB`);

/** policy=false면 '사진은 이렇게 다뤄요'를 그리지 않는다 — 시안 D는 오른쪽 연보라 칸에 따로 둔다 */
export function VerifyForm({ schoolName, retry, policy = true }: { schoolName: string; retry: boolean; policy?: boolean }) {
  const submit = useSubmitVerification();
  const qc = useQueryClient();
  const [docType, setDocType] = useState<DocType>("student_card");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [photoError, setPhotoError] = useState<string>();
  const [nameError, setNameError] = useState<string>();
  const [alert, setAlert] = useState<string | null>(null);
  const fileId = useId();

  // 미리보기 주소는 다른 사진을 고르거나 화면을 떠나면 놓아 준다 (jsdom에는 createObjectURL이 없다)
  useEffect(() => {
    if (!file || typeof URL.createObjectURL !== "function") return setPreview(null);
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function pick(f: File | undefined) {
    setAlert(null);
    if (!f) return;
    setFile(f);
    setPhotoError(!TYPES.includes(f.type) ? "JPEG · PNG 사진만 낼 수 있어요." : f.size > MAX_BYTES ? "10MB 이하 사진만 낼 수 있어요." : undefined);
  }

  const ready = !!name.trim() && !!file && !photoError;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!ready || !file) return;
    const form = new FormData();
    form.append("doc_type", docType);
    form.append("name", name.trim());
    form.append("file", file);
    setAlert(null);
    setNameError(undefined);
    submit.mutate(form, {
      onError: (err) => {
        if (!(err instanceof ApiError)) return setAlert("잠시 후 다시 시도해 주세요.");
        if (SERVER_PHOTO_ERROR[err.code]) setPhotoError(SERVER_PHOTO_ERROR[err.code]);
        else if (err.code === "VERIFICATION_EXISTS") void qc.invalidateQueries({ queryKey: qk.me }); // 이미 대기 중·완료 → 상태를 다시 받아 그 화면으로
        else if (err.code === "VERIFY_LIMIT") setAlert(`오늘은 더 낼 수 없어요. ${formatWait(Number(err.details?.retry_after ?? 3600))} 뒤에 다시 낼 수 있어요.`);
        else if (err.code === "VALIDATION_FAILED" && err.fields) {
          setNameError(err.fields.name);
          if (err.fields.file) setPhotoError(err.fields.file);
        } else if (err.code === "NETWORK") setAlert("연결을 확인해 주세요.");
        else setAlert(err.message);
      },
    });
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
      <fieldset className="flex flex-col gap-1.5">
        <legend className="mb-2 text-sm font-bold text-navy">서류 종류</legend>
        <div className="grid grid-cols-3 gap-2">
          {DOC_TYPES.map((d) => (
            <label
              key={d.value}
              className={cx(
                "flex h-12 cursor-pointer items-center justify-center rounded-xl text-[15px] has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-accent",
                docType === d.value ? "border-2 border-accent bg-[#f6f3ff] font-bold text-accent" : "border border-line bg-panel font-medium text-sub hover:border-accent/50",
              )}
            >
              <input type="radio" name="doc_type" value={d.value} checked={docType === d.value} onChange={() => setDocType(d.value)} className="sr-only" />
              {d.label}
            </label>
          ))}
        </div>
      </fieldset>

      <Field id="verify-name" label="이름" hint="서류에 적힌 이름 그대로 적어 주세요. 인증이 끝나면 인사말에 써요." error={nameError}>
        {(p) => <input {...p} autoComplete="name" maxLength={30} placeholder="서류에 적힌 이름" value={name} onChange={(e) => setName(e.target.value)} />}
      </Field>

      <Field id="verify-school" label="학교 이름" hint="서류에 이 학교 이름이 보여야 해요. 학교를 바꾸려면 탈퇴 후 다시 가입해요.">
        {(p) => (
          <div className="relative">
            <input {...p} readOnly value={schoolName} className={cx(p.className, "w-full pr-32")} />
            <span className="pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2 text-xs text-muted">가입할 때 고른 학교</span>
          </div>
        )}
      </Field>

      <div className="flex flex-col gap-1.5">
        <label htmlFor={fileId} className="text-sm font-bold text-navy">
          서류 사진
        </label>
        <input
          id={fileId}
          type="file"
          accept="image/jpeg,image/png"
          className="sr-only"
          aria-invalid={photoError ? true : undefined}
          aria-describedby={`${fileId}-msg`}
          onChange={(e) => {
            pick(e.target.files?.[0]);
            e.target.value = ""; // 같은 사진을 다시 골라도 onChange가 오게
          }}
        />
        {file ? (
          <div className={cx("flex items-center gap-3.5 rounded-2xl bg-panel p-3.5", photoError ? "border-[1.5px] border-[#f1b8bb]" : "border border-line")}>
            <span className="grid h-12 w-[76px] shrink-0 place-items-center overflow-hidden rounded-md border border-line bg-bg text-muted">
              {preview ? <img src={preview} alt="" className="size-full object-cover" /> : <Icon name="camera" className="size-5" />}
            </span>
            <span className="flex min-w-0 flex-1 flex-col">
              <span className="truncate text-sm font-medium text-ink">{file.name}</span>
              <span className="text-xs text-muted">{sizeText(file.size)}</span>
            </span>
            <label htmlFor={fileId} className="shrink-0 cursor-pointer text-[13px] font-medium text-accent underline underline-offset-[3px] hover:text-navy">
              다시 고르기
            </label>
          </div>
        ) : (
          <label
            htmlFor={fileId}
            className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-2xl border-[1.5px] border-dashed border-[#c8bfe3] bg-[#fbfaff] px-5 py-[30px] text-center hover:border-accent"
          >
            <span className="grid size-[54px] place-items-center rounded-full bg-lav text-accent">
              <Icon name="camera" className="size-[26px]" />
            </span>
            <span className="text-base font-bold text-accent">사진 찍기 또는 앨범에서 고르기</span>
            <span className="text-xs text-muted">JPEG · PNG · 10MB 이하 · 1장</span>
          </label>
        )}
        <p id={`${fileId}-msg`} className={cx("text-[13px] leading-[1.5]", photoError ? "rounded-2xl bg-bad-soft px-4 py-3 text-[14.5px] font-medium text-[#9b2c30]" : "text-muted")}>
          {photoError ?? PHOTO_HINT[docType]}
        </p>
      </div>

      {policy && <PhotoPolicy />}

      {alert && (
        <p role="alert" className="rounded-2xl bg-bad-soft px-4 py-3 text-sm text-bad">
          {alert}
        </p>
      )}
      <Button type="submit" loading={submit.isPending} disabled={!ready} className="w-full">
        {submit.isPending ? "서류를 읽고 있어요…" : retry ? "다시 제출하기" : "제출하기"}
      </Button>
    </form>
  );
}
