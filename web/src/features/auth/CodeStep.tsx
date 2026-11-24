import { useEffect, useId, useRef, useState } from "react";
import { ApiError } from "@/api/client";
import { useSendEmailCode, useVerifyEmailCode, type VerifyCodeBody, type VerifyCodeResult } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { cx } from "@/lib/cx";
import { formatClock, formatWait, useCountdown } from "@/lib/useCountdown";

// Figma 06b. 6자리가 차면 바로 확인한다 (명세 POST /auth/email/verify).
// 입력은 보이지 않는 <input> 하나 위에 칸 6개를 그린다 — 붙여넣기 · 문자 자동 채우기(one-time-code)가 그대로 된다.
const LEN = 6;

type Props = {
  email: string;
  /** 다시 받기가 열리는 시각(ms) */
  resendAt: number;
  onResendAt: (ms: number) => void;
  onVerified: (r: VerifyCodeResult) => void;
  onExpired: () => void;
  purpose?: VerifyCodeBody["purpose"];
};

export function CodeStep({ email, resendAt, onResendAt, onVerified, onExpired, purpose = "signup" }: Props) {
  const verify = useVerifyEmailCode();
  const resend = useSendEmailCode();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [resent, setResent] = useState(false);
  const [lockedUntil, setLockedUntil] = useState<number | null>(null);
  const [focused, setFocused] = useState(false);
  const wait = useCountdown(resendAt);
  const lockWait = useCountdown(lockedUntil);
  const locked = lockWait > 0;
  const inputRef = useRef<HTMLInputElement>(null);
  const id = useId();
  useEffect(() => inputRef.current?.focus(), []);

  function submit(value: string) {
    if (value.length !== LEN || verify.isPending || locked) return;
    setError(null);
    verify.mutate(
      { email, purpose, code: value },
      {
        onSuccess: onVerified,
        onError: (err) => {
          if (!(err instanceof ApiError)) return setError("잠시 후 다시 시도해 주세요.");
          if (err.code === "CODE_INVALID") {
            const left = err.details?.attempts_left;
            setError(left == null ? "인증번호가 맞지 않아요." : `인증번호가 맞지 않아요. 남은 시도 ${left}회`);
            inputRef.current?.select(); // 바로 다시 치면 덮어쓴다
          } else if (err.code === "CODE_EXPIRED") onExpired();
          else if (err.code === "CODE_LOCKED") setLockedUntil(Date.now() + Number(err.details?.retry_after ?? 900) * 1000);
          else if (err.code === "NETWORK") setError("연결을 확인해 주세요.");
          else setError(err.message);
        },
      },
    );
  }

  function onResend() {
    resend.mutate(
      { email, purpose },
      {
        onSuccess: (r) => {
          onResendAt(Date.now() + r.resend_after * 1000);
          setResent(true);
          setCode("");
          setError(null);
          inputRef.current?.focus();
        },
        onError: (err) => {
          if (err instanceof ApiError && err.code === "RESEND_TOO_SOON") onResendAt(Date.now() + Number(err.details?.retry_after ?? 60) * 1000);
          else if (err instanceof ApiError && err.code === "MAIL_UNAVAILABLE") setError("지금 메일을 보낼 수 없어요. 잠시 후 다시 시도해 주세요.");
          else setError(err instanceof ApiError && err.code === "NETWORK" ? "연결을 확인해 주세요." : err.message);
        },
      },
    );
  }

  const invalid = !!error;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit(code);
      }}
      noValidate
      className="flex flex-col gap-4"
    >
      <div className="relative">
        <label htmlFor={id} className="sr-only">
          인증번호 6자리
        </label>
        <input
          ref={inputRef}
          id={id}
          value={code}
          onChange={(e) => {
            const v = e.target.value.replace(/\D/g, "").slice(0, LEN);
            setCode(v);
            setError(null);
            setResent(false);
            if (v.length === LEN) submit(v);
          }}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={LEN}
          disabled={locked}
          aria-invalid={invalid || undefined}
          aria-describedby={error || locked ? `${id}-msg` : undefined}
          className="absolute inset-0 z-10 size-full cursor-text opacity-0"
        />
        <div aria-hidden className="grid grid-cols-6 gap-2 sm:gap-2.5">
          {Array.from({ length: LEN }, (_, i) => (
            <div
              key={i}
              className={cx(
                "fd-num grid h-14 place-items-center rounded-[14px] border-[1.5px] bg-panel text-2xl font-bold text-ink shadow-soft sm:h-[66px] sm:text-[26px]",
                invalid ? "border-bad ring-3 ring-bad/10" : focused && i === Math.min(code.length, LEN - 1) ? "border-accent ring-3 ring-accent/15" : "border-line",
                locked && "bg-bg text-muted",
              )}
            >
              {code[i] ?? ""}
            </div>
          ))}
        </div>
      </div>

      <div aria-live="polite">
        {locked ? (
          <p id={`${id}-msg`} role="alert" className="text-sm text-bad">
            인증번호를 여러 번 틀려서 잠시 잠겼어요. {formatWait(lockWait)} 뒤에 다시 시도해 주세요.
          </p>
        ) : error ? (
          <p id={`${id}-msg`} role="alert" className="text-sm text-bad">
            {error}
          </p>
        ) : resent ? (
          <p className="text-sm text-good">인증번호를 다시 보냈어요.</p>
        ) : null}
      </div>

      <p className="text-sm text-muted">
        메일이 안 왔나요?{" "}
        <button type="button" onClick={onResend} disabled={wait > 0 || resend.isPending} className="font-bold text-ink underline-offset-2 hover:underline disabled:cursor-not-allowed disabled:no-underline disabled:opacity-70">
          {wait > 0 ? `다시 받기 · ${formatClock(wait)} 후` : "다시 받기"}
        </button>
      </p>

      <Button type="submit" loading={verify.isPending} disabled={code.length !== LEN || locked} className="w-full">
        확인
      </Button>
    </form>
  );
}
