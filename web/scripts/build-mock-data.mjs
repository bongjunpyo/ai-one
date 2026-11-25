// 목 서버(MSW)용 데이터를 저장소의 기준 데이터(data/)에서 만든다. 결과: src/mocks/data/catalog.json (생성 파일 — 손으로 고치지 않는다).
//   node scripts/build-mock-data.mjs        (web/ 에서, npm run mock:data)
// 학과 3개만: 정보통신공학과(3년제) · 전기공학과(2년제) · 정보통신공학과 전공심화(1년).
// 계산 규칙(직무 목록·로드맵·자격 카드·회차 상태)은 src/mocks/catalog.ts가 런타임에 한다 — 여기는 원자료만 모은다.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const DATA = path.resolve(WEB, "../data");
const OUT = path.join(WEB, "src/mocks/data/catalog.json");
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), "utf8"));

const DEPTS = [
  { dept_id: "mjc-itc", program: "regular", profile: "A08" },
  { dept_id: "mjc-electrical", program: "regular", profile: "A05" },
  { dept_id: "mjc-adv-itc", program: "advanced", profile: "A08" },
];
const YEARS = [2024, 2025, 2026];

// 학과 안내 자격 문자열 → cert_id. pipeline.certs.resolve_many 결과(2026-10-21)를 옮긴 것 — 사전이 바뀌면 다시 돌려 고친다.
const RESOLVED = {
  A08: {
    "정보처리 산업기사": ["qnet-2290"], "정보통신 산업기사": ["kca-infocomm-industrial"], MCSE: ["vendor-ms-mcse"],
    CCNA: ["vendor-cisco-ccna"], CCNP: ["vendor-cisco-ccnp"], CCIE: ["vendor-cisco-ccie"], ESDP: ["private-esdp"],
    "전자상거래 관리사": ["korcham-ecommerce"], "웹마스터전문가": [], "웹 프로그래머": [], "웹서버관리사(WSMC)": [],
    "네트워크 관리사": ["icqa-network"], "리눅스 마스터": ["kait-linux"], OJCP: ["vendor-oracle-java"],
    "정보처리 기능사": ["qnet-6921"], "PC 정비사": ["icqa-pc"],
  },
  A05: {
    "전기(산업)기사": ["qnet-1150", "qnet-2140"], "전기공사(산업)기사": ["qnet-1160", "qnet-2150"],
    "소방설비(산업)기사": ["qnet-1900", "qnet-1910", "qnet-2900", "qnet-2910"], "전기철도(산업)기사": ["qnet-1741", "qnet-2036"],
    "신재생에너지발전설비(산업)기사": ["qnet-1114", "qnet-2114"], "산업안전(산업)기사": ["qnet-1431", "qnet-2381"],
    "철도신호(산업)기사": ["qnet-1740", "qnet-2160"],
  },
};

const certDict = [...read("dict/certifications_qnet.json"), ...read("dict/certifications.json")];
const certById = Object.fromEntries(certDict.map((c) => [c.cert_id, c]));
const qinfo = read("exam/qnet_info.json");
const manual = read("exam/manual_subjects.json");
const schedule = read("exam/qnet_schedule_2026_by_cert.json");
const eligibility = read("exam/qnet_eligibility.json");
const links = read("links/mjc_course_subject_links.json");

