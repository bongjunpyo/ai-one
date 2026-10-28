import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import type { VerifyCodeResult } from "@/api/queries";
import { CodeStep } from "@/features/auth/CodeStep";
import { EmailStep } from "@/features/auth/EmailStep";
import { ProfileStep } from "@/features/auth/ProfileStep";
import { Stepper } from "@/features/auth/Stepper";

// Figma 06a · 06b · 06c — 가입 3단계 (계획서 FE-04 · FE-13). 단계 상태는 이 페이지만 들고, 새로고침하면 1단계부터(계획서에서 허용).
// C32 — 이메일은 본인 확인용(로그인 아이디), 학교는 3단계에서 고르고 가입 뒤 /verify에서 서류로 확인한다.
type Step = 1 | 2 | 3;
type Sent = { expiresIn: number; resendAt: number };

const STEPS = ["이메일", "인증번호", "정보 입력"];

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
    head = { title: "인증번호 입력", desc: `${email} 주소로 6자리 인증번호를 보냈어요. ${Math.round(sent.expiresIn / 60)}분 안에 입력해 주세요.` };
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
    body = <ProfileStep verifyToken={verified.verify_token} schools={verified.schools ?? []} onRestart={restart} />;
    foot = <span className="text-xs">AI:ON은 학교 공식 서비스가 아니에요.</span>;
  } else {
    head = { title: "이메일로 가입", desc: "메일로 받은 인증번호로 본인 메일인지 확인해요. 학교는 가입한 뒤 학생증 같은 서류로 확인해요." };
    body = (
      <EmailStep
        email={email}
        onEmailChange={setEmail}
        notice={notice}
        onSent={(v, r) => {
          setEmail(v);
          setSent({ expiresIn: r.expires_in, resendAt: Date.now() + r.resend_after * 1000 });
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
        <Stepper steps={STEPS} step={current} label="가입 단계" />
        <h1 className="mt-5 text-2xl font-bold text-ink">{head.title}</h1>
        <p className="mt-2 text-sm leading-relaxed text-muted">{head.desc}</p>
        <div className="mt-6">{body}</div>
      </div>
      <p className="mt-6 text-center text-sm text-muted">{foot}</p>
    </section>
  );
}
