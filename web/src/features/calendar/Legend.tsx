import { EventChip } from "@/components/EventChip";
import { heatClass } from "@/lib/calendar";
import { cx } from "@/lib/cx";

// Figma 05 범례 — 겹침 0~4 색 · 응시일/마감일 칩 (명세 B3: 응시일 · 마감일은 색 진하기에 넣지 않음).
export function Legend() {
  return (
    <section aria-label="범례" className="flex flex-col gap-2.5 rounded-2xl border border-line bg-panel p-5 sm:p-6">
      <h2 className="text-sm font-bold text-ink">색 진하기 = 그날 겹친 기간 수</h2>
      <ul className="flex flex-wrap items-center gap-2 text-[12px] text-muted">
        {["0", "1", "2", "3", "4+"].map((n, i) => (
          <li key={n} className="flex items-center gap-1.5">
            <span aria-hidden className={cx("size-[22px] rounded border border-line", heatClass(i))} />
            {n}
          </li>
        ))}
      </ul>
      <div className="flex gap-2">
        <EventChip kind="cert">응시일</EventChip>
        <EventChip kind="project">마감일</EventChip>
      </div>
      <p className="text-[12px] text-muted">응시일·마감일은 색 진하기에 넣지 않아요.</p>
    </section>
  );
}