const depts = [];
const curricula = {};
const profiles = {};
const deptCerts = {};
for (const d of DEPTS) {
  const byYear = {};
  const gradesByYear = {}; // C31 — 입학년도별 학년 수 = max(수업연한, 그 교육과정 과목의 최대 학년)
  let name = null;
  let years = null;
  for (const y of YEARS) {
    const f = path.join(DATA, "curricula/mjc", String(y), d.program, `${d.dept_id}.json`);
    if (!fs.existsSync(f)) continue;
    const c = JSON.parse(fs.readFileSync(f, "utf8"));
    name = c.dept_name;
    years = c.years;
    byYear[y] = {
      title: c.source?.title ?? null,
      courses: c.courses.map((x) => ({
        course_id: x.course_id, name: x.name, year: x.year, semester: x.semester, session: x.session ?? null, offered_semesters: x.offered_semesters ?? [],
        credits: x.credits ?? null, category: x.category ?? null, theory_hours: x.theory_hours ?? null,
        practice_hours: x.practice_hours ?? null, ncs: !!x.ncs, field_based: !!x.field_based,
        talent_type: x.talent_type ?? null, description: x.description ?? null,
      })),
    };
    gradesByYear[y] = Math.max(c.years ?? 0, ...c.courses.map((x) => x.year ?? 0)) || 1;
  }
  const prof = read(`depts/mjc/${d.profile}.json`);
  depts.push({
    dept_id: d.dept_id, name, program: d.program, years, has_profile: true, entry_years: Object.keys(byYear).map(Number), years_by_entry_year: gradesByYear,
  });
  curricula[d.dept_id] = byYear;
  profiles[d.dept_id] = prof.talent_types ?? [];
  deptCerts[d.dept_id] = prof.certificates.flatMap((raw) => {
    const ids = RESOLVED[d.profile][raw];
    if (ids === undefined) throw new Error(`RESOLVED에 없는 표기: ${d.profile} ${raw}`);
    return ids.length ? ids.map((id) => ({ raw_name: raw, cert_id: id })) : [{ raw_name: raw, cert_id: null }];
  });
}

// 과목 → 시험과목 연결 (세 학과 과목만)
const courseIds = new Set(Object.values(curricula).flatMap((ys) => Object.values(ys).flatMap((y) => y.courses.map((c) => c.course_id))));
const helps = {};
for (const l of links) {
  if (!courseIds.has(l.course_id)) continue;
  const cert = certById[l.cert_id];
  (helps[l.course_id] ??= []).push({
    cert_id: l.cert_id, cert_name: cert?.name ?? l.cert_id, phase: l.subject.split(":")[0],
    subject_name: l.subject_name, strength: l.strength, confidence: l.confidence,
  });
}

// 회차: 정기·빈자리 추가접수 두 행 → 한 회차 (pipeline.rounds.merge_extra_registration과 같은 규칙)
let roundSeq = 1000;
const mergeRounds = (rows) => {
  const groups = new Map();
  for (const r of rows) {
    const { written_reg, ...rest } = r;
    const k = JSON.stringify(rest, Object.keys(rest).sort());
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(r);
  }
  const out = [];
  for (const rs of groups.values()) {
    const regs = rs.map((r) => r.written_reg).filter(Boolean).sort((a, b) => a[0].localeCompare(b[0]));
    const exam = rs[0].written_exam;
    const pair = rs.length === 2 && regs.length === 2 && exam && regs[0][1] < regs[1][0] && regs[1][1] < exam[0];
    for (const r of pair ? [{ ...rs[0], written_reg: regs[0], written_reg_extra: regs[1] }] : rs.map((r) => ({ ...r, written_reg_extra: null }))) {
      const rng = (v) => (v ? { start: v[0], end: v[1] } : null);
      out.push({
        round_id: ++roundSeq, impl_year: r.impl_year, impl_seq: r.impl_seq, label: r.description,
        written_reg: rng(r.written_reg), written_reg_extra: rng(r.written_reg_extra), written_exam: rng(r.written_exam),
        written_pass: r.written_pass ?? null, practical_reg: rng(r.practical_reg), practical_exam: rng(r.practical_exam),
        practical_pass: r.practical_pass ?? null,
      });
    }
  }
  return out.sort((a, b) => (a.written_exam?.start ?? a.practical_exam?.start ?? "").localeCompare(b.written_exam?.start ?? b.practical_exam?.start ?? ""));
};

