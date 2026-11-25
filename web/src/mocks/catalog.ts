// 목 서버의 계산. 규칙은 계획서 백엔드 카드(BE-05·06·07·08)와 명세 기본값을 그대로 따른다 —
// 실제 서버가 나오면 같은 요청에 같은 모양이 와야 화면을 고치지 않아도 된다(INT-1부터 실제 API).
import raw from "./data/catalog.json";
import type {
  CertBrief, CertCard, CertDetail, DateRange, DayLoad, Dept, Eligibility, ExamSubject, Job, LinkedCourse, Progress, Roadmap,
  RoadmapCourse, Round, RoundBrief, Term,
} from "@/api/types";
import { gradesOf } from "@/lib/grades";

type BaseCourse = Omit<RoadmapCourse, "job_match" | "my_status" | "helps"> & { year: number | null; semester: number | null };
type RawRound = Omit<Round, "status">;
type RawCert = Omit<CertBrief, "grade"> & {
  grade: string | null; issuer: string | null; issuer_checked: boolean; aliases: string[]; related_depts: string | null;
  ladder_key: string | null; subjects: { written: string[]; practical: string[] }; rounds: RawRound[];
};
type GradRule = {
  years: number; entry_year_from: number; entry_year_to: number | null; major_min: number | null; liberal_min?: number | null; liberal_required_min: number | null;
  min_semesters: number | null; judged: string[]; required_courses: { name: string; credits: number }[]; advisory: { label: string; note: string }[];
  source: string; checked_at: string;
};
type Catalog = {
  school: { school_id: string; name: string; email_domains: string[]; grad_rules: GradRule[] };
  depts: Dept[];
  curricula: Record<string, Record<string, { title: string | null; courses: BaseCourse[] }>>;
  profiles: Record<string, { name: string; ncs_job: string | null; description: string | null }[]>;
  deptCerts: Record<string, { raw_name: string; cert_id: string | null }[]>;
  helps: Record<string, RoadmapCourse["helps"]>;
  certs: Record<string, RawCert>;
  eligibility: Record<string, { summary: string | null; paths: Eligibility["paths"]; definitions: NonNullable<Eligibility["definitions"]>; source_url: string | null; checked_at: string }>;
  /** 교양 교육과정표(학년도별, 학점교류 · 다른 과정 전용은 빌드 때 뺌) — DATA-05 · 06 */
  liberal: Record<string, RawLiberal[]>;
  /** 통합전공교과(학년도별) — C45 */
  openCourses: Record<string, { name: string; credits: number | null; offered_semesters: (1 | 2)[]; dept_ids: string[] | null; same_as: string[] }[]>;
};
type RawLiberal = {
  name: string; program: string; dept_ids: string[] | null; grade: number | null; mandatory: boolean; credits: number | null; semester: 1 | 2 | null;
  offered_semesters: (1 | 2)[]; remote: boolean; note: string | null; theory_hours: number | null; practice_hours: number | null; ncs: boolean;
};
export const catalog = raw as unknown as Catalog;

/** 목 서버의 "오늘". 명세 예시와 같은 날 (정보처리산업기사 2026-3회 실기 접수 중, 필기 접수는 끝남). */
export const MOCK_TODAY = "2026-10-18";

export const jobKey = (s: string) => s.normalize("NFKC").replace(/\s+/g, "");

export const getDept = (deptId: string) => catalog.depts.find((d) => d.dept_id === deptId) ?? null;

export const listDepts = (program?: string) => catalog.depts.filter((d) => !program || d.program === program);

/** 교육과정 연도 (명세 B5): 요청값 → 없으면 내 학과일 때 내 입학년도 → 아니면 최신. 그 연도가 없으면 가장 가까운 이전 연도. */
export function resolveEntryYear(dept: Dept, requested?: number | null, mine?: number | null): number | null {
  const want = requested ?? mine ?? Math.max(...dept.entry_years);
  const lower = dept.entry_years.filter((y) => y <= want);
  return lower.length ? Math.max(...lower) : null;
}

