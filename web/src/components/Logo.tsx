import { Link } from "react-router";

// Fde Connected Plan. 로그인 상태면 /roadmap, 아니면 / (C4).
export function Logo({ to }: { to: string }) {
  return (
    <Link to={to} className="inline-flex h-11 w-fit shrink-0 items-center rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent" aria-label="Fde 처음으로">
      <img src="/brand/fde-logo.svg" alt="" aria-hidden="true" width={336} height={100} className="h-9 w-auto" draggable={false} />
    </Link>
  );
}
