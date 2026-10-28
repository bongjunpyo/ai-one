import { Link, useLocation, useSearchParams } from "react-router";
import { LoginModal } from "@/features/auth/LoginModal";
import { cx } from "@/lib/cx";

// Figma 01 소개 페이지 + 01b 로그인 모달. 로그아웃 상태만 본다 — 로그인 상태면 RedirectIfAuthed가 /roadmap으로 (C4).
// 모달은 ?login=1로 연다: 헤더의 "로그인", 보호된 화면에서 튕겨 온 경우(RequireAuth가 붙임).

const FEATURES = [
  { no: "01", title: "학기별 로드맵", body: "학과와 희망 직무를 고르면 1-1학기부터 졸업 학기까지 들어야 할 과목을 한눈에 보여줍니다." },
  { no: "02", title: "직무 맞춤 자격증", body: "직무에 필요한 자격증의 응시 요건, 시험 과목, 접수 일정을 카드로 정리해 드립니다." },
  { no: "03", title: "공부·프로젝트 캘린더", body: "자격증 공부 기간과 프로젝트 마감을 등록하면, 바쁜 날일수록 진하게 표시됩니다." },
];
const STEPS = ["학과 선택", "희망 직무 선택", "로드맵·자격증 확인"];
const PREVIEW = [
  ["1-1", "완료"], ["1-2", "완료"], ["2-1", "진행 중"],
  ["2-2", "예정"], ["3-1", "예정"], ["3-2", "예정"],
] as const;

export function IntroPage() {
  const [sp, setSp] = useSearchParams();
  // 비밀번호 재설정 뒤 넘어온 안내 · 이메일 (주소에는 남기지 않는다)
  const passed = (useLocation().state ?? {}) as { notice?: string; email?: string };
  const loginOpen = sp.get("login") === "1";
  const closeLogin = () => {
    const next = new URLSearchParams(sp);
    next.delete("login");
    setSp(next, { replace: true });
  };

  return (
    <>
      <section className="bg-bg">
        <div className="mx-auto grid max-w-[1200px] items-center gap-12 px-4 py-16 lg:grid-cols-[1fr_520px] lg:py-24">
          <div>
            <p className="inline-block rounded-full bg-accent-soft px-3 py-1 text-[13px] font-medium text-accent">진로 설계 도우미 · 베타</p>
            <h1 className="mt-5 text-[40px] font-bold leading-[1.25] tracking-tight text-ink [text-wrap:balance] sm:text-[52px]">
              학과와 직무만 고르면
              <br />
              졸업까지의 길이 보여요
            </h1>
            <p className="mt-6 max-w-[34rem] text-[17px] leading-relaxed text-muted">
              AI:ON은 학기별 수강 로드맵, 직무에 맞는 자격증, 공부·프로젝트 일정을 한곳에서 관리하는 진로 설계 서비스입니다.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/signup" className="inline-flex h-11 items-center rounded-lg bg-accent px-5 text-[15px] font-bold text-white hover:bg-accent/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
                시작하기
              </Link>
              <a href="#features" className="inline-flex h-11 items-center rounded-lg border border-line bg-panel px-5 text-[15px] font-bold text-ink hover:bg-bg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
                둘러보기
              </a>
            </div>
            <p className="mt-6 text-sm text-muted">
              지원 학교 <b className="font-medium text-ink">명지전문대학</b> · 이메일로 가입하고, 학생증 같은 서류로 학교를 확인해요
            </p>
          </div>

          <figure className="rounded-2xl border border-line bg-panel p-7 shadow-[0_12px_32px_rgba(0,0,0,0.06)]" aria-label="로드맵 화면 예시">
            <div className="flex items-start justify-between gap-3">
              <p className="text-[13px] text-muted">정보통신공학과 · 시스템 응용 SW개발 엔지니어</p>
              <span className="shrink-0 rounded bg-bg px-1.5 py-0.5 text-[11px] font-bold text-muted">예시</span>
            </div>
            <p className="mt-3 text-lg font-bold text-ink">나의 3년 로드맵</p>
            <ol className="mt-4 grid grid-cols-3 gap-2">
              {PREVIEW.map(([term, state]) => {
                const on = state === "진행 중";
                return (
                  <li key={term} className={cx("rounded-lg border px-3 py-3 text-center", on ? "border-accent bg-accent text-white" : "border-line text-ink")}>
                    <span className="block text-[17px] font-bold">{term}</span>
                    <span className={cx("mt-0.5 block text-xs", on ? "text-white/85" : "text-muted")}>{state}</span>
                  </li>
                );
              })}
            </ol>
            <p className="mt-4 rounded-lg bg-warn-soft px-4 py-3 text-sm text-ink">
              <b className="mr-2 font-bold text-warn">D-24</b>정보처리산업기사 필기 응시일
            </p>
          </figure>
        </div>
      </section>

      <section id="features" className="scroll-mt-16 bg-panel">
        <div className="mx-auto max-w-[1200px] px-4 py-20">
          <h2 className="text-[28px] font-bold tracking-tight text-ink">AI:ON으로 할 수 있는 일</h2>
          <ul className="mt-8 grid gap-6 md:grid-cols-3">
            {FEATURES.map((f) => (
              <li key={f.no} className="rounded-2xl bg-bg p-7">
                <p className="text-sm font-bold text-accent">{f.no}</p>
                <h3 className="mt-3 text-xl font-bold text-ink">{f.title}</h3>
                <p className="mt-3 text-[15px] leading-relaxed text-muted">{f.body}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="bg-bg">
        <div className="mx-auto flex max-w-[1200px] flex-wrap items-center gap-4 px-4 py-16">
          <h2 className="mr-4 text-2xl font-bold tracking-tight text-ink">3단계면 충분해요</h2>
          <ol className="flex flex-wrap gap-3">
            {STEPS.map((s, i) => (
              <li key={s} className="rounded-full border border-line bg-panel px-5 py-3 text-[15px] font-medium text-ink">
                <span aria-hidden>{"①②③"[i]} </span>
                {s}
              </li>
            ))}
          </ol>
        </div>
      </section>

      <footer className="border-t border-line bg-bg">
        <div className="mx-auto flex max-w-[1200px] flex-wrap justify-between gap-2 px-4 py-8 text-[13px] text-muted">
          <p>© 2026 AI:ON</p>
          <p>학교 공식 서비스가 아니에요 · 교육과정은 2026학년도 교과과정표 기준</p>
        </div>
      </footer>

      <LoginModal open={loginOpen} onClose={closeLogin} notice={passed.notice} defaultEmail={passed.email} />
    </>
  );
}
