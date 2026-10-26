import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import type { VerifyCodeResult } from "@/api/queries";
import type { SchoolBrief } from "@/api/types";
import { CodeStep } from "@/features/auth/CodeStep";
import { EmailStep } from "@/features/auth/EmailStep";
import { ProfileStep } from "@/features/auth/ProfileStep";
import { cx } from "@/lib/cx";

// Figma 06a · 06b · 06c — 가입 3단계 (계획서 FE-04). 단계 상태는 이 페이지만 들고, 새로고침하면 1단계부터(계획서에서 허용).
type Step = 1 | 2 | 3;
type Sent = { school: SchoolBrief; expiresIn: number; resendAt: number };

const STEPS = ["학교 이메일", "인증번호", "정보 입력"];

/** 받침이 있으면(ㄹ 빼고) "으로", 없으면 "로" — "명지전문대학으로" */
const withRo = (word: string) => {
  const c = word.charCodeAt(word.length - 1) - 0xac00;
  const jong = c >= 0 && c < 11172 ? c % 28 : 0;
  return word + (jong && jong !== 8 ? "으로" : "로");
};

export function SignupPage() {
  const [step, setStep] = useState<Step>(1);
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<Sent | null>(null);
  const [verified, setVerified] = useState<VerifyCodeResult | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const restart = (msg: string | null) => {
    setNotice(msg);
    setVerified(null);
    setStep(1);
  };

  let head: { title: string; desc: ReactNode };
  let body: ReactNode;
  let foot: ReactNode;
  if (step === 2 && sent) {
    head = { title: "인증번호 입력", desc: `${email}로 6자리 인증번호를 보냈어요. ${Math.round(sent.expiresIn / 60)}분 안에 입력해 주세요.` };
    body = (
      <CodeStep
        email={email}
        resendAt={sent.resendAt}
        onResendAt={(ms) => setSent({ ...sent, resendAt: ms })}
        onVerified={(r) => {
          setVerified(r);
          setStep(3);
        }}
        onExpired={() => restart("인증번호가 만료됐어요. 다시 받아 주세요.")}
      />
    );
    foot = (
      <>
        이메일을 잘못 적었나요?{" "}
        <button type="button" onClick={() => restart(null)} className="font-bold text-accent underline underline-offset-2">
          이메일 다시 입력
        </button>
      </>
    );
  } else if (step === 3 && verified) {
    head = { title: "정보 입력", desc: "학과와 입학년도로 내 교육과정을 찾아요. 나중에 마이페이지에서 바꿀 수 있어요." };
    body = <ProfileStep verifyToken={verified.verify_token} departments={verified.departments ?? []} onRestart={restart} />;
    foot = <span className="text-xs">AI:ON은 학교 공식 서비스가 아니에요.</span>;
  } else {
    head = { title: "학교 이메일로 가입", desc: "학교 메일로 받은 인증번호로 본인과 학교를 확인해요. 인증번호는 가입과 비밀번호 재설정에만 써요." };
    body = (
      <EmailStep
        email={email}
        onEmailChange={setEmail}
        notice={notice}
        onSent={(v, r) => {
          setEmail(v);
          setSent({ school: r.school, expiresIn: r.expires_in, resendAt: Date.now() + r.resend_after * 1000 });
          setNotice(null);
          setStep(2);
        }}
      />
    );
    foot = (
      <>
        이미 계정이 있나요?{" "}
        <Link to="/?login=1" className="font-bold text-accent underline underline-offset-2">
          로그인
        </Link>
      </>
    );
  }
  const current: Step = step === 2 && sent ? 2 : step === 3 && verified ? 3 : 1;

  return (
    <section className="mx-auto w-full max-w-[480px] px-4 py-10 sm:py-14">
      <div className="rounded-2xl border border-line bg-panel p-6 sm:p-8">
        <Stepper step={current} />
        {current === 2 && sent && (
          <p className="mt-5 inline-flex items-center gap-1.5 rounded-full bg-accent-soft px-3 py-1 text-[13px] font-medium text-accent">
            <CheckIcon className="size-3.5" />
            {withRo(sent.school.name)} 확인했어요
          </p>
        )}
        <h1 className="mt-5 text-2xl font-bold text-ink">{head.title}</h1>
        <p className="mt-2 text-sm leading-relaxed text-muted">{head.desc}</p>
        <div className="mt-6">{body}</div>
      </div>
      <p className="mt-6 text-center text-sm text-muted">{foot}</p>
    </section>
  );
}

function Stepper({ step }: { step: Step }) {
  return (
    <ol aria-label="가입 단계" className="flex items-center gap-2 text-[13px]">
      {STEPS.map((label, i) => {
        const n = i + 1;
        const done = n < step;
        const cur = n === step;
        return (
          <li key={label} aria-current={cur ? "step" : undefined} className="flex items-center gap-2">
            {i > 0 && <span aria-hidden className={cx("h-0.5 w-5 rounded sm:w-7", n <= step ? "bg-accent" : "bg-line")} />}
            <span className={cx("grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold", done || cur ? "bg-accent text-white" : "bg-bg text-muted")}>
              {done ? <CheckIcon className="size-3.5" /> : n}
            </span>
            {/* 좁은 화면에선 지금 단계 이름만 */}
            <span className={cx(cur ? "font-bold text-ink" : "hidden text-muted sm:inline", done && "sm:font-medium sm:text-ink")}>
              {label}
              {done && <span className="sr-only"> (완료)</span>}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

const CheckIcon = ({ className }: { className?: string }) => (
  <svg aria-hidden viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="3">
    <path d="m5 12 5 5 9-10" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);
