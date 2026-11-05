import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { AI_ICONS, AuthFrame, InfoAside } from "@/features/auth/AuthFrame";
import { CodeStep } from "@/features/auth/CodeStep";
import { EmailStep } from "@/features/auth/EmailStep";
import { NewPasswordStep } from "@/features/auth/NewPasswordStep";
import { Stepper } from "@/features/auth/Stepper";

// Figma 07 — 비밀번호 재설정 (계획서 FE-05). 가입(06a·06b)의 이메일 · 인증번호 단계를 purpose=reset_password로 다시 쓴다.
// 명세대로 가입 여부와 상관없이 같은 안내를 한다(계정이 있는지 알려 주지 않음). 성공하면 로그인 모달을 안내와 함께 연다.
type Step = 1 | 2 | 3;
const STEPS = ["이메일", "인증번호", "새 비밀번호"];
const RESET_DONE = "비밀번호를 바꿨어요. 새 비밀번호로 로그인해 주세요.";

export function ResetPasswordPage() {
  const navigate = useNavigate();
  const [step, setStep] = useState<Step>(1);
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<{ expiresIn: number; resendAt: number } | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const restart = (msg: string | null) => {
    setNotice(msg);
    setToken(null);
    setStep(1);
  };

  let title = "이메일";
  let desc: ReactNode = null;
  let body: ReactNode;
  const current: Step = step === 3 && token ? 3 : step === 2 && sent ? 2 : 1;
  if (current === 2 && sent) {
    title = "인증번호 입력";
    desc = `가입한 이메일이면 ${email} 주소로 6자리 인증번호를 보냈어요. ${Math.round(sent.expiresIn / 60)}분 안에 입력해 주세요.`;
    body = (
      <CodeStep
        purpose="reset_password"
        email={email}
        resendAt={sent.resendAt}
        onResendAt={(ms) => setSent({ ...sent, resendAt: ms })}
        onVerified={(r) => {
          setToken(r.verify_token);
          setStep(3);
        }}
        onExpired={() => restart("인증번호가 만료됐어요. 다시 받아 주세요.")}
      />
    );
  } else if (current === 3 && token) {
    title = "새 비밀번호";
    desc = "새 비밀번호로 바꾸면 다른 기기에서는 로그아웃돼요.";
    body = <NewPasswordStep verifyToken={token} onRestart={restart} onDone={() => navigate("/?login=1", { replace: true, state: { notice: RESET_DONE, email } })} />;
  } else {
    body = (
      <EmailStep
        purpose="reset_password"
        hint="가입할 때 쓴 이메일(로그인 아이디)을 적어 주세요."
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
  }

  return (
    <AuthFrame
      title="비밀번호 재설정"
      desc="가입한 이메일로 인증번호를 보내 드려요. 확인하면 새 비밀번호를 정할 수 있어요."
      top={<Stepper steps={STEPS} step={current} label="재설정 단계" />}
      boxTitle={title}
      boxDesc={desc}
      aside={
        <InfoAside
          title="이렇게 바꿔요"
          items={[
            [AI_ICONS.mail, <>가입할 때 쓴 이메일(로그인 아이디)로 <b className="text-ink">6자리 인증번호</b>를 받아요.</>],
            [AI_ICONS.key, <>인증번호를 확인하면 <b className="text-ink">새 비밀번호</b>를 정해요.</>],
            [AI_ICONS.logout, "새 비밀번호로 바꾸면 다른 기기에서는 로그아웃돼요."],
          ]}
        />
      }
      foot={
        current === 2 ? (
          <>
            이메일을 잘못 적었나요?{" "}
            <button type="button" onClick={() => restart(null)} className="font-bold text-accent underline underline-offset-2">
              이메일 다시 입력
            </button>
          </>
        ) : (
          <>
            비밀번호가 생각났나요?{" "}
            <Link to="/?login=1" className="font-bold text-accent underline underline-offset-2">
              로그인
            </Link>
          </>
        )
      }
    >
      {body}
    </AuthFrame>
  );
}
