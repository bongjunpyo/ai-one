import { useEffect, useId, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";

// 로그인(01b) · 일정 추가(09) · 동의 팝업(06d·06e)의 틀. 포커스를 안에 가두고 Esc·배경 클릭으로 닫는다.
type Props = { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode; width?: number };

const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';

export function Modal({ open, onClose, title, children, footer, width = 480 }: Props) {
  const boxRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  const titleId = useId();

  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const box = boxRef.current!;
    const items = () => [...box.querySelectorAll<HTMLElement>(FOCUSABLE)];
    (items().find((el) => el.dataset.autofocus !== undefined) ?? items()[0] ?? box).focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        closeRef.current();
      } else if (e.key === "Tab") {
        const els = items();
        if (!els.length) return e.preventDefault();
        const first = els[0];
        const last = els[els.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
      prev?.focus?.();
    };
  }, [open]);

  if (!open) return null;
  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-[#140f29]/45 px-4 py-[6vh]"
      onMouseDown={(e) => e.target === e.currentTarget && closeRef.current()}
    >
      <div ref={boxRef} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1} className="w-full rounded-[26px] bg-panel p-6 shadow-[0_30px_80px_rgba(30,20,70,0.28)] outline-none sm:px-8 sm:py-[30px]" style={{ maxWidth: width }}>
        <div className="flex items-start justify-between gap-4">
          <h2 id={titleId} className="text-[22px] font-bold text-accent sm:text-2xl">
            {title}
          </h2>
          <button type="button" aria-label="닫기" onClick={() => closeRef.current()} className="grid size-9 shrink-0 place-items-center rounded-full bg-bg text-sub hover:text-ink focus-visible:outline-2 focus-visible:outline-accent">
            <svg aria-hidden viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6 6 18M6 6l12 12" strokeLinecap="round" />
            </svg>
          </button>
        </div>
        <div className="mt-5">{children}</div>
        {footer && <div className="mt-6 flex justify-end gap-2.5">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}
