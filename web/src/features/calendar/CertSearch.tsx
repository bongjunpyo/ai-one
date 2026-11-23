import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { useCertSearch } from "@/api/queries";
import type { CertBrief } from "@/api/types";
import { sourceChip } from "@/features/certs/format";
import { cx } from "@/lib/cx";
import type { CertPick } from "./eventForm";

// 일정 추가 창(09a)의 자격증 칸 — 이름 · 옛 이름 검색(1자부터, 0.3초 쉬었다가 GET /certs?q=). 목록에 없으면 적은 이름 그대로(명세 — cert_id 또는 title).
// 마이페이지 취득 자격증(FE-10)은 cert_id로만 저장하므로 allowFree={false} — "직접 입력" 없이 목록 안에서만.
type Props = { value: CertPick | null; onChange: (v: CertPick | null) => void; error?: string; allowFree?: boolean; hint?: string };
type Option = { type: "cert"; cert: CertBrief } | { type: "free"; name: string };

export const certMeta = (c: CertPick) => (c.cert_id === null ? "직접 입력" : [c.grade, sourceChip(c.source)].filter(Boolean).join(" · "));

function useDebounced<T>(value: T, ms: number) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function CertSearch({ value, onChange, error, allowFree = true, hint }: Props) {
  const id = useId();
  const listId = useId();
  const msgId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const term = useDebounced(q.trim(), 300);
  const search = useCertSearch(term);
  const options: Option[] = [
    ...(term && search.data ? search.data.map((cert) => ({ type: "cert" as const, cert })) : []),
    ...(allowFree && q.trim() ? [{ type: "free" as const, name: q.trim() }] : []),
  ];
  const none = !allowFree && open && !!term && term === q.trim() && search.isSuccess && !options.length;

  function choose(o: Option) {
    onChange(o.type === "cert" ? { cert_id: o.cert.cert_id, name: o.cert.name, grade: o.cert.grade ?? null, source: o.cert.source } : { cert_id: null, name: o.name });
    setOpen(false);
    setQ("");
  }
  function onKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (!open || !options.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => (a + (e.key === "ArrowDown" ? 1 : options.length - 1)) % options.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      choose(options[Math.min(active, options.length - 1)]);
    } else if (e.key === "Escape") {
      // 목록만 닫고 창(Modal)은 그대로
      e.stopPropagation();
      setOpen(false);
    }
  }

  const msg = error ?? hint ?? '이름 · 옛 이름으로 찾아요. 자격증 화면의 "캘린더에 추가"로 오면 미리 채워져요.';
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-bold text-navy">
        자격증
      </label>
      {value ? (
        <div className="flex h-11 items-center justify-between gap-2 rounded-lg border-[1.5px] border-accent bg-accent-soft px-3">
          <p id={id} className="min-w-0 truncate text-[15px] text-ink">
            <b>{value.name}</b> <span className="text-[12px] text-muted">{certMeta(value)}</span>
          </p>
          <button
            type="button"
            aria-label="자격증 다시 고르기"
            onClick={() => (onChange(null), requestAnimationFrame(() => inputRef.current?.focus()))}
            className="grid size-7 shrink-0 place-items-center rounded-md text-muted hover:bg-panel hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
          >
            <svg aria-hidden viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6 6 18M6 6l12 12" strokeLinecap="round" />
            </svg>
          </button>
        </div>
      ) : (
        <div className="relative">
          <input
            ref={inputRef}
            id={id}
            role="combobox"
            aria-expanded={open && options.length > 0}
            aria-controls={listId}
            aria-autocomplete="list"
            aria-activedescendant={open && options.length ? `${listId}-${Math.min(active, options.length - 1)}` : undefined}
            aria-invalid={error ? true : undefined}
            aria-describedby={msgId}
            autoComplete="off"
            maxLength={60}
            placeholder="자격증 이름"
            value={q}
            onChange={(e) => (setQ(e.target.value), setOpen(true), setActive(0))}
            onFocus={() => setOpen(true)}
            onBlur={() => setOpen(false)}
            onKeyDown={onKeyDown}
            className={cx(
              "h-[52px] w-full rounded-xl border bg-panel px-[18px] text-[15px] text-ink shadow-soft placeholder:text-faint focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent",
              error ? "border-bad" : "border-line",
            )}
          />
          {open && options.length > 0 && (
            <ul id={listId} role="listbox" aria-label="자격증 검색 결과" className="absolute inset-x-0 top-[58px] z-10 max-h-64 overflow-y-auto rounded-2xl border border-line bg-panel py-1.5 shadow-[0_20px_50px_rgba(30,20,70,0.18)]">
              {options.map((o, i) => (
                <li
                  key={o.type === "cert" ? o.cert.cert_id : "free"}
                  id={`${listId}-${i}`}
                  role="option"
                  aria-selected={i === active}
                  onMouseDown={(e) => (e.preventDefault(), choose(o))}
                  onMouseEnter={() => setActive(i)}
                  className={cx("cursor-pointer px-3 py-2 text-sm", i === active && "bg-bg", o.type === "free" && "border-t border-line text-muted")}
                >
                  {o.type === "cert" ? (
                    <>
                      <b className="text-ink">{o.cert.name}</b>{" "}
                      <span className="text-[12px] text-muted">{[o.cert.grade, sourceChip(o.cert.source)].filter(Boolean).join(" · ")}</span>
                    </>
                  ) : (
                    <>
                      목록에 없으면 <b className="text-ink">‘{o.name}’</b>로 직접 입력
                    </>
                  )}
                </li>
              ))}
            </ul>
          )}
          {none && (
            <p role="status" className="absolute inset-x-0 top-12 z-10 rounded-lg border border-line bg-panel px-3 py-2 text-sm text-muted shadow-lg">
              ‘{q.trim()}’ — 목록에 없는 자격증이에요.
            </p>
          )}
        </div>
      )}
      <p id={msgId} className={cx("text-xs", error ? "text-bad" : "text-muted")}>
        {msg}
      </p>
    </div>
  );
}
