import { useState } from "react";
import { Navigate } from "react-router";
import { useMe } from "@/api/queries";
import type { Me } from "@/api/types";
import { PageStatus } from "@/components/PageStatus";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { AI_ICONS, AuthFrame, InfoAside } from "@/features/auth/AuthFrame";
import { DeleteForm } from "@/features/me/AccountCards";
import { docLabel, formatDateTime, Icon } from "@/features/verify/shared";
import { VerifyForm } from "@/features/verify/VerifyForm";

// 시안 D(C46) · Figma 10a~10d — 학생 인증 (C32~C34). 상태는 Me.verification이 정본이다.
// none = 처음 · rejected = 사유 + 다시 내기 · pending = 승인 대기 · approved = 볼 게 없으니 로드맵으로.
// 승인 전에는 이 화면만 쓴다(C40, C33을 바꿈). 관리자는 학생 인증이 없으니 로드맵으로(C41).
// 승인 전에는 마이페이지에 못 가니 상자 아래에 「탈퇴하기」를 둔다(dj 11-03, FE-14 ②).
// 제목에 학교 이름을 넣지 않는다 — 학교가 늘어나도 그대로 쓰게 (dj 10-27). "사진은 이렇게 다뤄요"는 오른쪽 연보라 칸(시안 D).
export function VerifyPage() {
  const me = useMe();
  if (me.isPending) return <PageStatus kind="loading" />;
  if (!me.data) return null; // RequireAuth가 먼저 막는다
  const v = me.data.verification;
  if (v.status === "approved" || me.data.is_admin) return <Navigate replace to="/roadmap" />;
  return v.status === "pending" ? <Pending me={me.data} /> : <Submit me={me.data} />;
}

const POLICY = (
  <InfoAside
    title="사진은 이렇게 다뤄요"
    items={[
      [AI_ICONS.eye, "얼굴 · 학번 · 생년월일 · 주민등록번호는 자동으로 가려요."],
      [AI_ICONS.trash, "가린 사진은 관리자만 보고, 승인 · 반려하면 바로 지워요."],
      [AI_ICONS.shield, "원본 사진과 사진에서 읽은 글자는 저장하지 않아요."],
    ]}
  />
);
const badge = (tone: string, icon: Parameters<typeof Icon>[0]["name"], text: string) => (
  <span className={`inline-flex h-[30px] items-center gap-1.5 rounded-full px-3.5 text-[13.5px] font-bold ${tone}`}>
    <Icon name={icon} className="size-[15px]" />
    {text}
  </span>
);

function Submit({ me }: { me: Me }) {
  const v = me.verification;
  const rejected = v.status === "rejected";
  return (
    <AuthFrame
      badge={rejected ? badge("bg-bad-soft text-bad", "alert", "반려") : badge("bg-panel text-navy", "shield", "학교 인증")}
      title={rejected ? "서류를 다시 내 주세요" : "다니는 학교를 서류로 확인해요"}
      desc={
        rejected
          ? "사유를 확인하고 새로 찍어서 내면 다시 확인해요. 승인되면 로드맵 · 자격증 · 캘린더를 쓸 수 있어요."
          : "학생증 · 재학증명서 · 합격증 중 하나를 사진으로 내면 사람이 직접 확인해요. 보통 하루 안에 끝나고, 승인되면 로드맵 · 자격증 · 캘린더를 쓸 수 있어요."
      }
      aside={POLICY}
      below={<Withdraw />}
    >
      {rejected && (
        <div className="mb-6 flex gap-3 rounded-2xl bg-bad-soft px-[18px] py-4 text-[#9b2c30]">
          <Icon name="alert" className="mt-0.5 size-5 shrink-0" />
          <div className="flex flex-col gap-0.5 text-[14.5px] leading-[1.6]">
            <b className="font-bold">인증이 반려됐어요</b>
            <span>사유: {v.reject_reason ?? "서류를 확인할 수 없었어요."}</span>
            <span className="text-[13px] opacity-85">{formatDateTime(v.decided_at)} · 올린 사진은 지웠어요.</span>
          </div>
        </div>
      )}
      <VerifyForm schoolName={me.school.name} retry={rejected} policy={false} />
    </AuthFrame>
  );
}

function Pending({ me }: { me: Me }) {
  const v = me.verification;
  const query = useMe();
  // 다시 봤는데도 승인 전이면 그렇다고 알려 준다 — 승인됐으면 me가 바뀌어 VerifyPage가 로드맵으로 보낸다
  const [checked, setChecked] = useState(false);
  const rows: [string, string][] = [
    ["서류", docLabel(v.doc_type)],
    ["학교", me.school.name],
    ["낸 시각", formatDateTime(v.submitted_at)],
  ];
  return (
    <AuthFrame
      badge={badge("bg-warn-soft text-warn", "clock", "승인 대기")}
      title="서류를 확인하고 있어요"
      desc="관리자가 승인하면 메일로 알려 드려요. 보통 하루 안에 끝나요. 승인된 뒤부터 로드맵 · 자격증 · 캘린더를 쓸 수 있어요."
      boxTitle="낸 서류"
      aside={POLICY}
      below={<Withdraw />}
    >
      <dl aria-label="낸 서류" role="list" className="grid grid-cols-[110px_1fr] gap-x-4 gap-y-3 text-[15px]">
        {rows.map(([k, val]) => (
          <div key={k} role="listitem" className="contents">
            <dt className="text-muted">{k}</dt>
            <dd className="font-medium text-ink">{val}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-5 flex items-start gap-2.5 rounded-[14px] bg-bg px-4 py-3.5 text-[13.5px] leading-[1.6] text-sub">
        <Icon name="eyeOff" className="mt-0.5 size-[18px] shrink-0" />
        얼굴 · 학번 · 생년월일을 가린 사진만 관리자가 보고, 확인이 끝나면 바로 지워요.
      </p>
      <div className="mt-5 flex flex-col gap-2">
        <Button variant="secondary" className="w-full" loading={query.isFetching} onClick={() => query.refetch().then(() => setChecked(true))}>
          승인됐는지 다시 보기
        </Button>
        <p role="status" className="min-h-5 text-center text-[13px] text-muted">
          {checked && !query.isFetching ? "방금 다시 확인했어요. 아직 승인 전이에요." : ""}
        </p>
      </div>
    </AuthFrame>
  );
}

// 설정의 탈퇴 카드와 같은 폼(DeleteForm) — 비밀번호 → 한 번 더 확인 → DELETE /me → 소개 화면.
function Withdraw() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <p className="text-[13.5px] text-muted">
        계정을 지우려면{" "}
        <button type="button" onClick={() => setOpen(true)} className="font-medium text-sub underline underline-offset-[3px] hover:text-bad focus-visible:outline-2 focus-visible:outline-accent">
          탈퇴하기
        </button>
      </p>
      <Modal open={open} onClose={() => setOpen(false)} title="탈퇴">
        <div className="flex flex-col gap-4">
          <p className="text-sm leading-[1.5] text-ink">탈퇴하면 계정과 학생 인증 기록이 모두 지워져요. 낸 서류 사진도 함께 지워요.</p>
          <DeleteForm id="verify-delete-pw" />
        </div>
      </Modal>
    </>
  );
}
