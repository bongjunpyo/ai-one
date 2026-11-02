import type { Me } from "@/api/types";

/**
 * 로드맵 · 자격증 · 캘린더 · 마이페이지를 쓸 수 있는지 (C40 · C41).
 * 학생 인증이 승인됐거나 관리자. 아니면 서류 인증 화면(/verify)만 — 서버도 같은 기준으로 403 VERIFICATION_REQUIRED.
 */
export const canUseService = (me: Pick<Me, "is_admin" | "verification">) => me.is_admin || me.verification.status === "approved";