/** 결정 13 — 명지 졸업요건의 지정 교양필수(인성채플 · 성경과삶)는 교과과정표에 없어 학기 미정 교양 과목으로 더한다(jp #71 답 · BE-09 서버와 같게) */
const requiredCourses = (deptId: string): BaseCourse[] =>
  [...new Map(catalog.school.grad_rules.flatMap((r) => r.required_courses).map((c) => [c.name, c])).values()].map((c) => ({
    course_id: `${deptId}-${c.name}`, name: c.name, year: null, semester: null, session: null, credits: c.credits, category: "교양", talent_type: null,
  }));
/** pipeline/ids.py course_slug — NFKC · 끝 로마 숫자 → 아라비아 숫자 · 공백과 기호 빼기 · 소문자 */
const ROMAN: Record<string, number> = { I: 1, V: 5, X: 10 };
const romanToInt = (r: string) => {
  let total = 0, prev = 0;
  for (const ch of [...r.replace(/\s/g, "").toUpperCase()].reverse()) {
    const v = ROMAN[ch];
    total = v < prev ? total - v : total + v;
    prev = Math.max(prev, v);
  }
  return total;
};
export const courseSlug = (name: string) =>
  name.normalize("NFKC").trim().replace(/(?<=[^A-Za-z])([IVX](?:\s*[IVX])*)\s*$/, (_, r: string) => String(romanToInt(r))).replace(/[\s·,\-_/()[\]]/g, "").toLowerCase();

/** pipeline/liberal.py assign — 공통 교양은 재학 중 열린 학년도의 것(늦은 해 값, 학기 미정), 학과 교양은 그 학년 = 이 입학년도인 것(그 학년 · 학기). 같은 이름이 교과과정표에 있으면 넣지 않는다 (C42 · C43) */
function liberalOf(dept: Dept, entryYear: number, base: BaseCourse[]): BaseCourse[] {
  const n = gradesOf(dept, entryYear) || 1;
  const have = new Set(base.map((c) => courseSlug(c.name)));
  const chosen = new Map<string, { inDept: boolean; year: number; c: RawLiberal }>();
  for (const [ys, rows] of Object.entries(catalog.liberal ?? {})) {
    const y = Number(ys);
    for (const c of rows) {
      if (c.program !== dept.program) continue;
      if (c.dept_ids) {
        if (!c.dept_ids.includes(dept.dept_id) || c.grade == null || c.grade > n || y - c.grade + 1 !== entryYear) continue;
      } else if (!(entryYear <= y && y <= entryYear + n - 1)) continue;
      const slug = courseSlug(c.name);
      const prev = chosen.get(slug);
      const inDept = !!c.dept_ids;
      if (!prev || Number(inDept) > Number(prev.inDept) || (inDept === prev.inDept && y > prev.year)) chosen.set(slug, { inDept, year: y, c });
    }
  }
  return [...chosen.entries()]
    .filter(([slug]) => !have.has(slug))
    .map(([slug, { inDept, c }]) => ({
      course_id: `${dept.dept_id}-${slug}`, name: c.name, year: inDept ? c.grade : null, semester: inDept ? c.semester : null, session: null,
      offered_semesters: c.offered_semesters, credits: c.credits, category: "교양", theory_hours: c.theory_hours, practice_hours: c.practice_hours,
      ncs: c.ncs, field_based: false, talent_type: null, liberal: { mandatory: c.mandatory, remote: c.remote, note: c.note },
    }));
}

/** pipeline/liberal.py assign_open — 통합전공교과를 일반 과정 교육과정에 일반선택 · 학기 미정으로 (C45) */
function openCoursesOf(dept: Dept, entryYear: number, base: BaseCourse[]): BaseCourse[] {
  if (dept.program !== "regular") return [];
  const n = gradesOf(dept, entryYear) || 1;
  const have = new Set(base.map((c) => courseSlug(c.name)));
  const chosen = new Map<string, Catalog["openCourses"][string][number]>();
  for (const y of Object.keys(catalog.openCourses ?? {}).sort()) {
    if (entryYear <= Number(y) && Number(y) <= entryYear + n - 1) for (const c of catalog.openCourses[y]) chosen.set(courseSlug(c.name), c);
  }
  return [...chosen.entries()]
    .filter(([slug, c]) => (!c.dept_ids || c.dept_ids.includes(dept.dept_id)) && !have.has(slug) && !c.same_as.some((x) => have.has(courseSlug(x))))
    .map(([slug, c]) => ({
      course_id: `${dept.dept_id}-${slug}`, name: c.name, year: null, semester: null, session: null, offered_semesters: c.offered_semesters,
      credits: c.credits, category: "일반선택", talent_type: null, liberal: null,
    }));
}

