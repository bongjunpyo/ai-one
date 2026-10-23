/** className 합치기 — false·null·undefined는 뺀다. */
export const cx = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(" ");
