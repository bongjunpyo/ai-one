import { Link } from "react-router";
import { useMe } from "@/api/queries";
import { PageTop } from "@/components/PageTop";

// 없는 주소(*). 다른 화면처럼 위 띠(PageTop) + 상자로 — 가운데 글자 한 줄만 있어 모양이 달랐다(점검표 #36).
export function NotFoundPage() {
  const me = useMe();
  const home = me.data ? "/roadmap" : "/";
  return (
    <>
      <PageTop title="없는 화면이에요" desc="주소가 바뀌었거나 잘못 들어온 것 같아요." />
      <div className="fd-wrap pb-16 pt-8">
        <section className="fd-box flex flex-wrap items-center gap-x-4 gap-y-3">
          <p className="text-[15px] text-sub">{me.data ? "로드맵에서 다시 시작해 보세요." : "처음 화면에서 다시 시작해 보세요."}</p>
          <Link
            to={home}
            className="inline-flex h-10 items-center rounded-full bg-accent px-5 text-sm font-bold text-white shadow-lift hover:bg-accent/90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent sm:ml-auto"
          >
            {me.data ? "로드맵으로" : "처음으로"}
          </Link>
        </section>
      </div>
    </>
  );
}
