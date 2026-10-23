import type { ButtonHTMLAttributes } from "react";
import { cx } from "@/lib/cx";

// Figma Button(4:21) — Primary · Secondary · Ghost. Danger는 탈퇴 버튼(08a)용.
export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

const VARIANT: Record<ButtonVariant, string> = {
  primary: "bg-accent text-white hover:bg-accent/90",
  secondary: "border border-line bg-panel text-ink hover:bg-bg",
  ghost: "text-ink hover:bg-bg",
  danger: "bg-bad text-white hover:bg-bad/90",
};
const SIZE = { md: "h-11 px-5 text-[15px]", sm: "h-9 px-3.5 text-sm" };

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant; size?: keyof typeof SIZE; loading?: boolean };

export function Button({ variant = "primary", size = "md", loading = false, disabled, className, children, type = "button", ...rest }: Props) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-lg font-bold transition-colors",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        "disabled:cursor-not-allowed disabled:opacity-50",
        SIZE[size], VARIANT[variant], className,
      )}
      {...rest}
    >
      {loading && <span aria-hidden className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}
