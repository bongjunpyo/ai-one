import { useDeferredValue, useId, useState } from "react";
import { ApiError } from "@/api/client";
import { useAdminUsers, useDeleteUser } from "@/api/queries";
import type { AdminUser } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { cx } from "@/lib/cx";
import { formatDateTime } from "@/features/verify/shared";

// FE-14 마이페이지 관리자 '회원 탈퇴 처리' 탭 (C41, 시안 a4 · a5). 탈퇴 처리는 DELETE /me와 같이 전부 지운다(결정 41).
// 실수로 누르지 않게 이메일을 그대로 다시 입력해야 버튼이 눌린다. 관리자 계정은 지울 수 없다(409).

const STATUS: Record<AdminUser["verification_status"], [string, string]> = {
  approved: ["승인", "bg-good-soft text-good"],
  pending: ["대기", "bg-warn-soft text-warn"],
  rejected: ["반려", "bg-bad-soft text-bad"],
  none: ["서류 안 냄", "bg-bg text-muted ring-1 ring-line"],
};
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
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <label htmlFor={searchId} className="sr-only">
          이메일로 찾기
        </label>
        <input
          id={searchId}
          type="search"
          value={q}
          maxLength={100}
          onChange={(e) => setQ(e.target.value)}
          placeholder="이메일로 찾기"
          className="h-11 w-full max-w-[360px] rounded-lg border border-line bg-panel px-3.5 text-[15px] text-ink placeholder:text-muted focus-visible:outline-2 focus-visible:outline-accent"
        />
        <span className="text-sm text-muted">{users.data ? `회원 ${items.length}명` : ""}</span>
        <span className="ml-auto text-[13px] text-muted">이름은 학교 인증이 승인된 회원만 보여요</span>
      </div>
      {done && (
        <p role="status" className="rounded-lg bg-good-soft px-3.5 py-2.5 text-sm font-medium text-good">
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
        <div className="overflow-x-auto rounded-2xl border border-line bg-panel">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead className="bg-bg text-[13px] text-muted">
              <tr>
                {["이메일", "이름", "학과", "입학년도", "학교 인증", "가입일"].map((h) => (
                  <th key={h} scope="col" className="px-4 py-2.5 font-medium">
                    {h}
                  </th>
                ))}
                <th scope="col" className="px-4 py-2.5">
                  <span className="sr-only">탈퇴 처리</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-muted">
                    {query ? `'${query}'가 들어간 이메일이 없어요.` : "회원이 없어요."}
                  </td>
                </tr>
              ) : (
                items.map((u) => (
                  <tr key={u.user_id} className="border-t border-line">
                    <td className="break-all px-4 py-3 text-ink">{u.email}</td>
                    <td className="px-4 py-3 text-ink">{u.name ?? "—"}</td>
                    <td className="px-4 py-3 text-ink">{u.dept.name}</td>
                    <td className="px-4 py-3 tabular-nums text-muted">{u.entry_year}</td>
                    <td className="px-4 py-3">
                      {u.is_admin ? (
                        <span className="rounded bg-ink px-1.5 py-0.5 text-[12px] font-bold text-white">관리자</span>
                      ) : (
                        <span className={cx("rounded px-1.5 py-0.5 text-[12px] font-bold", STATUS[u.verification_status][1])}>{STATUS[u.verification_status][0]}</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-muted">{day(u.created_at)}</td>
                    <td className="px-4 py-3 text-right">
                      {u.is_admin ? (
                        <span className="text-[12px] text-muted">탈퇴 불가</span>
                      ) : (
                        <Button
                          variant="secondary"
                          size="sm"
                          className="border-bad/50! text-bad!"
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
      <p className="text-[13px] text-muted">회원이 직접 탈퇴하는 것은 그대로 마이페이지 설정 탭의 '탈퇴'에서 해요.</p>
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
    </div>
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
        <dl aria-label="탈퇴시킬 회원" role="list" className="overflow-hidden rounded-lg border border-line text-sm">
          {rows.map(([k, v]) => (
            <div key={k} role="listitem" className="grid grid-cols-[6rem_1fr] gap-3 border-b border-line px-3.5 py-2.5 last:border-b-0">
              <dt className="text-muted">{k}</dt>
              <dd className="break-all text-ink">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="text-sm leading-[1.5] text-ink">
          이수 과목 · 일정 · 자격증 입력값과 학생 인증 기록이 모두 지워지고 <b className="text-bad">되돌릴 수 없어요.</b>
        </p>
        <div className="flex flex-col gap-1.5">
          <label htmlFor={inputId} className="text-sm font-bold text-ink">
            확인하려면 이메일을 그대로 입력하세요
          </label>
          <input
            id={inputId}
            data-autofocus
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
            autoComplete="off"
            className="h-11 rounded-lg border border-line bg-panel px-3.5 text-[15px] text-ink focus-visible:outline-2 focus-visible:outline-accent"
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