const coursesOf = (deptId: string, entryYear: number) => {
  const base = catalog.curricula[deptId]?.[String(entryYear)]?.courses ?? [];
  const dept = getDept(deptId);
  if (!base.length || !dept) return base;
  const withLiberal = [...base, ...liberalOf(dept, entryYear, base)];
  const all = [...withLiberal, ...openCoursesOf(dept, entryYear, withLiberal)];
  // 지정 교양필수(인성채플 · 성경과삶)는 교양표에서 오지만, 없으면 예전처럼 더한다(결정 13)
  const names = new Set(all.map((c) => courseSlug(c.name)));
  return [...all, ...requiredCourses(deptId).filter((c) => !names.has(courseSlug(c.name)))];
};

/** server/services/roadmap.py 정렬 — 전공 → 교양[교양필수 → 대면 → 원격 → 교양표 밖] → 일반선택 → 교직, 같으면 이름순 (C43) */
const CATEGORY_ORDER: Record<string, number> = { 전공: 0, 교양: 1, 일반선택: 2, 교직: 3 };
const liberalGroup = (c: BaseCourse) => (c.category !== "교양" ? 0 : !c.liberal ? 3 : c.liberal.mandatory ? 0 : c.liberal.remote ? 2 : 1);
const byServerOrder = (a: BaseCourse, b: BaseCourse) =>
  (CATEGORY_ORDER[a.category ?? ""] ?? 9) - (CATEGORY_ORDER[b.category ?? ""] ?? 9) || liberalGroup(a) - liberalGroup(b) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);

/** 직무 = 인재양성유형 (A2 · B8). 학점 합 ↓ → 이름. */
export function listJobs(deptId: string, entryYear: number): Job[] {
  const groups = new Map<string, { raw: string; count: number; credits: number }>();
  for (const c of coursesOf(deptId, entryYear)) {
    if (!c.talent_type) continue;
    const k = jobKey(c.talent_type);
    const g = groups.get(k) ?? { raw: c.talent_type, count: 0, credits: 0 };
    g.count += 1;
    g.credits += c.credits ?? 0;
    groups.set(k, g);
  }
  const profile = catalog.profiles[deptId] ?? [];
  return [...groups.entries()]
    .map(([k, g]) => {
      const p = profile.find((t) => jobKey(t.name) === k);
      return { job_key: k, name: p?.name ?? g.raw, ncs_job: p?.ncs_job ?? null, description: p?.description ?? null, course_count: g.count, credits: g.credits };
    })
    .sort((a, b) => b.credits - a.credits || a.name.localeCompare(b.name, "ko"));
}

export function buildRoadmap(dept: Dept, entryYear: number, job: Job | null, myStatus: (courseId: string) => RoadmapCourse["my_status"]): Roadmap {
  const base = coursesOf(dept.dept_id, entryYear);
  const toCourse = (c: BaseCourse): RoadmapCourse => ({
    ...c,
    job_match: !!job && !!c.talent_type && jobKey(c.talent_type) === job.job_key,
    my_status: myStatus(c.course_id),
    helps: catalog.helps[c.course_id] ?? [],
  });
  const years = gradesOf(dept, entryYear); // C31 — 학제가 바뀐 학과의 옛 교육과정은 옛 학년까지
  const terms: Term[] = [];
  for (let y = 1; y <= years; y++)
    for (const s of [1, 2] as const) {
      const courses = base.filter((c) => c.year === y && c.semester === s).map(toCourse);
      terms.push({
        term: `${y}-${s}`, year: y, semester: s, courses,
        credits: courses.reduce((n, c) => n + (c.credits ?? 0), 0),
        job_credits: courses.filter((c) => c.job_match).reduce((n, c) => n + (c.credits ?? 0), 0),
      });
    }
  return {
    dept, entry_year: entryYear, available_entry_years: dept.entry_years, job, terms,
    unscheduled: base.filter((c) => c.year == null || c.semester == null).sort(byServerOrder).map(toCourse),
    data_as_of: { curriculum_title: catalog.curricula[dept.dept_id]?.[String(entryYear)]?.title ?? undefined },
  };
}

