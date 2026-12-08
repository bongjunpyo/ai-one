import type { ReactNode } from "react";

// 시안 D 위 띠 — 연보라 그라데이션(오른쪽 끝 둥글게) 위에 보라 제목 · 설명 · (선택) 배지 · 오른쪽 버튼 · 아래 줄(고르기 · 단계 · 탭).
type Props = { title: ReactNode; desc?: ReactNode; badge?: ReactNode; titleExtra?: ReactNode; actions?: ReactNode; children?: ReactNode; className?: string };

export function PageTop({ title, desc, badge, titleExtra, actions, children, className }: Props) {
  return (
    <section className={className ? `fd-top ${className}` : "fd-top"}>
      <div aria-hidden className="fd-band" />
      <div className="fd-wrap">
        {badge && <div className="mb-3">{badge}</div>}
        {/* 오른쪽 버튼(actions)은 넓은 화면에서 제목 줄 배지 바로 뒤, 좁은 화면에서 설명 아래 —
            오른쪽 끝(ml-auto)이면 띠의 둥근 끝에 반쯤 걸치고, 좁으면 제목과 설명 사이에 끼었다(점검표 #30) */}
        <div className="grid grid-cols-[auto_1fr] items-center gap-x-3.5 gap-y-2 sm:grid-cols-[auto_auto_1fr]">
          <h1 className="fd-title">{title}</h1>
          <div className="flex flex-wrap items-center gap-2.5">{titleExtra}</div>
          {desc && <p className="fd-desc col-span-2 mt-0! sm:col-span-3 sm:row-start-2">{desc}</p>}
          {actions && <div className="col-span-2 flex flex-wrap items-center gap-2.5 sm:col-span-1 sm:col-start-3 sm:row-start-1">{actions}</div>}
        </div>
        {children}
      </div>
    </section>
  );
}