// 자격 상세 원자료 (세 학과 안내 자격 + 연결에 나오는 자격 + 사다리 예시)
const LADDERS = { "qnet-6921": "정보처리", "qnet-2290": "정보처리", "qnet-1320": "정보처리" };
const certIds = new Set([...Object.values(deptCerts).flat().map((x) => x.cert_id).filter(Boolean), ...Object.values(helps).flat().map((h) => h.cert_id), ...Object.keys(LADDERS)]);
const certs = {};
for (const id of [...certIds].sort()) {
  const c = certById[id];
  if (!c) continue;
  const q = qinfo[id];
  const m = manual[id];
  certs[id] = {
    cert_id: id, name: c.name, grade: c.grade ?? null, kind: c.kind, source: c.source,
    issuer: c.issuer ?? null, issuer_checked: c.issuer_checked ?? c.source?.startsWith("qnet") ?? false, aliases: c.aliases ?? [],
    related_depts: q?.related_depts ?? null, ladder_key: LADDERS[id] ?? null,
    subjects: {
      written: q?.subjects?.written ?? m?.written?.map((s) => s.name) ?? [],
      practical: q?.subjects?.practical ?? m?.practical?.map((s) => s.name) ?? [],
    },
    rounds: schedule[id] ? mergeRounds(schedule[id]) : [],
  };
}

// 교양 교육과정표(DATA-05 · 06) · 통합전공교과(C45) — 교육과정마다 넣는 계산은 catalog.ts가 pipeline/liberal.py assign · assign_open과 같게 한다.
// 학점교류 · 다른 과정 전용(excluded)은 어차피 넣지 않으니 빼고, 학과 교양은 목의 세 학과 것만 남긴다.
const mockDeptIds = new Set(DEPTS.map((d) => d.dept_id));
const liberalRaw = read("liberal/mjc.json");
const liberal = Object.fromEntries(Object.entries(liberalRaw.years).map(([y, rows]) => [y, rows
  .filter((c) => !c.exchange && !c.excluded && (!c.dept_ids || c.dept_ids.some((id) => mockDeptIds.has(id))))
  .map((c) => ({
    name: c.name, program: c.program, dept_ids: c.dept_ids, grade: c.grade, mandatory: c.kind === "교양필수", credits: c.credits ?? null,
    semester: c.semester ?? null, offered_semesters: c.offered_semesters ?? [], remote: !!c.remote, note: c.note ?? null,
    theory_hours: c.theory_hours ?? null, practice_hours: c.practice_hours ?? null, ncs: !!c.ncs,
  }))]));
const openCourses = Object.fromEntries(Object.entries(read("dict/mjc_open_courses.json").years).map(([y, rows]) => [y, rows.map((c) => ({
  name: c.name, credits: c.credits ?? null, offered_semesters: c.offered_semesters ?? [], dept_ids: c.dept_ids ?? null, same_as: c.same_as ?? [],
}))]));

const grades = Object.fromEntries(Object.entries(eligibility.grades).map(([g, e]) => [g, {
  summary: e.summary ?? e.text ?? null, paths: e.paths ?? [], definitions: e.definitions ?? [],
  source_url: e.source?.url ?? null, checked_at: eligibility.checked_at,
}]));

const out = {
  _note: "생성 파일 — web/scripts/build-mock-data.mjs. 손으로 고치지 않는다.",
  // 졸업요건(FE-10 진행률) — 판정 항목 · 지정 교양필수 · 안내 항목을 그대로
  school: { school_id: "mjc", name: "명지전문대학", email_domains: ["mjc.ac.kr"], grad_rules: read("schools/mjc.json").grad_rules },
  depts, curricula, profiles, deptCerts, helps, certs, eligibility: grades, liberal, openCourses,
};
fs.mkdirSync(path.dirname(OUT), { recursive: true });
fs.writeFileSync(OUT, JSON.stringify(out, null, 1) + "\n");
console.log(`depts ${depts.length} · courses ${courseIds.size} · liberal ${Object.values(liberal).flat().length} · open ${Object.values(openCourses).flat().length} · helps ${Object.values(helps).flat().length} · certs ${Object.keys(certs).length} · rounds ${Object.values(certs).reduce((n, c) => n + c.rounds.length, 0)} → ${path.relative(WEB, OUT)}`);
