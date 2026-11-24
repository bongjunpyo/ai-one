import { useState } from "react";
import { usePatchMe } from "@/api/queries";
import type { Me } from "@/api/types";
import { AI_TITLE, AiConsentDialog, ConsentBadge } from "@/features/auth/consents";
import { cx } from "@/lib/cx";
import { Icon } from "@/features/verify/shared";
import { AccountCard, Card, DeleteCard, PasswordCard } from "./AccountCards";
import { ProfileForm } from "./ProfileForm";

// 시안 D(C46) · Figma 08a — 마이페이지 설정 탭 (계획서 FE-05 · C3). 왼쪽: 학업 정보 · 비밀번호 변경 / 오른쪽: 내 계정 · AI 동의 · 탈퇴.
// 관리자(C41)는 탈퇴 카드 대신 안내 — 관리자가 사라지면 승인할 사람이 없다(서버도 관리자 탈퇴 처리는 409).
export function SettingsTab({ me }: { me: Me }) {
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_400px]">
      <div className="flex flex-col gap-6">
        <Card title="학업 정보">
          <ProfileForm me={me} />
        </Card>
        <PasswordCard />
      </div>
      <div className="flex flex-col gap-6">
        <AccountCard me={me} />
        <AiConsentCard on={me.consent_ai} />
        {me.is_admin ? (
          <p className="flex items-start gap-2.5 rounded-[14px] bg-lav px-4 py-3.5 text-[13.5px] leading-[1.6] text-sub">
            <Icon name="alert" className="mt-0.5 size-[18px] shrink-0 text-navy" />
            관리자 계정에는 탈퇴가 없어요. 관리자를 해제한 뒤에 탈퇴할 수 있어요.
          </p>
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
    <section className="fd-box flex items-center gap-3">
      <ConsentBadge required={false} />
      <span className="min-w-0 flex-1 text-base font-bold text-ink">{AI_TITLE}</span>
      <button type="button" onClick={() => setOpen(true)} aria-label={`${AI_TITLE} 보기`} className="shrink-0 text-[13.5px] font-medium text-accent underline underline-offset-[3px] hover:text-navy">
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
          "relative h-[26px] w-[46px] shrink-0 rounded-full transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-60",
          on ? "bg-accent" : "bg-[#d9d5e6]",
        )}
      >
        <span aria-hidden className={cx("absolute top-[3px] size-5 rounded-full bg-white shadow transition-[left]", on ? "left-[23px]" : "left-[3px]")} />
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
