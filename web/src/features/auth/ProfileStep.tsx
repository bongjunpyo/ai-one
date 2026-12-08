import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";
import { ApiError } from "@/api/client";
import { useSignup } from "@/api/queries";
import type { Dept, SignupSchool } from "@/api/types";
import { Button } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Select } from "@/components/ui/Select";
import { gradesOf } from "@/lib/grades";
import { isStrongPassword, PW_RULE } from "@/lib/password";
import { AI_TITLE, AiConsentDialog, ConsentBadge, PRIVACY_TITLE, PrivacyConsentDialog } from "./consents";

// Figma 06c. 비밀번호 · 학과 · 입학년도 · 지금 학년·학기(선택) · 동의 → POST /auth/signup.
// 성공하면 useSignup이 me 캐시를 채우고 RedirectIfAuthed가 /roadmap으로 → 서류를 아직 안 냈으니(none) RequireAuth가 /verify로 (C33).
const PROGRAM: Record<Dept["program"], string> = { regular: "일반", advanced: "전공심화", contract: "계약학과" };
const PROGRAM_ORDER: Dept["program"][] = ["regular", "advanced"]; // 계약학과는 10-19에 데이터에서 뺐다

type Fields = Partial<Record<"password" | "confirm" | "school" | "dept" | "entryYear" | "term", string>>;
type Props = { verifyToken: string; schools: SignupSchool[]; onRestart: (notice: string) => void };

