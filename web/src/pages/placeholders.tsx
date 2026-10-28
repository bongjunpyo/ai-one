import { Link } from "react-router";

// 없는 주소(*). 화면 자리(Stub)는 FE-07 · FE-08로 모두 실제 화면이 됐다.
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
