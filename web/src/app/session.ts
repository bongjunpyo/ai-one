import type { QueryClient } from "@tanstack/react-query";
import { setSessionLostHandler, setVerificationRequiredHandler } from "@/api/client";
import { qk } from "@/api/queries";

/** refresh까지 실패하면 me를 비운다 → RequireAuth가 소개 페이지로 보낸다(?next에 돌아올 곳). */
export function installSessionLostHandler(qc: QueryClient) {
  setSessionLostHandler(() => qc.setQueryData(qk.me, null));
  // 403 VERIFICATION_REQUIRED(C40) — 승인 전인데 화면이 몰랐다. me를 다시 읽으면 RequireAuth가 /verify로 보낸다
  setVerificationRequiredHandler(() => void qc.invalidateQueries({ queryKey: qk.me }));
}
