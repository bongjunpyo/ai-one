import { useId, useState } from "react";
import { apiBlob, ApiError } from "@/api/client";
import type { Me, PortfolioBody, PortfolioSection } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { cx } from "@/lib/cx";

// Figma 11a~11c (FE-11) — 마이페이지 제목 줄의 "포트폴리오 PDF 저장" → 이름 · 넣을 내용 → POST /me/portfolio.pdf → 바로 내려받기.
// 이름은 PDF에만 찍고 서버에 저장하지 않는다(명세 display_name). 만드는 동안은 닫지 않는다 — 다 만들면 내려받기가 시작된다.
const SECTIONS: { key: PortfolioSection; label: string; desc: string }[] = [
  { key: "profile", label: "기본 정보", desc: "학교 · 학과 · 입학년도 · 희망 직무" },
  { key: "courses", label: "이수 과목 · 졸업요건", desc: "학기별로 체크한 과목과 학점 · 진행률" },
  { key: "certs", label: "취득 자격증", desc: "내가 적은 자격증 — PDF에 '자기 기재'로 표시" },
  { key: "activities", label: "활동", desc: "대외활동 · 공모전 · 봉사 · 동아리 기록" },
  { key: "roadmap", label: "남은 학기 로드맵", desc: "내 직무 기준으로 남은 학기에 들을 과목" },
];
const NAME_MAX = 40;
const today = () => new Date().toLocaleDateString("sv-SE"); // YYYY-MM-DD (내 시간대)

function download(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.append(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function PortfolioButton({ me }: { me: Me }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="sm" className="h-[46px] px-[22px]" onClick={() => setOpen(true)}>
        <DownloadIcon />
        포트폴리오 PDF 저장
      </Button>
      {open && <PortfolioModal defaultName={me.name ?? ""} onClose={() => setOpen(false)} />}
    </>
  );
}

function PortfolioModal({ defaultName, onClose }: { defaultName: string; onClose: () => void }) {
  const nameId = useId();
  const [name, setName] = useState(defaultName.slice(0, NAME_MAX));
  const [picked, setPicked] = useState<Set<PortfolioSection>>(() => new Set(SECTIONS.map((s) => s.key)));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = (k: PortfolioSection) =>
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(k)) next.delete(k);
      else next.add(k);
      return next;
    });

  async function save() {
    setBusy(true);
    setError(null);
    const body: PortfolioBody = { sections: SECTIONS.map((s) => s.key).filter((k) => picked.has(k)), ...(name.trim() && { display_name: name.trim() }) };
    try {
      const pdf = await apiBlob("/me/portfolio.pdf", { method: "POST", body });
      download(pdf, `AION-포트폴리오-${today()}.pdf`);
      onClose();
    } catch (e) {
      const server = !(e instanceof ApiError) || e.status === 0 || e.status >= 500;
      setError(server ? "지금은 만들 수 없어요. 잠시 후 다시 시도해 주세요." : e.message);
      setBusy(false);
    }
  }

  const none = picked.size === 0;
  return (
    <Modal
      open
      onClose={() => !busy && onClose()}
      title="포트폴리오 PDF 저장"
      footer={
        error ? (
          <>
            <Button variant="secondary" onClick={onClose}>
              닫기
            </Button>
            <Button onClick={save} disabled={none}>
              다시 시도
            </Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={onClose} disabled={busy}>
              취소
            </Button>
            <Button onClick={save} loading={busy} disabled={none}>
              {!busy && <DownloadIcon />}
              {busy ? "만드는 중" : "PDF 저장"}
            </Button>
          </>
        )
      }
    >
      <p className="-mt-3.5 text-[15px] text-muted">지금까지 입력한 내용을 A4 PDF로 정리해요.</p>
      <div className="mt-5 flex flex-col gap-5">
        <div className="relative">
          <span aria-hidden className="absolute right-0 top-0 text-[12px] text-muted">
            {name.length} / {NAME_MAX}
          </span>
          <Field id={nameId} label="PDF에 넣을 이름" hint="PDF에만 들어가고 서버에는 저장하지 않아요.">
            {(p) => (
              <input {...p} className={cx(p.className, "disabled:bg-bg disabled:text-muted")} value={name} maxLength={NAME_MAX} disabled={busy} autoComplete="name" onChange={(e) => setName(e.target.value)} />
            )}
          </Field>
        </div>
        <fieldset disabled={busy} className="flex flex-col gap-1.5">
          <legend className="mb-2 text-sm font-bold text-navy">넣을 내용</legend>
          <div className="flex flex-col gap-2">
            {SECTIONS.map((s) => (
              <label key={s.key} className={cx("flex cursor-pointer items-start gap-3 rounded-[14px] border px-3.5 py-3 has-disabled:cursor-default has-disabled:opacity-50", picked.has(s.key) ? "border-[#d2c8f6] bg-sky-1" : "border-line bg-panel")}>
                <input type="checkbox" checked={picked.has(s.key)} onChange={() => toggle(s.key)} className="mt-0.5 size-[18px] shrink-0 accent-accent" />
                <span className="flex flex-col">
                  <span className="text-[15px] font-medium text-ink">{s.label}</span>
                  <span className="text-[13px] text-muted">{s.desc}</span>
                </span>
              </label>
            ))}
          </div>
          {none && <p className="text-xs text-bad">넣을 내용을 하나 이상 골라 주세요.</p>}
        </fieldset>
        {busy && (
          <p role="status" className="rounded-2xl bg-lav px-4 py-3.5 text-sm text-navy">
            만드는 중이에요 (10초 정도). 끝나면 바로 내려받아져요.
          </p>
        )}
        {error && (
          <p role="alert" className="rounded-2xl bg-bad-soft px-4 py-3.5 text-sm text-[#9b2c30]">
            {error}
          </p>
        )}
      </div>
    </Modal>
  );
}

const DownloadIcon = () => (
  <svg aria-hidden viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 4v11m0 0-4-4m4 4 4-4M5 20h14" />
  </svg>
);
