import { useState } from "react";
import { Link, useLocation, useNavigate, useSearchParams } from "react-router";
import { useCertSearch } from "@/api/queries";
import { LoginModal } from "@/features/auth/LoginModal";
import { svgIcon } from "@/features/certs/CertCardGrid";
import { cx } from "@/lib/cx";

// 시안 D1(C46) · Figma 01 소개 페이지 + 01b 로그인 모달. 로그아웃 상태만 본다 — 로그인 상태면 RedirectIfAuthed가 /roadmap으로 (C4).
// 모달은 ?login=1로 연다: 헤더의 "로그인", 보호된 화면에서 튕겨 온 경우(RequireAuth가 붙임).
// 위: 할 수 있는 일 · 전문대 취업 통계 카드(출처) · 로그인하면 보이는 내 진행 예시. 아래: 자격증 찾아보기 · 나의 3년 로드맵 예시 · 만든 기능.
// 자격증 화면은 로그인(승인) 뒤에만 열려서(C40) 검색 결과를 누르면 로그인 창이 먼저 뜬다 — 시안의 "로그인 없이도 돼요"는 쓰지 않는다.

const I = {
  chart: "M4 20V10 M10 20V4 M16 20v-7 M22 20H2",
  shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9 12l2 2 4-4",
  award: "M12 2a6 6 0 1 0 0 12 6 6 0 0 0 0-12z M8.5 13 7 22l5-3 5 3-1.5-9",
  check: "m5 12 5 5 9-10",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3 2",
  route: "M6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M18 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4z M6 15V9a4 4 0 0 1 4-4h4 M18 9v6a4 4 0 0 1-4 4h-4",
  cal: "M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4",
  file: "M6 2h9l5 5v15H6z M14 2v6h6 M9 13h6 M9 17h6",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-4-4",
};

