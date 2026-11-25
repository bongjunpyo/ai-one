import type { RoadmapCourse } from "@/api/types";

// FE-15 학기 미정 과목 묶음 (C43 · C45). 서버가 준 순서(전공 → 교양[교양필수 → 대면 → 원격 → 교양표 밖] → 일반선택 → 교직, 이름순)를
// 그대로 두고 묶음으로만 나눈다 — 로드맵 「학기 미정 과목」과 이수 체크 「학기 미정」이 같이 쓴다.
// 교양 영역(2025 BUILD · 2026 MADE)은 해마다 체계가 달라 묶음에 쓰지 않는다(C43 ④).
export type CourseGroup = { key: string; label: string; hint?: string; courses: RoadmapCourse[] };

const isLiberal = (c: RoadmapCourse) => c.category === "교양";
const GROUPS: (Omit<CourseGroup, "courses"> & { has: (c: RoadmapCourse) => boolean })[] = [
  { key: "major", label: "전공", has: (c) => c.category === "전공" },
  { key: "required", label: "교양필수", hint: "졸업요건의 지정 교양필수", has: (c) => isLiberal(c) && !!c.liberal?.mandatory },
  { key: "offline", label: "교양 · 대면", has: (c) => isLiberal(c) && !!c.liberal && !c.liberal.mandatory && !c.liberal.remote },
  { key: "remote", label: "교양 · 원격", hint: "온라인으로 듣는 원격강좌", has: (c) => isLiberal(c) && !!c.liberal?.remote && !c.liberal.mandatory },
  { key: "liberal-etc", label: "그 밖의 교양", has: (c) => isLiberal(c) && !c.liberal },
  {
    key: "elective",
    label: "일반선택",
    hint: "통합전공교과 — 졸업학점 인정 구분이 공개 자료에 없어 진행률에는 세지 않아요",
    has: (c) => c.category === "일반선택",
  },
  { key: "teaching", label: "교직", has: (c) => c.category === "교직" },
];

/** 묶음 순서대로, 빈 묶음은 뺀다. 어느 묶음에도 안 드는 과목(구분 없음)은 맨 뒤 「기타」. */
export function groupUnscheduled(courses: RoadmapCourse[]): CourseGroup[] {
  const groups: CourseGroup[] = GROUPS.map(({ has: _has, ...g }) => ({ ...g, courses: [] }));
  const rest: RoadmapCourse[] = [];
  for (const c of courses) {
    const i = GROUPS.findIndex((g) => g.has(c));
    (i < 0 ? rest : groups[i].courses).push(c);
  }
  return [...groups, { key: "etc", label: "기타", courses: rest }].filter((g) => g.courses.length > 0);
}

const fold = (s: string) => s.normalize("NFKC").replace(/\s+/g, "").toLowerCase();
/** 과목명 찾기 — 띄어쓰기 · 대소문자 무시 */
export const nameMatches = (c: RoadmapCourse, q: string) => !q.trim() || fold(c.name).includes(fold(q));

/** 한 학기에만 열리면 「1학기만」 · 「2학기만」, 매 학기거나 모르면 null (명세 offered_semesters) */
export const onlySemester = (c: RoadmapCourse) => (c.offered_semesters?.length === 1 ? `${c.offered_semesters[0]}학기만` : null);

/** 처음에 펼쳐 둘 묶음 — 작은 묶음(교양필수 · 전공 등)만. 큰 교양 묶음은 접어 둔다. */
export const OPEN_UP_TO = 6;
