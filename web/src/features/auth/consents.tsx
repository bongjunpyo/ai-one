import type { ReactNode } from "react";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";
import { cx } from "@/lib/cx";

// 가입(06c)·설정(08a)의 동의 항목과 (보기) 팝업 06d·06e — 이슈 #26.
// [필수] = 결정 41 · 제품 원칙 §4 · C34(이름 · 가린 서류 사진). [선택] = 결정 42 재개정(10-23, 챗봇 답변은 로컬 Gemma) · 명세 POST /auth/signup consent_ai.
// 문구를 바꾸면 Figma 06d·06e도 같이 고친다.

export const PRIVACY_TITLE = "개인정보 수집·이용 동의";
export const AI_TITLE = "AI 챗봇 답변 동의";

export function ConsentBadge({ required }: { required: boolean }) {
  return (
    <span
      className={cx(
        "shrink-0 rounded px-1.5 py-0.5 text-[11px] font-bold",
        required ? "bg-accent-soft text-accent" : "border border-line bg-panel text-muted",
      )}
    >
      {required ? "필수" : "선택"}
    </span>
  );
}

function Rows({ rows, note }: { rows: [string, ReactNode][]; note: string }) {
  return (
    <div className="overflow-hidden rounded-lg border border-line text-sm">
      <dl>
        {rows.map(([k, v]) => (
          <div key={k} className="grid grid-cols-[5.5rem_1fr] gap-3 border-b border-line px-3.5 py-2.5 last:border-b-0">
            <dt className="text-muted">{k}</dt>
            <dd className="text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      <p className="border-t border-line bg-bg px-3.5 py-2.5 text-muted">{note}</p>
    </div>
  );
}

const DialogTitle = ({ required, title }: { required: boolean; title: string }) => (
  <span className="flex items-center gap-2 text-lg">
    <ConsentBadge required={required} />
    {title}
  </span>
);

/** 06d — [필수] 개인정보 수집·이용. "동의하고 닫기"만 있다(동의하지 않으면 가입할 수 없으니까). */
export function PrivacyConsentDialog({ open, onClose, onAgree }: { open: boolean; onClose: () => void; onAgree: () => void }) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={<DialogTitle required title={PRIVACY_TITLE} />}
      footer={
        <Button onClick={onAgree} data-autofocus>
          동의하고 닫기
        </Button>
      }
    >
      <Rows
        rows={[
          ["수집 항목", "이메일 · 이름 · 학생 인증 서류 사진 · 학교 · 학과 · 입학년도 · 학년·학기 · 이수 과목 · 일정 · 자격 입력값. 성적·적성은 받지 않아요."],
          ["목적", "학생 인증 · 로드맵 · 이수 체크 · 캘린더 · 포트폴리오 PDF"],
          ["보관", "서류 사진은 얼굴·학번·생년월일을 가린 것만 두고 원본은 저장하지 않아요. 가린 서류 사진은 승인·반려하면 바로 지워요. 탈퇴하면 전부 삭제해요."],
        ]}
        note="동의하지 않으면 가입할 수 없어요."
      />
    </Modal>
  );
}

/** 06e — [선택] AI 챗봇 답변. 동의하지 않아도 챗봇은 공지 검색 결과를 보여 준다. */
export function AiConsentDialog({ open, onClose, onChoose }: { open: boolean; onClose: () => void; onChoose: (agree: boolean) => void }) {
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={<DialogTitle required={false} title={AI_TITLE} />}
      footer={
        <>
          <Button variant="secondary" onClick={() => onChoose(false)}>
            동의 안 함
          </Button>
          <Button onClick={() => onChoose(true)} data-autofocus>
            동의
          </Button>
        </>
      }
    >
      <Rows
        rows={[
          ["하는 일", "챗봇 질문에 AI(Gemma)가 학교 공지를 찾아 문장으로 답해요."],
          ["처리하는 곳", "팀이 운영하는 컴퓨터 안. 외부 AI 서비스로 보내지 않아요."],
          ["보관", "질문과 답변은 저장하지 않아요."],
        ]}
        note="동의하지 않거나 나중에 꺼도 공지 검색 결과는 그대로 보여요. 설정(마이페이지)에서 언제든 끌 수 있어요."
      />
    </Modal>
  );
}
