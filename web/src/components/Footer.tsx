import { useMe } from "@/api/queries";

// 시안 D 푸터(짙은 회색). 로그인 전에는 "학교 공식 서비스가 아니에요"와 데이터 기준을 보여 주고,
// 로그인 뒤에는 안내 문구 없이 저작권 줄만(C36 — 로그인 뒤 화면 아래에는 안내 문구를 두지 않는다).
export function Footer() {
  const me = useMe();
  const loggedIn = !!me.data;
  return (
    <footer className="mt-10 bg-[#333] text-[#ddd]">
      <div className="fd-wrap py-6 sm:py-8">
        {!loggedIn && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-[#4a4a4a] pb-5 text-sm">
            <span className="font-medium text-white">학교 공식 서비스가 아니에요</span>
            <span aria-hidden className="text-[#777]">·</span>
            <span>
              지원 학교 <b className="font-medium text-white">명지전문대학</b> · 이메일로 가입하고, 학생증 같은 서류로 학교를 확인해요
            </span>
          </div>
        )}
        <div className={loggedIn ? "flex items-center gap-4" : "mt-5 flex flex-wrap items-center gap-4"}>
          <p className="m-0 text-sm leading-relaxed sm:text-[15px]">
            {!loggedIn && (
              <>
                교육과정 2026학년도 교과과정표 · 자격 정보 Q-Net · 한국산업인력공단 공개 자료 기준
                <br />
              </>
            )}
            © 2026 Fde
          </p>
          <img src="/brand/fde-logo-white.svg" alt="" aria-hidden width={336} height={100} className="ml-auto h-7 w-auto opacity-55" draggable={false} />
        </div>
      </div>
    </footer>
  );
}
