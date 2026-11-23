import type { ButtonHTMLAttributes } from "react";
import { cx } from "@/lib/cx";

// 시안 D 알약 버튼 — Primary(보라 채움) · Secondary(흰 바탕 테두리) · Ghost. Danger는 탈퇴 버튼(빨간 테두리).
export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

const VARIANT: Record<ButtonVariant, string> = {
  primary: "bg-accent text-white shadow-lift hover:bg-accent/90",
  secondary: "border border-[#ddd] bg-panel text-ink hover:border-accent hover:text-accent",
  ghost: "text-ink hover:bg-bg",
  danger: "border border-[#f1b8bb] bg-panel text-bad hover:bg-bad-soft",
};
const SIZE = { md: "h-12 px-6 text-[15px]", sm: "h-10 px-5 text-sm" };

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant; size?: keyof typeof SIZE; loading?: boolean };

export function Button({ variant = "primary", size = "md", loading = false, disabled, className, children, type = "button", ...rest }: Props) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-full font-bold transition-colors",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        "disabled:cursor-not-allowed disabled:opacity-50 disabled:shadow-none",
        SIZE[size], VARIANT[variant], className,
      )}
      {...rest}
    >
      {loading && <span aria-hidden className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}
