import { Link } from "react-router";

// Figma Logo(4:28). 로그인 상태면 /roadmap, 아니면 / (C4).
export function Logo({ to }: { to: string }) {
  return (
    <Link to={to} className="flex items-center gap-2 rounded-md focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent" aria-label="AI:ON 처음으로">
      <span aria-hidden className="grid size-7 place-items-center rounded-md bg-accent text-sm font-bold text-white">
        A
      </span>
      <span className="whitespace-nowrap text-lg font-bold tracking-tight text-ink">AI:ON</span>
    </Link>
  );
}
