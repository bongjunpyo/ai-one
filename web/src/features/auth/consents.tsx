import type { ReactNode } from "react";
import { Button } from "@/components/ui/Button";
import { Summary } from "@/components/ui/Chevron";
import { Modal } from "@/components/ui/Modal";
import { cx } from "@/lib/cx";

// 가입(06c)·설정(08a)의 동의 항목과 (보기) 팝업 06d·06e — 이슈 #26.
// [필수] = 결정 41 · 제품 원칙 §4 · C34(이름 · 가린 서류 사진). [선택] = 결정 42 재개정 · C49(12-15, 챗봇 답변은 학교가 제공하는 FactChat) · 명세 POST /auth/signup consent_ai.
// 개인정보 · 약관 주의 문구는 본문이 아니라 「자세히 보기」 안에 둔다(jp 11-13).
// 문구를 바꾸면 Figma 06d·06e도 같이 고친다.

export const PRIVACY_TITLE = "개인정보 수집 · 이용 동의";
export const AI_TITLE = "AI 챗봇 답변 동의";

export function ConsentBadge({ required }: { required: boolean }) {
  return (
    <span
      className={cx(
        "fd-chip shrink-0",
        required ? "bg-accent text-white" : "bg-lav text-navy",
      )}
    >
      {required ? "필수" : "선택"}
    </span>
  );
}

function Rows({ rows, note, more }: { rows: [string, ReactNode][]; note: string; more?: string[] }) {
  return (
    <div className="flex flex-col gap-2.5 text-sm">
      <dl className="flex flex-col gap-2.5">
        {rows.map(([k, v]) => (
          <div key={k} className="rounded-[14px] bg-bg px-4 py-3.5">
            <dt className="mb-1 text-[13.5px] font-bold text-navy">{k}</dt>
            <dd className="text-[14.5px] leading-relaxed text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      {more && (
        <details className="group px-1 pt-1">
          <Summary className="text-[13.5px] font-bold text-navy">자세히 보기</Summary>
          <ul className="mt-2 flex list-disc flex-col gap-1.5 pl-5 text-[13.5px] leading-[1.6] text-sub">
            {more.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </details>
      )}
      <p className="px-1 pt-1 text-[13.5px] text-muted">{note}</p>
    </div>
  );
}

const DialogTitle = ({ required, title }: { required: boolean; title: string }) => (
  <span className="flex items-center gap-2.5">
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
          ["수집 항목", "이메일 · 이름 · 학생 인증 서류 사진 · 학교 · 학과 · 입학년도 · 학년 · 학기 · 이수 과목 · 일정 · 자격 입력값. 성적 · 적성은 받지 않아요."],
          ["목적", "학생 인증 · 로드맵 · 이수 체크 · 캘린더 · 포트폴리오 PDF"],
          ["보관", "서류 사진은 얼굴 · 학번 · 생년월일을 가린 것만 두고 원본은 저장하지 않아요. 가린 서류 사진은 승인 · 반려하면 바로 지워요. 탈퇴하면 전부 삭제해요."],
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
          ["하는 일", "챗봇 질문에 AI가 학교 공지를 찾아 문장으로 답해요."],
          ["처리하는 곳", "학교가 제공하는 외부 AI 서비스(FactChat)"],
          ["보관", "우리 서비스는 질문과 답변을 저장하지 않아요."],
        ]}
        more={[
          "질문, 최근 대화(4개까지), 찾은 공지 내용만 FactChat(마인드로직)을 거쳐 Google의 Gemini 모델로 보내요. 이름 · 이메일 · 학과 같은 계정 정보는 보내지 않아요.",
          "질문의 뜻을 찾는 계산(의미 검색)은 팀이 운영하는 컴퓨터에서 해요.",
          "질문에 이름 · 학번 · 전화번호 같은 개인정보를 쓰지 마세요.",
          "FactChat과 Google이 받은 내용을 다루는 방식은 각 서비스의 약관을 따라요.",
          "AI 서비스가 멈추거나 늦으면 공지 검색 결과만 보여요.",
        ]}
        note="동의하지 않거나 나중에 꺼도 공지 검색 결과는 그대로 보여요. 설정(마이페이지)에서 언제든 끌 수 있어요."
      />
    </Modal>
  );
}
