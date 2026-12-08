import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import type { VerifyCodeResult } from "@/api/queries";
import { AI_ICONS, AuthFrame, InfoAside } from "@/features/auth/AuthFrame";
import { CodeStep } from "@/features/auth/CodeStep";
import { EmailStep } from "@/features/auth/EmailStep";
import { ProfileStep } from "@/features/auth/ProfileStep";
import { Stepper } from "@/features/auth/Stepper";

// 시안 D(C46) · Figma 06a · 06b · 06c — 가입 3단계. 위 띠는 '이메일로 가입' + 단계, 상자 제목이 지금 단계 (계획서 FE-04 · FE-13). 단계 상태는 이 페이지만 들고, 새로고침하면 1단계부터(계획서에서 허용).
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

  let head: { title: string; desc: ReactNode | null };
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
    // 안내는 칸 순서(비밀번호 → 학교 · 학과 · 입학년도 → 동의)대로. 「공식 서비스 아님」은 오른쪽 안내에 이미 있어 아래에는 두지 않는다(점검표 #37)
    head = { title: "정보 입력", desc: "비밀번호를 정하고, 학과와 입학년도로 내 교육과정을 찾아요. 학과 정보는 나중에 마이페이지에서 바꿀 수 있어요." };
    body = <ProfileStep verifyToken={verified.verify_token} schools={verified.schools ?? []} onRestart={restart} />;
    foot = null;
  } else {
    head = { title: "이메일", desc: null };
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
    <AuthFrame
      title="이메일로 가입"
      desc="메일로 받은 인증번호로 본인 메일인지 확인해요. 학교는 가입한 뒤 학생증 같은 서류로 확인해요."
      top={<Stepper steps={STEPS} step={current} label="가입 단계" />}
      boxTitle={head.title}
      boxDesc={head.desc}
      foot={foot}
      aside={
        <InfoAside
          title="가입 안내"
          items={[
            [AI_ICONS.mail, <>메일로 받은 인증번호로 <b className="text-ink">본인 메일인지</b> 확인해요.</>],
            [AI_ICONS.shield, <>지원 학교 <b className="text-ink">명지전문대학</b> · 이메일로 가입하고, 학생증 같은 서류로 학교를 확인해요.</>],
            [AI_ICONS.info, <b className="text-ink">Fde는 학교 공식 서비스가 아니에요.</b>],
          ]}
        />
      }
    >
      {body}
    </AuthFrame>
  );
}