// ── 졸업요건 진행률 (FE-10 · 명세 GET /me/progress) ─────────────────

const allCourseIds = new Set(Object.entries(catalog.curricula).flatMap(([deptId, byYear]) => Object.keys(byYear).flatMap((y) => coursesOf(deptId, Number(y)).map((c) => c.course_id))));
export const courseExists = (id: string) => allCourseIds.has(id);

/** 판정 항목(judged)만 items — 체크한(completed) 과목으로 센 값. 나머지는 advisory. 수업연한이 같고 입학년도 구간에 드는 규칙, 없으면 빈 목록. */
export function gradProgress(dept: Dept, entryYear: number, completed: string[]): Progress {
  const rule = catalog.school.grad_rules.find((r) => r.years === dept.years && r.entry_year_from <= entryYear && (r.entry_year_to == null || entryYear <= r.entry_year_to));
  if (!rule) return { rule: {}, items: [], advisory: [] };
  const done = coursesOf(dept.dept_id, entryYear).filter((c) => completed.includes(c.course_id));
  const credits = (list: BaseCourse[]) => list.reduce((n, c) => n + (c.credits ?? 0), 0);
  const names = new Set(rule.required_courses.map((c) => c.name));
  const items: { key: string; label: string; required: number; done: number }[] = [];
  for (const key of rule.judged) {
    if (key === "major_min" && rule.major_min != null)
      items.push({ key, label: "전공 학점", required: rule.major_min, done: credits(done.filter((c) => c.category === "전공")) });
    // C42 — 지정 교양필수 · 공통 교양 · 학과 교양 모두 (server/services/progress.py)
    if (key === "liberal_min" && rule.liberal_min != null)
      items.push({ key, label: "교양 학점", required: rule.liberal_min, done: credits(done.filter((c) => c.category === "교양")) });
    if (key === "liberal_required_min" && rule.liberal_required_min != null)
      items.push({ key, label: `지정 교양필수 (${rule.required_courses.map((c) => c.name).join(" · ")})`, required: rule.liberal_required_min, done: credits(done.filter((c) => names.has(c.name))) });
    if (key === "min_semesters" && rule.min_semesters != null)
      items.push({ key, label: "이수 학기", required: rule.min_semesters, done: new Set(done.filter((c) => c.year != null && c.semester != null).map((c) => `${c.year}-${c.semester}`)).size });
  }
  return {
    rule: { years: rule.years, entry_year_from: rule.entry_year_from, source: rule.source, checked_at: rule.checked_at },
    items: items.map((i) => ({ ...i, ok: i.done >= i.required })),
    advisory: rule.advisory,
  };
}

// ── 회차 ────────────────────────────────────────────────

/** 회차의 접수 창. 필기 접수 + 빈자리 추가접수(jp 결정 10-22: 추가접수도 "접수 중"), 필기가 없으면 실기 접수 (BE-07). */
const regWindows = (r: RawRound): DateRange[] =>
  r.written_reg ? [r.written_reg, r.written_reg_extra].filter((w): w is DateRange => !!w) : r.practical_reg ? [r.practical_reg] : [];

/** 창 안이면 open, 아직 올 창이 있으면 upcoming(정기·추가 사이 포함), 다 지났으면 closed. */
export function roundStatus(r: RawRound, today = MOCK_TODAY): Round["status"] {
  const ws = regWindows(r);
  if (ws.some((w) => w.start <= today && today <= w.end)) return "open";
  return ws.some((w) => today < w.start) ? "upcoming" : "closed";
}

/** 지금 열려 있거나 다음에 열릴 필기 접수 창 — 정기 접수가 끝났으면 추가접수 기간을 보여 준다. */
const currentWrittenReg = (r: RawRound, today: string) =>
  r.written_reg && today > r.written_reg.end && r.written_reg_extra ? r.written_reg_extra : r.written_reg;

const withStatus = (r: RawRound, today: string): Round => ({ ...r, status: roundStatus(r, today) });

