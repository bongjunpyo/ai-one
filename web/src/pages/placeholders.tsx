import { Link, useSearchParams } from "react-router";
import { Button } from "@/components/ui/Button";

// 화면 자리. 각 작업 카드(FE-03~FE-10)가 이 파일의 컴포넌트를 실제 화면으로 바꾼다.
function Stub({ title, task, children }: { title: string; task: string; children?: React.ReactNode }) {
  return (
    <section className="mx-auto max-w-[1200px] px-4 py-10">
      <h1 className="text-[32px] font-bold tracking-tight text-ink">{title}</h1>
      <p className="mt-2 text-muted">화면 준비 중이에요 ({task}).</p>
      {children}
    </section>
  );
}

export function IntroPage() {
  const [sp, setSp] = useSearchParams();
  return (
    <Stub title="학과와 직무만 고르면 졸업까지의 길이 보여요" task="FE-03">
      <div className="mt-6 flex gap-3">
        <Button onClick={() => setSp({ ...Object.fromEntries(sp), login: "1" })}>로그인</Button>
        <Link to="/signup" className="inline-flex h-11 items-center rounded-lg border border-line bg-panel px-5 font-bold text-ink">
          학교 이메일로 가입
        </Link>
      </div>
    </Stub>
  );
}
export const SignupPage = () => <Stub title="가입" task="FE-04" />;
export const ResetPasswordPage = () => <Stub title="비밀번호 재설정" task="FE-05" />;
export const RoadmapPage = () => <Stub title="로드맵" task="FE-06" />;
export const CertsPage = () => <Stub title="자격증" task="FE-07" />;
export const CalendarPage = () => <Stub title="캘린더" task="FE-08" />;
export const MyPage = () => <Stub title="마이페이지" task="FE-05" />;
export function NotFoundPage() {
  return (
    <section className="mx-auto max-w-[1200px] px-4 py-24 text-center">
      <h1 className="text-2xl font-bold text-ink">없는 화면이에요</h1>
      <Link to="/" className="mt-4 inline-block font-bold text-accent underline">
        처음으로
      </Link>
    </section>
  );
}
