import { useState } from "react";
import { usePatchMe } from "@/api/queries";
import type { Me } from "@/api/types";
import { AI_TITLE, AiConsentDialog, ConsentBadge } from "@/features/auth/consents";
import { cx } from "@/lib/cx";
import { AccountCard, Card, DeleteCard, PasswordCard } from "./AccountCards";
import { ProfileForm } from "./ProfileForm";

// Figma 08a — 마이페이지 설정 탭 (계획서 FE-05 · C3). 왼쪽: 학업 정보 · AI 동의 / 오른쪽: 내 계정 · 비밀번호 변경 · 탈퇴.
// 관리자(C41)는 탈퇴 카드 대신 안내 — 관리자가 사라지면 승인할 사람이 없다(서버도 관리자 탈퇴 처리는 409).
export function SettingsTab({ me }: { me: Me }) {
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_360px]">
      <div className="flex flex-col gap-6">
        <Card title="학업 정보">
          <ProfileForm me={me} />
        </Card>
        <AiConsentCard on={me.consent_ai} />
      </div>
      <div className="flex flex-col gap-6">
        <AccountCard me={me} />
        <PasswordCard />
        {me.is_admin ? (
          <p className="rounded-2xl border border-line bg-panel px-6 py-4 text-[13px] leading-[1.6] text-muted">관리자 계정에는 탈퇴가 없어요. 관리자를 해제한 뒤에 탈퇴할 수 있어요.</p>
        ) : (
          <DeleteCard />
        )}
      </div>
    </div>
  );
}

/** 이슈 #26 — 토글 옆 (보기) → 가입과 같은 [선택] 팝업. 토글하면 바로 저장한다 */
function AiConsentCard({ on }: { on: boolean }) {
  const patch = usePatchMe();
  const [open, setOpen] = useState(false);
  const save = (v: boolean) => v !== on && patch.mutate({ consent_ai: v });
  return (
    <section className="flex items-center gap-3 rounded-2xl border border-line bg-panel px-6 py-5">
      <ConsentBadge required={false} />
      <span className="min-w-0 flex-1 text-[15px] font-bold text-ink">{AI_TITLE}</span>
      <button type="button" onClick={() => setOpen(true)} aria-label={`${AI_TITLE} 보기`} className="shrink-0 text-[13px] text-muted underline underline-offset-2 hover:text-ink">
        보기
      </button>
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-label={AI_TITLE}
        disabled={patch.isPending}
        onClick={() => save(!on)}
        className={cx(
          "relative h-6 w-11 shrink-0 rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-60",
          on ? "bg-accent" : "bg-line",
        )}
      >
        <span aria-hidden className={cx("absolute top-0.5 size-5 rounded-full bg-white shadow transition-[left]", on ? "left-[22px]" : "left-0.5")} />
      </button>
      <AiConsentDialog
        open={open}
        onClose={() => setOpen(false)}
        onChoose={(agree) => {
          setOpen(false);
          save(agree);
        }}
      />
    </section>
  );
}