export function ProfileStep({ verifyToken, schools, onRestart }: Props) {
  const signup = useSignup();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  // 학교는 가입 때 고르고 나중에 못 바꾼다 (C32). 하나뿐이면(11-06까지 명지) 고정
  const [schoolId, setSchoolId] = useState(schools.length === 1 ? schools[0].school_id : "");
  const [deptId, setDeptId] = useState("");
  const [entryYear, setEntryYear] = useState("");
  const [term, setTerm] = useState(""); // "학년-학기", 빈 값 = 선택 안 함
  const [privacy, setPrivacy] = useState(false);
  const [ai, setAi] = useState(false);
  const [dialog, setDialog] = useState<"privacy" | "ai" | null>(null);
  const [fields, setFields] = useState<Fields>({});
  const [alert, setAlert] = useState<ReactNode>(null);
  const pwRef = useRef<HTMLInputElement>(null);
  useEffect(() => pwRef.current?.focus(), []);

  const school = schools.find((s) => s.school_id === schoolId);
  const depts = useMemo(
    () => PROGRAM_ORDER.flatMap((p) => (school?.departments ?? []).filter((d) => d.program === p)),
    [school],
  );

  function changeSchool(id: string) {
    setSchoolId(id);
    setDeptId("");
    setEntryYear("");
    setTerm("");
  }
  const dept = depts.find((d) => d.dept_id === deptId);
  const years = dept ? [...dept.entry_years].sort((a, b) => b - a) : [];
  // 학년 수는 입학년도 교육과정마다 다르다 (C31) — 입학년도를 고른 뒤에 연다
  const grades = dept && entryYear ? gradesOf(dept, Number(entryYear)) : 0;
  const terms = Array.from({ length: grades * 2 }, (_, i) => `${Math.floor(i / 2) + 1}-${(i % 2) + 1}`);

  /** 학과·입학년도가 바뀌면 그 교육과정에 없는 입학년도 · 학년을 비운다 (서버는 범위 밖 학년을 400으로 거절) */
  function choose(nextDeptId: string, nextYear: string) {
    const d = depts.find((x) => x.dept_id === nextDeptId);
    const y = d && d.entry_years.includes(Number(nextYear)) ? nextYear : "";
    setDeptId(nextDeptId);
    setEntryYear(y);
    if (term && (!d || !y || Number(term.split("-")[0]) > gradesOf(d, Number(y)))) setTerm("");
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const f: Fields = {};
    if (!password) f.password = "비밀번호를 입력해 주세요.";
    else if (!isStrongPassword(password)) f.password = PW_RULE;
    if (!confirm) f.confirm = "비밀번호를 한 번 더 입력해 주세요.";
    else if (confirm !== password) f.confirm = "비밀번호가 서로 달라요.";
    if (!schoolId) f.school = "학교를 골라 주세요.";
    if (!deptId) f.dept = "학과를 골라 주세요.";
    if (!entryYear) f.entryYear = "입학년도를 골라 주세요.";
    setFields(f);
    setAlert(null);
    if (Object.keys(f).length || !privacy) return;
    const [curYear, curSemester] = term ? term.split("-").map(Number) : [null, null];
    signup.mutate(
      {
        verify_token: verifyToken,
        password,
        school_id: schoolId,
        dept_id: deptId,
        entry_year: Number(entryYear),
        cur_year: curYear,
        cur_semester: curSemester as 1 | 2 | null,
        consent_privacy: true,
        consent_ai: ai,
      },
      {
        onError: (err) => {
          if (!(err instanceof ApiError)) return setAlert("잠시 후 다시 시도해 주세요.");
          if (err.code === "VERIFY_TOKEN_INVALID") onRestart("인증 시간이 지났어요. 처음부터 다시 해 주세요.");
          else if (err.code === "WEAK_PASSWORD") setFields({ password: err.message });
          else if (err.code === "INVALID_SCHOOL") setFields({ school: "가입할 수 있는 학교를 다시 골라 주세요." });
          else if (err.code === "INVALID_DEPT") setFields({ dept: err.message });
          else if (err.code === "EMAIL_TAKEN")
            setAlert(
              <>
                이미 가입한 이메일이에요.{" "}
                <Link to="/?login=1" className="font-bold underline underline-offset-2">
                  로그인
                </Link>
              </>,
            );
          else if (err.code === "VALIDATION_FAILED" && err.fields) {
            const s = err.fields;
            setFields({ password: s.password, school: s.school_id, dept: s.dept_id, entryYear: s.entry_year, term: s.cur_year ?? s.cur_semester });
          } else if (err.code === "NETWORK") setAlert("연결을 확인해 주세요.");
          else setAlert(err.message);
        },
      },
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <Field id="signup-password" label="비밀번호" hint={PW_RULE} error={fields.password}>
        {(p) => <input {...p} ref={pwRef} type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
      </Field>
      <Field id="signup-confirm" label="비밀번호 확인" error={fields.confirm}>
        {(p) => <input {...p} type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}
      </Field>
      {schools.length === 1 ? (
        <Field id="signup-school" label="학교" hint="가입한 뒤에는 학교를 바꿀 수 없어요." error={fields.school}>
          {(p) => <input {...p} readOnly value={schools[0].name} />}
        </Field>
      ) : (
        <Select
          label="학교"
          value={schoolId}
          onChange={changeSchool}
          placeholder="학교를 골라 주세요"
          hint="가입한 뒤에는 학교를 바꿀 수 없어요."
          error={fields.school}
          options={schools.map((s) => ({ value: s.school_id, label: s.name }))}
        />
      )}
      <Select
        label="학과"
        value={deptId}
        onChange={(id) => choose(id, entryYear)}
        placeholder={school ? "학과를 골라 주세요" : "학교 먼저"}
        disabled={!school}
        error={fields.dept}
        options={depts.map((d) => ({ value: d.dept_id, label: `${d.name} · ${PROGRAM[d.program]} (${d.years}년제)`, group: PROGRAM[d.program] }))}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label="입학년도"
          value={entryYear}
          onChange={(y) => choose(deptId, y)}
          placeholder={dept ? "입학년도" : "학과 먼저"}
          disabled={!dept}
          error={fields.entryYear}
          options={years.map((y) => ({ value: String(y), label: `${y}학번` }))}
        />
        <Select
          label="지금 학년 · 학기 (선택)"
          value={term}
          onChange={setTerm}
          disabled={!dept || !entryYear}
          error={fields.term}
          options={[{ value: "", label: "선택 안 함" }, ...terms.map((t) => ({ value: t, label: `${t[0]}학년 ${t[2]}학기` }))]}
        />
      </div>

      <fieldset className="flex flex-col gap-2.5">
        <legend className="mb-2 text-sm font-bold text-navy">동의</legend>
        <ConsentRow required title={PRIVACY_TITLE} checked={privacy} onChange={setPrivacy} onView={() => setDialog("privacy")} />
        <ConsentRow required={false} title={AI_TITLE} checked={ai} onChange={setAi} onView={() => setDialog("ai")} />
      </fieldset>

      {alert && (
        <p role="alert" className="rounded-2xl bg-bad-soft px-4 py-3 text-sm text-bad">
          {alert}
        </p>
      )}
      <Button type="submit" loading={signup.isPending} disabled={!privacy} className="w-full">
        가입하고 시작하기
      </Button>

      <PrivacyConsentDialog
        open={dialog === "privacy"}
        onClose={() => setDialog(null)}
        onAgree={() => {
          setPrivacy(true);
          setDialog(null);
        }}
      />
      <AiConsentDialog
        open={dialog === "ai"}
        onClose={() => setDialog(null)}
        onChoose={(agree) => {
          setAi(agree);
          setDialog(null);
        }}
      />
    </form>
  );
}

function ConsentRow({ required, title, checked, onChange, onView }: { required: boolean; title: string; checked: boolean; onChange: (v: boolean) => void; onView: () => void }) {
  return (
    <div className="flex items-center gap-3 rounded-[14px] border border-line bg-panel px-4 py-3.5">
      <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 text-[15px] font-medium text-ink">
        <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-5 shrink-0 accent-accent" />
        <ConsentBadge required={required} />
        <span>{title}</span>
      </label>
      <button type="button" onClick={onView} aria-label={`${title} 보기`} className="shrink-0 text-[13.5px] font-medium text-accent underline underline-offset-[3px] hover:text-navy">
        보기
      </button>
    </div>
  );
}
