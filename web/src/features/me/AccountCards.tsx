import { useId, useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { ApiError } from "@/api/client";
import { useChangePassword, useDeleteMe } from "@/api/queries";
import type { Me } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { cx } from "@/lib/cx";
import { isStrongPassword, PW_RULE } from "@/lib/password";

// 시안 D(C46) · Figma 08a — 내 계정 · 비밀번호 변경 · 탈퇴 (계획서 FE-05, 결정 41). 상자는 시안 D 테두리 상자, 탈퇴는 빨간 제목.

export function Card({ title, children, tone = "plain" }: { title: string; children: ReactNode; tone?: "plain" | "danger" }) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      className="fd-box flex flex-col gap-4"
    >
      <h2 id={id} className={cx("fd-h2", tone === "danger" && "text-bad")}>
        {title}
      </h2>
      {children}
    </section>
  );
}

export function AccountCard({ me }: { me: Me }) {
  return (
    <Card title="내 계정">
      <Field id="me-email" label="이메일" hint="로그인 아이디예요. 바꿀 수 없어요.">
        {(p) => <input {...p} readOnly value={me.email} />}
      </Field>
      {me.is_admin && (
        <Field id="me-role" label="권한" hint="관리자 지정 · 해제는 서버 명령어로만 해요.">
          {(p) => <input {...p} readOnly value="관리자" />}
        </Field>
      )}
      <Field id="me-school" label="학교" hint="학교를 바꾸려면 탈퇴 후 다시 가입해요.">
        {(p) => <input {...p} readOnly value={me.school.name} />}
      </Field>
    </Card>
  );
}

type PwFields = Partial<Record<"current" | "next" | "confirm", string>>;

export function PasswordCard() {
  const change = useChangePassword();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [fields, setFields] = useState<PwFields>({});
  const [alert, setAlert] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const f: PwFields = {};
    if (!current) f.current = "현재 비밀번호를 입력해 주세요.";
    if (!next) f.next = "새 비밀번호를 입력해 주세요.";
    else if (!isStrongPassword(next)) f.next = PW_RULE;
    if (!confirm) f.confirm = "새 비밀번호를 한 번 더 입력해 주세요.";
    else if (confirm !== next) f.confirm = "비밀번호가 서로 달라요.";
    setFields(f);
    setAlert(null);
    setDone(false);
    if (Object.keys(f).length) return;
    change.mutate(
      { current_password: current, new_password: next },
      {
        onSuccess: () => {
          setCurrent("");
          setNext("");
          setConfirm("");
          setDone(true);
        },
        onError: (err) => {
          if (!(err instanceof ApiError)) return setAlert("잠시 후 다시 시도해 주세요.");
          if (err.code === "INVALID_CREDENTIALS") setFields({ current: "현재 비밀번호가 맞지 않아요." });
          else if (err.code === "WEAK_PASSWORD") setFields({ next: err.message });
          else if (err.code === "NETWORK") setAlert("연결을 확인해 주세요.");
          else setAlert(err.message);
        },
      },
    );
  }

  return (
    <Card title="비밀번호 변경">
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        <Field id="me-pw-current" label="현재 비밀번호" error={fields.current}>
          {(p) => <input {...p} type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />}
        </Field>
        <Field id="me-pw-next" label="새 비밀번호" hint={`${PW_RULE} 바꾸면 다른 기기는 로그아웃돼요.`} error={fields.next}>
          {(p) => <input {...p} type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />}
        </Field>
        <Field id="me-pw-confirm" label="새 비밀번호 확인" error={fields.confirm}>
          {(p) => <input {...p} type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}
        </Field>
        {alert && (
          <p role="alert" className="rounded-lg bg-bad-soft px-3.5 py-2.5 text-sm text-bad">
            {alert}
          </p>
        )}
        {done && (
          <p role="status" className="rounded-lg bg-good-soft px-3.5 py-2.5 text-sm text-good">
            비밀번호를 바꿨어요. 다른 기기에서는 로그아웃돼요.
          </p>
        )}
        <div className="flex justify-end">
          <Button type="submit" variant="secondary" size="sm" loading={change.isPending}>
            비밀번호 바꾸기
          </Button>
        </div>
      </form>
    </Card>
  );
}

export function DeleteCard() {
  return (
    <Card title="탈퇴" tone="danger">
      <p className="text-sm leading-[1.5] text-ink">탈퇴하면 이수 과목 · 일정 · 자격증 입력값과 학생 인증 기록이 모두 지워져요.</p>
      <DeleteForm id="me-delete-pw" />
    </Card>
  );
}

/** 비밀번호 확인 → 페이지 안 2단계 확인 → DELETE /me → 소개 화면. 설정의 탈퇴 카드와 승인 전 화면의 탈퇴 창(FE-14 ②)이 같이 쓴다. */
export function DeleteForm({ id }: { id: string }) {
  const del = useDeleteMe();
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string>();
  const [confirming, setConfirming] = useState(false);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!password) return setError("비밀번호를 입력해 주세요.");
    setError(undefined);
    setConfirming(true); // 2단계 확인 — 페이지 안에서
  }

  function onConfirm() {
    del.mutate(
      { password },
      {
        onSuccess: () => navigate("/", { replace: true }),
        onError: (err) => {
          setConfirming(false);
          if (err instanceof ApiError && err.code === "INVALID_CREDENTIALS") setError("비밀번호가 맞지 않아요.");
          else setError(err instanceof ApiError && err.code === "NETWORK" ? "연결을 확인해 주세요." : err.message);
        },
      },
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <Field id={id} label="비밀번호 확인" error={error}>
        {(p) => (
          <input
            {...p}
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              setConfirming(false);
            }}
          />
        )}
      </Field>
      {confirming ? (
        <div className="flex flex-col gap-3 rounded-lg border border-bad/40 bg-panel p-4">
          <p className="text-sm font-bold text-bad">정말 탈퇴할까요? 한 번 지우면 되돌릴 수 없어요.</p>
          <div className="flex gap-2">
            <Button variant="secondary" className="flex-1" onClick={() => setConfirming(false)}>
              취소
            </Button>
            <Button variant="danger" className="flex-1" loading={del.isPending} onClick={onConfirm}>
              네, 탈퇴할게요
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex justify-end">
          <Button type="submit" variant="danger" size="sm">
            탈퇴하기
          </Button>
        </div>
      )}
    </form>
  );
}
