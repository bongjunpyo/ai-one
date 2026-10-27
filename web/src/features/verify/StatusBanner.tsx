import { Link, useLocation } from "react-router";
import { useMe } from "@/api/queries";
import { cx } from "@/lib/cx";
import { Icon } from "./shared";

// Figma 10e — 학생 인증 대기 · 반려일 때 헤더 바로 아래 띠 (C33: 그동안에도 서비스는 그대로 쓴다).
// 닫기 없음. 승인되면 사라진다. /verify 화면 자신은 내용으로 상태를 보여 주니 띄우지 않는다.
export function StatusBanner() {
  const me = useMe();
  const loc = useLocation();
  const status = me.data?.verification.status;
  if ((status !== "pending" && status !== "rejected") || loc.pathname === "/verify") return null;
  const rejected = status === "rejected";

  return (
    <div role="status" className={cx("border-b border-line", rejected ? "bg-bad-soft" : "bg-warn-soft")}>
      <div className="mx-auto flex min-h-11 max-w-[1200px] flex-wrap items-center gap-x-2 gap-y-1 px-4 py-2 text-sm">
        <Icon name={rejected ? "alert" : "clock"} className={cx("size-[15px] shrink-0", rejected ? "text-bad" : "text-warn")} />
        <b className={cx("font-bold", rejected ? "text-bad" : "text-warn")}>{rejected ? "학교 인증이 반려됐어요" : "학교 인증 대기 중"}</b>
        <span className="text-muted">· {rejected ? "사유를 확인하고 다시 내 주세요." : "서류를 확인하고 있어요. 보통 하루 안에 끝나요."}</span>
        <Link
          to="/verify"
          className={cx("ml-auto text-[13px] underline underline-offset-2", rejected ? "font-bold text-bad" : "font-medium text-ink")}
        >
          {rejected ? "다시 내기 →" : "자세히"}
        </Link>
      </div>
    </div>
  );
}
