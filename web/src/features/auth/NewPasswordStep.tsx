import { useEffect, useRef, useState, type FormEvent } from "react";
import { ApiError } from "@/api/client";
import { useResetPassword } from "@/api/queries";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { isStrongPassword, PW_RULE } from "@/lib/password";

// Figma 07 — 비밀번호 재설정 3단계. 새 비밀번호 → POST /auth/password/reset (규칙은 가입과 같다, C30).
type Fields = Partial<Record<"password" | "confirm", string>>;
type Props = { verifyToken: string; onDone: () => void; onRestart: (notice: string) => void };

export function NewPasswordStep({ verifyToken, onDone, onRestart }: Props) {
  const reset = useResetPassword();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [fields, setFields] = useState<Fields>({});
  const [alert, setAlert] = useState<string | null>(null);
  const pwRef = useRef<HTMLInputElement>(null);
  useEffect(() => pwRef.current?.focus(), []);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const f: Fields = {};
    if (!password) f.password = "새 비밀번호를 입력해 주세요.";
    else if (!isStrongPassword(password)) f.password = PW_RULE;
    if (!confirm) f.confirm = "새 비밀번호를 한 번 더 입력해 주세요.";
    else if (confirm !== password) f.confirm = "비밀번호가 서로 달라요.";
    setFields(f);
    setAlert(null);
    if (Object.keys(f).length) return;
    reset.mutate(
      { verify_token: verifyToken, new_password: password },
      {
        onSuccess: onDone,
        onError: (err) => {
          if (!(err instanceof ApiError)) return setAlert("잠시 후 다시 시도해 주세요.");
          if (err.code === "VERIFY_TOKEN_INVALID") onRestart("인증 시간이 지났어요. 처음부터 다시 해 주세요.");
          else if (err.code === "WEAK_PASSWORD") setFields({ password: err.message });
          else if (err.code === "NETWORK") setAlert("연결을 확인해 주세요.");
          else setAlert(err.message);
        },
      },
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <Field id="reset-password" label="새 비밀번호" hint={PW_RULE} error={fields.password}>
        {(p) => <input {...p} ref={pwRef} type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
      </Field>
      <Field id="reset-confirm" label="새 비밀번호 확인" error={fields.confirm}>
        {(p) => <input {...p} type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}
      </Field>
      {alert && (
        <p role="alert" className="rounded-lg bg-bad-soft px-3.5 py-2.5 text-sm text-bad">
          {alert}
        </p>
      )}
      <Button type="submit" loading={reset.isPending} className="w-full">
        비밀번호 바꾸기
      </Button>
    </form>
  );
}
