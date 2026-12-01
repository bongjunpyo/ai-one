import type { ReactNode } from "react";
import { PageTop } from "@/components/PageTop";

// 시안 D(C46) 가입 · 비밀번호 재설정 · 서류 인증의 틀 — 위 띠(화면 이름 · 설명 · 단계) / 왼쪽 상자(지금 단계) · 오른쪽 연보라 안내.
type Props = {
  title: string;
  desc?: ReactNode;
  badge?: ReactNode;
  top?: ReactNode;
  boxTitle?: string;
  boxDesc?: ReactNode;
  children: ReactNode;
  foot?: ReactNode;
  aside?: ReactNode;
  below?: ReactNode;
};

export function AuthFrame({ title, desc, badge, top, boxTitle, boxDesc, children, foot, aside, below }: Props) {
  return (
    <>
      <PageTop title={title} desc={desc} badge={badge}>
        {top && <div className="mt-6">{top}</div>}
      </PageTop>
      <div className="fd-wrap flex flex-col gap-6 pb-16 pt-8">
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,760px)_400px]">
          <section className="fd-box">
            {boxTitle && <h2 className="fd-h2">{boxTitle}</h2>}
            {boxDesc && <p className="mt-1.5 text-[14.5px] leading-relaxed text-sub">{boxDesc}</p>}
            <div className={boxTitle || boxDesc ? "mt-6" : undefined}>{children}</div>
            {foot && <p className="mt-6 border-t border-line pt-5 text-center text-sm text-muted">{foot}</p>}
          </section>
          {aside}
        </div>
        {below}
      </div>
    </>
  );
}

/** 오른쪽 연보라 안내 — 아이콘 동그라미 + 한 줄씩 */
export function InfoAside({ title, items }: { title: string; items: [icon: string, text: ReactNode][] }) {
  return (
    <aside className="fd-lav">
      <h3 className="mb-3.5 text-lg font-bold text-navy">{title}</h3>
      <ul>
        {items.map(([d, t], i) => (
          <li key={i} className="flex items-start gap-3 py-2.5 text-[14.5px] leading-relaxed text-sub">
            <span aria-hidden className="grid size-[34px] shrink-0 place-items-center rounded-full bg-panel text-accent">
              <svg viewBox="0 0 24 24" className="size-[17px]" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                <path d={d} />
              </svg>
            </span>
            <span className="pt-[5px]">{t}</span>
          </li>
        ))}
      </ul>
    </aside>
  );
}

export const AI_ICONS = {
  mail: "M3 6h18v12H3z M3 7l9 6 9-6",
  shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9 12l2 2 4-4",
  info: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 11v6 M12 7.5h.01",
  key: "M15 7a4 4 0 1 1-3.5 6L5 19.5V22H2v-3l7-7A4 4 0 0 1 15 7z",
  logout: "M15 4h4v16h-4 M10 8l-4 4 4 4 M6 12h10",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  trash: "M4 7h16 M9 7V4h6v3 M6 7l1 13h10l1-13",
} as const;