// 전문대 취업 통계 — 교육부 「2024년도 고등교육기관 졸업자 취업통계」(2025-12-30) · 고용노동부 「2026 국가기술자격 통계연보」(2026-06-25)
// · 국가데이터처 「2026년 5월 경제활동인구조사 청년층 부가조사」(임금근로자 첫 취업 평균 소요기간). 값을 바꾸면 출처 줄도 같이.
const STATS = [
  { c: "bg-c-teal", i: I.chart, label: "전문대 졸업자 취업률", sub: "2024 졸업자 · 교육부", v: "72.1", u: "%", pos: "xl:left-0 xl:top-[110px]" },
  { c: "bg-c-violet", i: I.shield, label: "전문대 유지취업률", sub: "취업 11개월 뒤 재직", v: "75.7", u: "%", pos: "xl:left-[195px] xl:top-[20px]" },
  { c: "bg-c-orange", i: I.award, label: "국가기술자격 응시", sub: "2025년 · 고용노동부", v: "229", u: "만 명", pos: "xl:left-[195px] xl:top-[270px]" },
  { c: "bg-c-green", i: I.check, label: "국가기술자격 취득", sub: "2025년 · 고용노동부", v: "71", u: "만 명", pos: "xl:left-[390px] xl:top-[80px]" },
  { c: "bg-c-pink", i: I.clock, label: "첫 취업까지", sub: "청년 평균 · 2026.5", v: "11.2", u: "개월", pos: "xl:left-[390px] xl:top-[330px]" },
];
const SOURCE = "출처 · 교육부 「2024년도 고등교육기관 졸업자 취업통계」(2025.12) · 고용노동부 「2026 국가기술자격 통계연보」(2026.6) · 국가데이터처 「2026년 5월 청년층 부가조사」";
const CAN_DO = [
  { title: "학기별 로드맵", to: "/roadmap", tab: "로드맵", desc: "1-1학기부터 졸업 학기까지 들어야 할 과목" },
  { title: "직무 맞춤 자격증", to: "/certs", tab: "자격증", desc: "응시 요건 · 시험 과목 · 접수 일정을 카드로" },
  { title: "공부 · 프로젝트 캘린더", to: "/calendar", tab: "캘린더", desc: "바쁜 날일수록 진하게 표시" },
];
// 자격증 찾아보기 예시 — 명지전문대 정보통신공학과가 안내한 자격(학과 소개 페이지). 로그인 전 첫 화면은 자동 요청 없이 이름 · 등급만 — 일정은 자격증 화면에서
const EXAMPLES = [
  { id: "qnet-1320", name: "정보처리기사", grade: "기사" },
  { id: "qnet-2290", name: "정보처리산업기사", grade: "산업기사" },
  { id: "qnet-6921", name: "프로그래밍기능사", grade: "기능사" },
  { id: "icqa-network", name: "네트워크관리사", grade: "2급" },
];
const STEPS = [
  ["학과 선택", "명지전문대학 학과 목록에서"],
  ["희망 직무 선택", "학과의 인재양성유형"],
  ["로드맵 · 자격증 확인", "학기별 과목과 도움이 되는 자격증"],
  ["캘린더에 일정 추가", "응시일 D-24처럼 남은 날까지"],
] as const;
const PREVIEW = [
  ["1-1", "완료", "done"], ["1-2", "완료", "done"], ["2-1", "진행 중", "now"],
  ["2-2", "예정", ""], ["3-1", "예정", ""], ["3-2", "예정", ""],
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
      <section className="relative overflow-hidden">
        <div aria-hidden className="fd-band" />
        <div className="fd-wrap relative grid gap-10 py-12 xl:grid-cols-[400px_1fr] xl:gap-[30px] xl:py-[50px]">
          <div>
            <p className="inline-flex h-7 items-center rounded-full bg-panel px-3 text-[13px] font-medium text-navy">진로 설계 도우미 · 베타</p>
            <h1 className="mt-3.5 text-[32px] font-bold leading-[1.3] tracking-tight text-ink sm:text-[34px]">
              학과와 직무만 고르면
              <br />
              <span className="text-accent">졸업까지의 길</span>이 보여요
            </h1>
            <p className="mt-2 text-[15px] leading-relaxed text-sub">학기별 수강 로드맵, 직무에 맞는 자격증, 공부 · 프로젝트 일정을 한곳에서 관리하는 진로 설계 서비스입니다.</p>
            <div className="mt-[30px] flex items-baseline gap-3.5">
              <h2 className="text-[22px] font-bold text-accent">Fde로 할 수 있는 일</h2>
              <span aria-hidden className="text-lg text-[#aaa]">
                /
              </span>
              <span className="text-lg font-medium text-sub">이용 순서</span>
            </div>
            <ul className="mt-1.5">
              {CAN_DO.map((f) => (
                <li key={f.to}>
                  <Link to={f.to} className="grid grid-cols-[1fr_auto_18px] items-center gap-x-3 gap-y-1 py-3.5 focus-visible:outline-2 focus-visible:outline-accent">
                    <span className="text-lg font-medium text-ink">{f.title}</span>
                    <span className="text-sm text-sub">{f.tab}</span>
                    <span aria-hidden className="text-right text-xl text-ink">
                      ›
                    </span>
                    <span className="col-span-3 flex items-center gap-1.5 text-sm text-sub">
                      {svgIcon(I.check, "size-[15px] text-[#888]")}
                      {f.desc}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="relative">
            <ul aria-label="전문대 취업 통계" className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:block xl:h-[520px]">
              {STATS.map((s) => (
                <li key={s.label} className={cx("fd-scard flex flex-col gap-1 xl:absolute xl:w-[185px]", s.pos)}>
                  <span className={cx("fd-ic mb-3", s.c)}>{svgIcon(s.i)}</span>
                  <span className="break-keep text-base font-medium leading-snug text-ink xl:whitespace-nowrap">{s.label}</span>
                  <span className="break-keep text-[13px] text-[#555] xl:whitespace-nowrap">{s.sub}</span>
                  <span className="mt-2.5 text-ink">
                    <span className="fd-num text-[23px] font-bold tracking-tight">{s.v}</span>
                    <span className="ml-1 text-[13px] font-medium">{s.u}</span>
                  </span>
                </li>
              ))}
            </ul>
            <MineExample />
            {/* 떠 있으면(absolute) 띠 높이에 안 들어가 두 줄째가 띠 끝에 걸쳤다(점검표 #19) */}
            <p className="mt-6 text-xs leading-relaxed text-muted xl:mt-4">{SOURCE}</p>
          </div>
        </div>
      </section>

      <div className="fd-wrap grid gap-[22px] pb-16 pt-2.5 lg:grid-cols-[0.9fr_1.15fr] xl:grid-cols-[0.9fr_1.15fr_440px]">
        <CertFinder />
        <section aria-labelledby="intro-roadmap" className="fd-box">
          <div className="flex items-baseline gap-3.5">
            <h2 id="intro-roadmap" className="fd-h2">
              나의 3년 로드맵
            </h2>
            <span className="ml-auto text-sm text-ink">예시</span>
          </div>
          <div className="mt-4 grid gap-[18px] sm:grid-cols-[150px_1fr]">
            <figure aria-label="로드맵 화면 예시" className="flex flex-col gap-1.5 rounded-[14px] border border-line bg-[linear-gradient(160deg,#fff_40%,#f1edfd)] p-3.5">
              <b className="text-xs text-accent">예시 · 정보통신공학과</b>
              <span className="text-[11px] text-[#777]">시스템 응용 SW개발 엔지니어</span>
              {PREVIEW.map(([t, s, k]) => (
                <span key={t} className={cx("flex h-[22px] items-center rounded-md px-2 text-[11px]", k === "done" ? "bg-accent text-white" : k === "now" ? "bg-[#ffe9d2] text-warn" : "bg-[#f1eff6] text-[#777]")}>
                  {t} {s}
                </span>
              ))}
            </figure>
            <ol>
              {STEPS.map(([t, m], i) => (
                <li key={t} className="flex flex-col gap-0.5 border-b border-[#f2f0f5] py-2.5 last:border-b-0">
                  <span className="text-base font-medium text-ink">
                    <span className="fd-num mr-2 text-accent">0{i + 1}</span>
                    {t}
                  </span>
                  <span className="pl-[26px] text-sm text-sub">{m}</span>
                </li>
              ))}
            </ol>
          </div>
        </section>
        <section aria-label="Fde 기능" className="flex flex-col gap-3 rounded-[20px] bg-lav p-5 shadow-box lg:col-span-2 xl:col-span-1">
          <ul className="flex flex-wrap gap-2">
            {[["이수 체크", I.check], ["졸업요건 진행률", I.chart], ["취득 자격증", I.award]].map(([t, d]) => (
              <li key={t} className="inline-flex h-10 items-center gap-1.5 whitespace-nowrap rounded-full bg-panel px-3.5 text-sm font-medium text-navy">
                {svgIcon(d, "size-4")}
                {t}
              </li>
            ))}
          </ul>
          <ul className="grid gap-2.5 min-[480px]:grid-cols-2">
            {[["학기별 로드맵", I.route, "text-c-teal"], ["자격증 추천 · 상세", I.award, "text-c-orange"], ["일정 캘린더 · D-day", I.cal, "text-c-green"], ["포트폴리오 PDF", I.file, "text-c-pink"]].map(([t, d, c]) => (
              <li key={t} className="flex h-[62px] items-center gap-3 whitespace-nowrap rounded-[14px] bg-panel px-[18px] text-[14.5px] font-medium text-ink">
                <span className={cx("flex", c)}>{svgIcon(d, "size-[22px]")}</span>
                {t}
              </li>
            ))}
          </ul>
          <p className="flex min-h-[74px] flex-wrap items-center gap-x-2.5 gap-y-1 rounded-[40px] bg-panel px-[30px] py-3 text-[15px] font-medium text-ink">
            <span className="flex items-center gap-2.5 whitespace-nowrap">
              <span className="flex text-accent">{svgIcon(I.shield, "size-[22px]")}</span>
              학생증 OCR 학교 인증
            </span>
            <small className="ml-auto whitespace-nowrap text-xs font-normal text-muted">얼굴 · 학번 자동 가림</small>
          </p>
        </section>
      </div>

      <LoginModal open={loginOpen} onClose={closeLogin} notice={passed.notice} defaultEmail={passed.email} />
    </>
  );
}

/** 로그인하면 보이는 내 진행 요약(예시) — 진짜 데이터가 아니라 화면 예시(목 학생 홍길동과 같은 숫자) */
function MineExample() {
  const bar = (label: string, done: number, req: number, unit: string) => (
    <div className="mt-3.5">
      <div className="flex items-baseline text-[13px] font-medium text-ink">
        {label}
        <span className="ml-auto">
          <b className="fd-num text-sm text-accent">{done}</b>
          <span className="fd-num text-xs text-sub">
            {" "}
            / {req}
            {unit}
          </span>
        </span>
      </div>
      <div className="mt-1.5 h-[7px] overflow-hidden rounded bg-[#ebe6f8]">
        <i className="block h-full rounded bg-[linear-gradient(90deg,#7e66ea,#5b3fd1)]" style={{ width: `${(done / req) * 100}%` }} />
      </div>
    </div>
  );
  return (
    <figure aria-label="로그인하면 보이는 내 진행 예시" className="mt-6 rounded-[26px] bg-panel p-5 shadow-card xl:absolute xl:left-[595px] xl:top-[64px] xl:mt-0 xl:w-[268px]">
      <span className="fd-chip bg-accent-soft text-accent">로그인하면 · 예시</span>
      <b className="mt-3 block text-lg text-ink">홍길동 님의 진행</b>
      <span className="block text-[12.5px] text-muted">정보통신공학과 2026학번 · 2학년 1학기</span>
      {bar("전공 학점", 27, 66, "학점")}
      {bar("이수 학기", 2, 6, "학기")}
      <hr className="mb-1 mt-4 border-0 border-t border-[#edf1f5]" />
      <div className="grid grid-cols-[auto_1fr] items-center gap-x-2.5 gap-y-0.5 py-2">
        <span className="fd-num row-span-2 grid size-[46px] place-items-center rounded-[14px] bg-[#f3effd] text-sm font-bold text-accent">D-20</span>
        <small className="text-xs text-muted">다가오는 일정 · 11.7 (토)</small>
        <b className="truncate text-[14.5px] text-ink">정보처리산업기사 실기</b>
      </div>
      <div className="grid grid-cols-[auto_1fr] items-center gap-x-2.5 gap-y-0.5 py-2">
        <span className="row-span-2 grid size-[46px] place-items-center rounded-[14px] bg-warn-soft text-warn">{svgIcon(I.award, "size-5")}</span>
        {/* 「관련도 ●●●」는 윗줄에 — 이름 뒤에 두면 좁은 예시 카드(1280px 이상 268px)에서 다음 줄로 떨어졌다(jp #132 리뷰) */}
        <small className="flex items-center gap-1.5 whitespace-nowrap text-xs text-muted">
          추천 자격증 1순위 · 관련도
          <span aria-hidden className="inline-flex gap-[3px]">
            {[0, 1, 2].map((k) => (
              <i key={k} className="size-[7px] rounded-full bg-accent" />
            ))}
          </span>
        </small>
        <b className="text-[14.5px] text-ink">정보처리산업기사</b>
      </div>
    </figure>
  );
}

/** 자격증 찾아보기 — 이름 검색(GET /certs?q=, 입력할 때만) · 예시 자격증. 누르면 자격증 화면(로그인 전이면 로그인 창이 먼저) */
function CertFinder() {
  const [q, setQ] = useState("");
  const navigate = useNavigate();
  const found = useCertSearch(q);
  const go = (id: string) => navigate(`/certs?cert=${encodeURIComponent(id)}`);
  return (
    <section aria-labelledby="intro-certs" className="fd-box">
      <div className="flex items-baseline gap-3.5">
        <h2 id="intro-certs" className="fd-h2">
          자격증 찾아보기
        </h2>
        <Link to="/certs" className="ml-auto text-sm text-ink hover:text-accent">
          바로가기 ›
        </Link>
      </div>
      <div className="relative mb-1.5 mt-4">
        <label htmlFor="intro-q" className="sr-only">
          자격증 이름으로 찾기
        </label>
        <div className="flex h-[46px] items-center rounded-full border border-line pl-[18px] pr-1.5 focus-within:outline-2 focus-within:outline-accent">
          <input id="intro-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="자격증 이름으로 찾기" className="min-w-0 flex-1 text-sm text-ink placeholder:text-faint focus-visible:outline-none" />
          <span aria-hidden className="grid size-[34px] place-items-center rounded-full bg-accent text-white">
            {svgIcon(I.search, "size-4")}
          </span>
        </div>
        {q.trim() && (
          <ul aria-label="찾은 자격증" className="absolute inset-x-0 z-20 mt-2 max-h-72 overflow-y-auto rounded-2xl border border-line bg-panel py-1.5 shadow-[0_20px_50px_rgba(30,20,70,0.18)]">
            {found.isPending ? (
              <li className="px-4 py-3 text-sm text-muted">찾는 중이에요</li>
            ) : (found.data ?? []).length === 0 ? (
              <li className="px-4 py-3 text-sm text-muted">'{q.trim()}'이(가) 든 자격증이 없어요.</li>
            ) : (
              (found.data ?? []).slice(0, 12).map((c) => (
                <li key={c.cert_id}>
                  <button type="button" onClick={() => go(c.cert_id)} className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[15px] hover:bg-bg">
                    <span className="font-medium text-ink">{c.name}</span>
                    {c.grade && <span className="text-[13px] text-muted">{c.grade}</span>}
                  </button>
                </li>
              ))
            )}
          </ul>
        )}
      </div>
      <ul>
        {EXAMPLES.map((c) => (
          <ExampleRow key={c.id} id={c.id} name={c.name} grade={c.grade} onPick={go} />
        ))}
      </ul>
    </section>
  );
}

function ExampleRow({ id, name, grade, onPick }: { id: string; name: string; grade: string; onPick: (id: string) => void }) {
  return (
    <li className="border-b border-[#f2f0f5] last:border-b-0">
      <button type="button" onClick={() => onPick(id)} className="grid w-full grid-cols-[1fr_auto_18px] items-center gap-3 py-[13px] text-left focus-visible:outline-2 focus-visible:outline-accent sm:grid-cols-[1fr_180px_18px]">
        <span className="text-base font-medium text-ink">{name}</span>
        <span className="flex items-center gap-1.5 text-sm text-sub sm:whitespace-nowrap">
          {svgIcon(I.cal, "size-[15px] text-[#888]")}
          {grade} · 접수 일정 보기
        </span>
        <span aria-hidden className="text-right text-xl">
          ›
        </span>
      </button>
    </li>
  );
}
