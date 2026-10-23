import type { QueryClient } from "@tanstack/react-query";
import { setSessionLostHandler } from "@/api/client";
import { qk } from "@/api/queries";

/** refresh까지 실패하면 me를 비운다 → RequireAuth가 소개 페이지로 보낸다(?next에 돌아올 곳). */
export function installSessionLostHandler(qc: QueryClient) {
  setSessionLostHandler(() => qc.setQueryData(qk.me, null));
}
