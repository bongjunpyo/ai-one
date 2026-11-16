import { useState } from "react";
import { Navigate } from "react-router";
import { useMe } from "@/api/queries";
import type { Me } from "@/api/types";
import { PageStatus } from "@/components/PageStatus";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { DeleteForm } from "@/features/me/AccountCards";
import { docLabel, formatDateTime, Icon } from "@/features/verify/shared";
import { VerifyForm } from "@/features/verify/VerifyForm";

// Figma 10a~10d — 학생 인증 (C32~C34). 상태는 Me.verification이 정본이다.
// none = 처음 · rejected = 사유 + 다시 내기 · pending = 승인 대기 · approved = 볼 게 없으니 로드맵으로.
// 승인 전에는 이 화면만 쓴다(C40, C33을 바꿈). 관리자는 학생 인증이 없으니 로드맵으로(C41).
// 제목에 학교 이름을 넣지 않는다 — 학교가 늘어나도 그대로 쓰게 (dj 10-27).
export function VerifyPage() {
  const me = useMe();
  if (me.isPending) return <PageStatus kind="loading" />;
  if (!me.data) return null; // RequireAuth가 먼저 막는다
  const v = me.data.verification;
  if (v.status === "approved" || me.data.is_admin) return <Navigate replace to="/roadmap" />;

  return (
    <section className="mx-auto flex w-full max-w-[480px] flex-col gap-5 px-4 py-10 sm:py-14">
      <div className="flex flex-col gap-5 rounded-2xl border border-line bg-panel p-6 sm:px-10 sm:py-9">
        {v.status === "pending" ? <Pending me={me.data} /> : <Submit me={me.data} />}
      </div>
      <Withdraw />
    </section>
  );
}

// 승인 전에는 마이페이지에 못 가니 탈퇴 길을 여기 둔다(dj 11-03, FE-14 ②). 설정의 탈퇴 카드와 같은 확인 순서.
function Withdraw() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <p className="text-center text-[13px] text-muted">
        계정을 지우려면{" "}
        <button type="button" onClick={() => setOpen(true)} className="font-medium text-sub underline underline-offset-2 hover:text-bad focus-visible:outline-2 focus-visible:outline-accent">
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

function Submit({ me }: { me: Me }) {
  const v = me.verification;
  const rejected = v.status === "rejected";
  return (
    <>
      {rejected ? (
        <div className="flex gap-2.5 rounded-lg bg-bad-soft p-3.5 text-bad">
          <Icon name="alert" className="mt-0.5 size-[15px] shrink-0" />
          <div className="flex flex-col gap-0.5 text-sm leading-[1.5]">
            <b className="font-bold">인증이 반려됐어요</b>
            <span>사유: {v.reject_reason ?? "서류를 확인할 수 없었어요."}</span>
            <span className="text-xs opacity-80">{formatDateTime(v.decided_at)} · 올린 사진은 지웠어요.</span>
          </div>
        </div>
      ) : (
        <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-accent-soft px-2.5 py-1 text-[13px] font-bold text-accent">
          <Icon name="shield" className="size-[15px]" />
          학교 인증
        </span>
      )}
      <div className="flex flex-col gap-1.5">
        <h1 className="text-2xl font-bold leading-[1.5] text-ink">{rejected ? "서류를 다시 내 주세요" : "다니는 학교를 서류로 확인해요"}</h1>
        <p className="text-sm leading-[1.5] text-muted">
          {rejected
            ? "사유를 확인하고 새로 찍어서 내면 다시 확인해요. 승인되면 로드맵 · 자격증 · 캘린더를 쓸 수 있어요."
            : "학생증·재학증명서·합격증 중 하나를 사진으로 내면 사람이 직접 확인해요. 보통 하루 안에 끝나고, 승인되면 로드맵 · 자격증 · 캘린더를 쓸 수 있어요."}
        </p>
      </div>
      <VerifyForm schoolName={me.school.name} retry={rejected} />
    </>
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
    <>
      <div className="flex items-center gap-3">
        <span className="grid size-12 place-items-center rounded-full bg-warn-soft text-warn">
          <Icon name="clock" className="size-6" />
        </span>
        <span className="rounded-full bg-warn-soft px-2.5 py-1 text-[13px] font-bold text-warn">승인 대기</span>
      </div>
      <div className="flex flex-col gap-1.5">
        <h1 className="text-2xl font-bold leading-[1.5] text-ink">서류를 확인하고 있어요</h1>
        <p className="text-sm leading-[1.5] text-muted">관리자가 승인하면 메일로 알려 드려요. 보통 하루 안에 끝나요. 승인된 뒤부터 로드맵 · 자격증 · 캘린더를 쓸 수 있어요.</p>
      </div>
      <dl aria-label="낸 서류" role="list" className="overflow-hidden rounded-lg border border-line text-sm">
        {rows.map(([k, val]) => (
          <div key={k} role="listitem" className="grid grid-cols-[5.5rem_1fr] gap-3 border-b border-line px-3.5 py-2.5 last:border-b-0">
            <dt className="text-muted">{k}</dt>
            <dd className="text-ink">{val}</dd>
          </div>
        ))}
      </dl>
      <p className="flex items-start gap-2 rounded-lg bg-bg p-3.5 text-[13px] leading-[1.5] text-muted">
        <Icon name="eyeOff" className="mt-0.5 size-[15px] shrink-0" />
        얼굴·학번·생년월일을 가린 사진만 관리자가 보고, 확인이 끝나면 바로 지워요.
      </p>
      <div className="flex flex-col gap-2">
        <Button variant="secondary" className="w-full" loading={query.isFetching} onClick={() => query.refetch().then(() => setChecked(true))}>
          승인됐는지 다시 보기
        </Button>
        <p role="status" className="min-h-5 text-center text-[13px] text-muted">
          {checked && !query.isFetching ? "방금 다시 확인했어요. 아직 승인 전이에요." : ""}
        </p>
      </div>
    </>
  );
}
