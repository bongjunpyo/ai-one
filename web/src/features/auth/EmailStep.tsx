import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";
import { ApiError } from "@/api/client";
import { useSendEmailCode, type SendCodeBody, type SendCodeResult } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { formatClock, useCountdown } from "@/lib/useCountdown";

// Figma 06a · 07. 본인 메일인지 인증번호로 확인한다 (명세 POST /auth/email/code — 가입 signup · 비밀번호 재설정 reset_password).
// C32 — 아무 이메일(로그인 아이디). 학교는 3단계에서 고르고 가입 뒤 서류로 확인한다.
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

type Props = {
  email: string;
  onEmailChange: (v: string) => void;
  /** 뒤 단계에서 돌아왔을 때의 안내 (인증번호 만료 · 인증 시간 지남) */
  notice: string | null;
  onSent: (email: string, r: SendCodeResult) => void;
  /** 가입(signup) · 비밀번호 재설정(reset_password) */
  purpose?: SendCodeBody["purpose"];
  hint?: string;
};

export function EmailStep({ email, onEmailChange, notice, onSent, purpose = "signup", hint = "로그인 아이디가 돼요. 자주 쓰는 메일이면 돼요." }: Props) {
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
    setFieldError(!v ? "이메일을 입력해 주세요." : !EMAIL_RE.test(v) ? "이메일 형식이 아니에요." : undefined);
    if (!v || !EMAIL_RE.test(v)) return;
    send.mutate(
      { email: v, purpose },
      {
        onSuccess: (r) => onSent(v, r),
        onError: (err) => {
          if (!(err instanceof ApiError)) return setAlert("잠시 후 다시 시도해 주세요.");
          if (err.code === "EMAIL_TAKEN")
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
      <Field id={`${purpose}-email`} label="이메일" hint={hint} error={fieldError}>
        {(p) => (
          <input
            {...p}
            ref={inputRef}
            type="email"
            inputMode="email"
            autoComplete="email"
            placeholder="name@example.com"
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
