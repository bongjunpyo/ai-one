import { useDeferredValue, useId, useState } from "react";
import { ApiError } from "@/api/client";
import { useAdminUsers, useDeleteUser } from "@/api/queries";
import type { AdminUser } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { cx } from "@/lib/cx";
import { svgIcon } from "@/features/certs/CertCardGrid";
import { formatDateTime } from "@/features/verify/shared";

// FE-14 마이페이지 관리자 '회원 탈퇴 처리' 탭 (C41, 시안 a4 · a5 → 시안 D A3(C46)). 탈퇴 처리는 DELETE /me와 같이 전부 지운다(결정 41).
// 실수로 누르지 않게 이메일을 그대로 다시 입력해야 버튼이 눌린다. 관리자 계정은 지울 수 없다(409).

const STATUS: Record<AdminUser["verification_status"], [string, string]> = {
  approved: ["승인", "bg-good-soft text-good"],
  pending: ["대기", "bg-warn-soft text-warn"],
  rejected: ["반려", "bg-bad-soft text-bad"],
  none: ["서류 안 냄", "bg-[#f1f0f5] text-muted"],
};
const I_SEARCH = "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-4-4";
const day = (iso: string) => formatDateTime(iso).replace(/ \d{2}:\d{2}$/, "");

export function MembersTab() {
  const [q, setQ] = useState("");
  const query = useDeferredValue(q.trim());
  const users = useAdminUsers(query);
  const [target, setTarget] = useState<AdminUser | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const searchId = useId();
  const items = users.data ?? [];

  return (
    <section className="fd-box flex flex-col gap-[18px]">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <label htmlFor={searchId} className="sr-only">
          이메일로 찾기
        </label>
        <div className="relative w-full max-w-[360px]">
          <span aria-hidden className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted">
            {svgIcon(I_SEARCH, "size-[18px]")}
          </span>
          <input
            id={searchId}
            type="search"
            value={q}
            maxLength={100}
            onChange={(e) => setQ(e.target.value)}
            placeholder="이메일로 찾기"
            className="h-[52px] w-full rounded-xl border border-line bg-panel pl-11 pr-4 text-[15px] text-ink shadow-soft placeholder:text-faint focus-visible:outline-2 focus-visible:outline-accent"
          />
        </div>
        {users.data && (
          <b className="text-base font-bold text-navy">
            회원 <span className="fd-num">{items.length}</span>명
          </b>
        )}
        <span className="text-[13.5px] text-muted">이름은 학교 인증이 승인된 회원만 보여요</span>
      </div>
      {done && (
        <p role="status" className="rounded-[14px] bg-good-soft px-4 py-3 text-sm font-medium text-good">
          {done}
        </p>
      )}
      {users.isPending ? (
        <p className="text-sm text-muted">불러오는 중이에요</p>
      ) : users.isError ? (
        <p role="alert" className="text-sm text-muted">
          회원 목록을 불러오지 못했어요.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-[14px] border border-line">
          <table className="w-full min-w-[760px] text-left text-[14.5px]">
            <thead className="bg-sky-1 text-[13.5px] text-sub">
              <tr>
                {["이메일", "이름", "학과", "입학년도", "학교 인증", "가입일", "탈퇴 처리"].map((h) => (
                  <th key={h} scope="col" className="border-b border-line px-4 py-[13px] font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-muted">
                    {query ? `'${query}'가 들어간 이메일이 없어요.` : "회원이 없어요."}
                  </td>
                </tr>
              ) : (
                items.map((u) => (
                  <tr key={u.user_id} className="border-t border-[#f0edf5] first:border-t-0">
                    <td className="break-all px-4 py-3.5 text-ink">{u.email}</td>
                    <td className="px-4 py-3.5 text-ink">{u.name ?? "—"}</td>
                    <td className="px-4 py-3.5 text-ink">{u.dept.name}</td>
                    <td className="fd-num px-4 py-3.5 text-ink">{u.entry_year}</td>
                    <td className="px-4 py-3.5">
                      {u.is_admin ? (
                        <span className="fd-chip bg-lav text-navy">관리자</span>
                      ) : (
                        <span className={cx("fd-chip", STATUS[u.verification_status][1])}>{STATUS[u.verification_status][0]}</span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-sub">{day(u.created_at)}</td>
                    <td className="px-4 py-3.5">
                      {u.is_admin ? (
                        <span className="inline-flex h-[34px] items-center">
                          <span className="fd-chip bg-[#f1f0f5] text-muted">탈퇴 불가</span>
                        </span>
                      ) : (
                        <Button
                          variant="danger"
                          size="sm"
                          className="h-[34px]! px-3.5! text-[13px]!"
                          aria-label={`${u.email} 탈퇴시키기`}
                          onClick={() => {
                            setDone(null);
                            setTarget(u);
                          }}
                        >
                          탈퇴시키기
                        </Button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-[13.5px] text-muted">회원이 직접 탈퇴하는 것은 그대로 마이페이지 설정 탭의 '탈퇴'에서 해요.</p>
      {target && (
        <ConfirmDelete
          key={target.user_id}
          user={target}
          onClose={() => setTarget(null)}
          onDone={() => {
            setDone(`${target.email} 회원을 탈퇴 처리했어요.`);
            setTarget(null);
          }}
        />
      )}
    </section>
  );
}

function ConfirmDelete({ user, onClose, onDone }: { user: AdminUser; onClose: () => void; onDone: () => void }) {
  const del = useDeleteUser();
  const [typed, setTyped] = useState("");
  const [error, setError] = useState<string | null>(null);
  const inputId = useId();
  const same = typed.trim().toLowerCase() === user.email.toLowerCase();
  const rows: [string, string][] = [
    ["이메일", user.email],
    ["학과", `${user.dept.name} ${user.entry_year}`],
    ["학교 인증", STATUS[user.verification_status][0]],
  ];

  function submit() {
    if (!same) return;
    setError(null);
    del.mutate(user.user_id, {
      onSuccess: onDone,
      onError: (err) => {
        if (err instanceof ApiError && err.code === "CANNOT_DELETE_ADMIN") setError("관리자 계정은 탈퇴 처리할 수 없어요.");
        else if (err instanceof ApiError && err.code === "NOT_FOUND") setError("이미 탈퇴한 회원이에요. 목록을 새로 불러왔어요.");
        else setError(err instanceof ApiError && err.code === "NETWORK" ? "연결을 확인해 주세요." : err.message);
      },
    });
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={<span className="text-bad">이 회원을 탈퇴시킬까요?</span>}
      width={440}
      footer={
        <div className="flex w-full gap-2">
          <Button variant="secondary" className="flex-1" onClick={onClose}>
            취소
          </Button>
          <Button variant="danger" className="flex-1" disabled={!same} loading={del.isPending} onClick={submit}>
            탈퇴시키기
          </Button>
        </div>
      }
    >
      <div className="flex flex-col gap-4">
        <dl aria-label="탈퇴시킬 회원" role="list" className="fd-inbox grid grid-cols-[90px_1fr] gap-x-4 gap-y-2.5 p-4! text-[14.5px]">
          {rows.map(([k, v]) => (
            <div key={k} role="listitem" className="contents">
              <dt className="text-muted">{k}</dt>
              <dd className="break-all font-medium text-ink">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="text-sm leading-[1.5] text-ink">
          이수 과목 · 일정 · 자격증 입력값과 학생 인증 기록이 모두 지워지고 <b className="text-bad">되돌릴 수 없어요.</b>
        </p>
        <div className="flex flex-col gap-1.5">
          <label htmlFor={inputId} className="text-sm font-bold text-navy">
            확인하려면 이메일을 그대로 입력하세요
          </label>
          <input
            id={inputId}
            data-autofocus
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
            autoComplete="off"
            className="h-[52px] rounded-xl border border-line bg-panel px-[18px] text-[15px] text-ink shadow-soft focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent"
          />
        </div>
        {error && (
          <p role="alert" className="text-sm text-bad">
            {error}
          </p>
        )}
      </div>
    </Modal>
  );
}