/** 다음 회차 (C19): 필기 접수가 남은 가장 이른 회차의 필기. 실기만 있는 종목은 실기. 필기 합격자면 실기 접수도 후보. */
export function nextRound(rounds: RawRound[], writtenPassed: boolean, today = MOCK_TODAY): RoundBrief | null {
  const cands: (RoundBrief & { at: string })[] = [];
  for (const r of rounds) {
    const wEnd = [r.written_reg?.end, r.written_reg_extra?.end].filter(Boolean).sort().at(-1);
    if (r.written_reg && wEnd && wEnd >= today)
      cands.push({ round_id: r.round_id, label: r.label, phase: "written", reg: currentWrittenReg(r, today)!, exam: r.written_exam ?? null, at: r.written_exam?.start ?? r.written_reg.start });
    if (r.practical_reg && r.practical_reg.end >= today && (!r.written_reg || writtenPassed))
      cands.push({ round_id: r.round_id, label: r.label, phase: "practical", reg: r.practical_reg, exam: r.practical_exam ?? null, at: r.practical_exam?.start ?? r.practical_reg.start });
  }
  cands.sort((a, b) => a.at.localeCompare(b.at));
  if (!cands.length) return null;
  const { at: _at, ...brief } = cands[0];
  return brief;
}

export function certRounds(certId: string, opts: { year?: number; upcoming?: boolean }, today = MOCK_TODAY): Round[] {
  const c = catalog.certs[certId];
  if (!c) return [];
  return c.rounds
    .filter((r) => !opts.year || r.impl_year === opts.year)
    .filter((r) => !opts.upcoming || [r.written_reg?.end, r.written_reg_extra?.end, r.practical_reg?.end].some((e) => e && e >= today))
    .map((r) => withStatus(r, today));
}

// ── 자격증 ──────────────────────────────────────────────

export const certBrief = (id: string): CertBrief | null => {
  const c = catalog.certs[id];
  return c ? { cert_id: c.cert_id, name: c.name, grade: c.grade, kind: c.kind, source: c.source } : null;
};

const hasDetail = (c: RawCert) => c.subjects.written.length + c.subjects.practical.length > 0 || c.rounds.length > 0;

