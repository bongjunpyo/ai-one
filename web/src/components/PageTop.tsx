import type { ReactNode } from "react";

// 시안 D 위 띠 — 연보라 그라데이션(오른쪽 끝 둥글게) 위에 보라 제목 · 설명 · (선택) 배지 · 오른쪽 버튼 · 아래 줄(고르기 · 단계 · 탭).
type Props = { title: ReactNode; desc?: ReactNode; badge?: ReactNode; titleExtra?: ReactNode; actions?: ReactNode; children?: ReactNode; className?: string };

export function PageTop({ title, desc, badge, titleExtra, actions, children, className }: Props) {
  return (
    <section className={className ? `fd-top ${className}` : "fd-top"}>
      <div aria-hidden className="fd-band" />
      <div className="fd-wrap">
        {badge && <div className="mb-3">{badge}</div>}
        <div className="flex flex-wrap items-center gap-x-3.5 gap-y-2">
          <h1 className="fd-title">{title}</h1>
          {titleExtra}
          {actions && <div className="ml-auto flex flex-wrap items-center gap-2.5">{actions}</div>}
        </div>
        {desc && <p className="fd-desc">{desc}</p>}
        {children}
      </div>
    </section>
  );
}
