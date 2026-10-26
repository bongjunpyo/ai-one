import { useId, useState, type FormEvent } from "react";
import { Link } from "react-router";
import { ApiError } from "@/api/client";
import { useLogin } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { cx } from "@/lib/cx";
import { formatWait, useCountdown } from "@/lib/useCountdown";

// Figma 01b. 로그인 = 학교 이메일 + 비밀번호 (A1). 성공하면 RedirectIfAuthed가 ?next 또는 /roadmap으로 보낸다.
type Fields = Partial<Record<"email" | "password", string>>;

export function LoginModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const login = useLogin();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fields, setFields] = useState<Fields>({});
  const [error, setError] = useState<string | null>(null);
  const [lockedUntil, setLockedUntil] = useState<number | null>(null);
  const wait = useCountdown(lockedUntil);
  const locked = wait > 0;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const f: Fields = {};
    if (!email.trim()) f.email = "학교 이메일을 입력해 주세요.";
    if (!password) f.password = "비밀번호를 입력해 주세요.";
    setFields(f);
    setError(null);
    if (Object.keys(f).length) return;
    login.mutate(
      { email: email.trim(), password },
      {
        onError: (err) => {
          if (!(err instanceof ApiError)) return setError("잠시 후 다시 시도해 주세요.");
          if (err.code === "INVALID_CREDENTIALS") setError("이메일 또는 비밀번호가 맞지 않아요.");
          else if (err.code === "LOGIN_LOCKED") {
            const sec = Number(err.details?.retry_after ?? 900);
            setLockedUntil(Date.now() + sec * 1000);
            setError(null);
          } else if (err.code === "VALIDATION_FAILED" && err.fields) setFields({ email: err.fields.email, password: err.fields.password });
          else if (err.code === "NETWORK") setError("연결을 확인해 주세요.");
          else setError(err.message);
        },
      },
    );
  }

  return (
    <Modal open={open} onClose={onClose} title="로그인" width={420}>
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        <Field id="login-email" label="학교 이메일" error={fields.email}>
          {(p) => (
            <input {...p} type="email" inputMode="email" autoComplete="username" placeholder="hong@mjc.ac.kr" value={email} onChange={(e) => setEmail(e.target.value)} data-autofocus />
          )}
        </Field>
        <Field id="login-password" label="비밀번호" error={fields.password}>
          {(p) => <input {...p} type="password" autoComplete="current-password" placeholder="비밀번호" value={password} onChange={(e) => setPassword(e.target.value)} />}
        </Field>
        <div className="-mt-2 flex justify-end">
          <Link to="/reset-password" onClick={onClose} className="text-[13px] text-muted underline-offset-2 hover:underline">
            비밀번호를 잊으셨나요?
          </Link>
        </div>

        <div aria-live="polite" className="min-h-0">
          {locked ? (
            <p role="alert" className="rounded-lg bg-bad-soft px-3.5 py-2.5 text-sm text-bad">
              로그인을 5번 실패해서 잠시 잠겼어요. {formatWait(wait)} 뒤에 다시 시도해 주세요.
            </p>
          ) : error ? (
            <p role="alert" className="rounded-lg bg-bad-soft px-3.5 py-2.5 text-sm text-bad">
              {error}
            </p>
          ) : null}
        </div>

        <Button type="submit" loading={login.isPending} disabled={locked} className="w-full">
          로그인
        </Button>
      </form>
      <div className="mt-6 border-t border-line pt-5 text-center text-sm text-muted">
        회원가입을 안 하셨나요?{" "}
        <Link to="/signup" onClick={onClose} className="font-bold text-accent underline underline-offset-2">
          회원가입하러가기 →
        </Link>
      </div>
    </Modal>
  );
}

type InputProps = { id: string; className: string; "aria-invalid"?: boolean; "aria-describedby"?: string };

function Field({ id, label, error, children }: { id: string; label: string; error?: string; children: (p: InputProps) => React.ReactNode }) {
  const msgId = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-medium text-muted">
        {label}
      </label>
      {children({
        id,
        className: cx(
          "h-11 rounded-lg border bg-panel px-3.5 text-[15px] text-ink placeholder:text-muted/70",
          "focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent",
          error ? "border-bad" : "border-line",
        ),
        "aria-invalid": error ? true : undefined,
        "aria-describedby": error ? msgId : undefined,
      })}
      {error && (
        <p id={msgId} className="text-xs text-bad">
          {error}
        </p>
      )}
    </div>
  );
}