export function deptCertCards(dept: Dept, entryYear: number, job: Job | null, writtenPassed: (certId: string) => boolean, today = MOCK_TODAY) {
  const courses = coursesOf(dept.dept_id, entryYear);
  const seen = new Set<string>();
  const items: CertCard[] = [];
  for (const { raw_name, cert_id } of catalog.deptCerts[dept.dept_id] ?? []) {
    const key = `${raw_name}|${cert_id}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const c = cert_id ? catalog.certs[cert_id] : undefined;
    const subjects = new Set<string>();
    let linked = 0;
    let jobLinked = 0;
    if (cert_id)
      for (const course of courses) {
        const hs = (catalog.helps[course.course_id] ?? []).filter((h) => h.cert_id === cert_id);
        if (!hs.length) continue;
        hs.forEach((h) => subjects.add(`${h.phase}:${h.subject_name}`));
        linked += 1;
        if (job && course.talent_type && jobKey(course.talent_type) === job.job_key) jobLinked += 1;
      }
    items.push({
      cert_id, raw_name, name: c?.name ?? raw_name, grade: c?.grade ?? null, kind: c?.kind ?? null, source: c?.source ?? null,
      has_detail: c ? hasDetail(c) : false,
      relevance: { linked_subjects: subjects.size, linked_courses: linked, job_linked_courses: jobLinked },
      next_round: c && cert_id ? nextRound(c.rounds, writtenPassed(cert_id), today) : null,
    });
  }
  const byName = (a: CertCard, b: CertCard) => a.name.localeCompare(b.name, "ko");
  items.sort((a, b) =>
    (job ? b.relevance.job_linked_courses - a.relevance.job_linked_courses : 0) ||
    b.relevance.linked_courses - a.relevance.linked_courses ||
    Number(b.has_detail) - Number(a.has_detail) ||
    byName(a, b),
  );
  return { items, note: dept.has_profile ? null : "학과 소개 페이지가 없어 안내 자격이 없어요" };
}

const GRADE_ORDER = ["기능사", "산업기사", "기사", "기능장", "기술사"];

export function eligibilityFor(c: RawCert): Eligibility {
  const g = c.grade ? catalog.eligibility[c.grade] : undefined;
  return {
    summary: g?.summary ?? "종목별로 다름 — Q-Net 안내 참고",
    paths: g?.paths ?? [],
    definitions: g?.definitions ?? [],
    related_depts_text: c.related_depts,
    judged: false,
    source: g?.source_url ? `${g.source_url} (확인 ${g.checked_at})` : "Q-Net 응시자격별 안내",
  };
}

export function certDetail(certId: string, opts: { dept?: Dept | null; entryYear?: number | null; job?: Job | null; year?: number }, today = MOCK_TODAY): CertDetail | null {
  const c = catalog.certs[certId];
  if (!c) return null;
  const courses = opts.dept && opts.entryYear ? coursesOf(opts.dept.dept_id, opts.entryYear) : [];
  let sid = 0;
  const subject = (phase: string, name: string, ord: number): ExamSubject => ({
    subject_id: ++sid, ord, name,
    linked_courses: courses.flatMap((course): LinkedCourse[] => {
      const h = (catalog.helps[course.course_id] ?? []).find((x) => x.cert_id === certId && x.phase === phase && x.subject_name === name);
      return h
        ? [{ course_id: course.course_id, name: course.name, year: course.year, semester: course.semester, strength: h.strength, confidence: h.confidence,
             job_match: !!opts.job && !!course.talent_type && jobKey(course.talent_type) === opts.job.job_key }]
        : [];
    }),
  });
  const thisYear = Number(today.slice(0, 4));
  const ladder = c.ladder_key
    ? Object.values(catalog.certs)
        .filter((x) => x.ladder_key === c.ladder_key && x.grade)
        .sort((a, b) => GRADE_ORDER.indexOf(a.grade!) - GRADE_ORDER.indexOf(b.grade!))
        .map((x) => ({ grade: x.grade!, cert_id: x.cert_id, name: x.name }))
    : [];
  return {
    cert_id: c.cert_id, name: c.name, grade: c.grade, kind: c.kind, source: c.source, issuer: c.issuer, issuer_checked: c.issuer_checked,
    aliases: c.aliases, ladder, eligibility: eligibilityFor(c),
    subjects: {
      written: c.subjects.written.map((n, i) => subject("written", n, i + 1)),
      practical: c.subjects.practical.map((n, i) => subject("practical", n, i + 1)),
      other: [],
    },
    rounds: c.rounds.filter((r) => (opts.year ? r.impl_year === opts.year : r.impl_year >= thisYear && r.impl_year <= thisYear + 1)).map((r) => withStatus(r, today)),
    data_as_of: { schedule_years: [...new Set(c.rounds.map((r) => r.impl_year))], note: "2027년 일정은 Q-Net 공고 전" },
  };
}

const norm = (s: string) => s.normalize("NFKC").replace(/\s+/g, "").toLowerCase();

/** 이름·별칭 부분 일치, 앞글자 일치 먼저, 최대 20 (BE-07). */
export function searchCerts(q: string): CertBrief[] {
  const n = norm(q);
  if (!n) return [];
  const hits = Object.values(catalog.certs)
    .map((c) => ({ c, names: [c.name, ...c.aliases].map(norm) }))
    .filter(({ names }) => names.some((x) => x.includes(n)))
    .sort((a, b) => Number(b.names.some((x) => x.startsWith(n))) - Number(a.names.some((x) => x.startsWith(n))) || a.c.name.localeCompare(b.c.name, "ko"));
  return hits.slice(0, 20).map(({ c }) => certBrief(c.cert_id)!);
}

// ── 캘린더 (B3) ─────────────────────────────────────────

const addDays = (iso: string, n: number) => {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
};
export const daysBetween = (from: string, to: string) =>
  Math.round((Date.parse(`${to}T00:00:00Z`) - Date.parse(`${from}T00:00:00Z`)) / 86_400_000);

/** load = 그날을 period로 덮는 일정 수, level = min(load, 4), key_dates = 그날이 응시일·마감일인 수. */
export function dayLoads(events: { period: DateRange | null; key_date: string | null }[], from: string, to: string): DayLoad[] {
  const out: DayLoad[] = [];
  for (let d = from; d <= to; d = addDays(d, 1)) {
    const load = events.filter((e) => e.period && e.period.start <= d && d <= e.period.end).length;
    out.push({ date: d, load, level: Math.min(load, 4), key_dates: events.filter((e) => e.key_date === d).length });
  }
  return out;
}
