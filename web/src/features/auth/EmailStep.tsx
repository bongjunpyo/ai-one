import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";
import { ApiError } from "@/api/client";
import { useSendEmailCode, type SendCodeResult } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { formatClock, useCountdown } from "@/lib/useCountdown";

// Figma 06a. 이메일 도메인으로 학교를 판별해 인증번호를 보낸다 (명세 POST /auth/email/code, purpose=signup).
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Props = {
  email: string;
  onEmailChange: (v: string) => void;
  /** 뒤 단계에서 돌아왔을 때의 안내 (인증번호 만료 · 인증 시간 지남) */
  notice: string | null;
  onSent: (email: string, r: SendCodeResult) => void;
};

export function EmailStep({ email, onEmailChange, notice, onSent }: Props) {
  const send = useSendEmailCode();
  const [fieldError, setFieldError] = useState<string>();
  const [alert, setAlert] = useState<ReactNode>(null);
  const [retryAt, setRetryAt] = useState<number | null>(null);
  const wait = useCountdown(retryAt);
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => inputRef.current?.focus(), []);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const v = email.trim();
    setAlert(null);
    setFieldError(!v ? "학교 이메일을 입력해 주세요." : !EMAIL_RE.test(v) ? "이메일 형식이 아니에요." : undefined);
    if (!v || !EMAIL_RE.test(v)) return;
    send.mutate(
      { email: v, purpose: "signup" },
      {
        onSuccess: (r) => onSent(v, r),
        onError: (err) => {
          if (!(err instanceof ApiError)) return setAlert("잠시 후 다시 시도해 주세요.");
          if (err.code === "SCHOOL_NOT_SUPPORTED") setFieldError("학교 이메일만 가입할 수 있어요. 명지전문대학은 @mjc.ac.kr이에요.");
          else if (err.code === "SCHOOL_PREPARING") setFieldError(err.message);
          else if (err.code === "EMAIL_TAKEN")
            setAlert(
              <>
                이미 가입한 이메일이에요.{" "}
                <Link to="/?login=1" className="font-bold underline underline-offset-2">
                  로그인
                </Link>
              </>,
            );
          else if (err.code === "MAIL_UNAVAILABLE") setAlert("지금 메일을 보낼 수 없어요. 잠시 후 다시 시도해 주세요.");
          else if (err.code === "RESEND_TOO_SOON") setRetryAt(Date.now() + Number(err.details?.retry_after ?? 60) * 1000);
          else if (err.code === "VALIDATION_FAILED" && err.fields?.email) setFieldError(err.fields.email);
          else if (err.code === "NETWORK") setAlert("연결을 확인해 주세요.");
          else setAlert(err.message);
        },
      },
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {notice && (
        <p role="status" className="rounded-lg bg-warn-soft px-3.5 py-2.5 text-sm text-warn">
          {notice}
        </p>
      )}
      <Field id="signup-email" label="학교 이메일" hint="명지전문대학 메일(@mjc.ac.kr)만 가입할 수 있어요." error={fieldError}>
        {(p) => (
          <input
            {...p}
            ref={inputRef}
            type="email"
            inputMode="email"
            autoComplete="email"
            placeholder="hong@mjc.ac.kr"
            value={email}
            onChange={(e) => onEmailChange(e.target.value)}
          />
        )}
      </Field>
      {(alert || wait > 0) && (
        <p role="alert" className="rounded-lg bg-bad-soft px-3.5 py-2.5 text-sm text-bad">
          {wait > 0 ? `방금 인증번호를 보냈어요. ${formatClock(wait)} 뒤에 다시 받을 수 있어요.` : alert}
        </p>
      )}
      <Button type="submit" loading={send.isPending} disabled={wait > 0} className="w-full">
        인증번호 받기
      </Button>
    </form>
  );
}
