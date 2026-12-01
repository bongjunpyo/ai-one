import type { DocType } from "@/api/types";

// 서류 인증(Figma 10a~10e)에서 같이 쓰는 것 — 서류 종류 이름 · 날짜 표기 · 아이콘.

export const DOC_TYPES: { value: DocType; label: string }[] = [
  { value: "student_card", label: "학생증" },
  { value: "enrollment_cert", label: "재학증명서" },
  { value: "admission_letter", label: "합격증" },
];
export const docLabel = (t: DocType | null) => DOC_TYPES.find((d) => d.value === t)?.label ?? "-";

/** "2026-10-27T14:20:00+09:00" → "10월 27일 14:20" (보는 사람의 시간대) */
export function formatDateTime(iso: string | null) {
  if (!iso) return "-";
  const d = new Date(iso);
  return `${d.getMonth() + 1}월 ${d.getDate()}일 ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

const PATHS = {
  shield: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9 12l2 2 4-4",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3 2",
  alert: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 8v4 M12 16h.01",
  camera: "M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z M12 10a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
  eyeOff:
    "M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 10 8 10 8a18.5 18.5 0 0 1-2.16 3.19 M6.61 6.61A13.53 13.53 0 0 0 2 12s3 8 10 8a9.74 9.74 0 0 0 5.39-1.61 M14.12 14.12a3 3 0 1 1-4.24-4.24 M2 2l20 20",
  check: "m5 12 5 5 9-10",
} as const;

export function Icon({ name, className = "size-4" }: { name: keyof typeof PATHS; className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d={PATHS[name]} />
    </svg>
  );
}

/** "사진은 이렇게 다뤄요" — C34 (가리기 · 승인·반려 때 삭제 · 원본 저장 안 함) */
export function PhotoPolicy() {
  return (
    <div className="flex flex-col gap-2 rounded-[10px] bg-bg p-4">
      <p className="flex items-center gap-1.5 text-[13px] font-bold text-ink">
        <Icon name="eyeOff" className="size-[15px]" />
        사진은 이렇게 다뤄요
      </p>
      <ul className="flex list-disc flex-col gap-1 pl-5 text-[13px] leading-[1.5] text-muted">
        <li>얼굴 · 학번 · 생년월일 · 주민등록번호는 자동으로 가려요.</li>
        <li>가린 사진은 관리자만 보고, 승인 · 반려하면 바로 지워요.</li>
        <li>원본 사진과 사진에서 읽은 글자는 저장하지 않아요.</li>
      </ul>
    </div>
  );
}
