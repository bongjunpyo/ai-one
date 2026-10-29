import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

// INT-3 smoke (계획서 INT-3) — 새 이메일 가입 → 서류 제출 → 로드맵 칩 6개 → 자격증 → 정보처리산업기사 상세 → 캘린더에 추가
// → 창 저장 → 캘린더 칸 색 · 칩 → 마이페이지 → 로그아웃.
// 실제 스택: compose(db · api · mailpit) + `npm run dev` 뒤 `npm run e2e`. 인증번호는 Mailpit API에서 꺼낸다.
// 목 백엔드: `npm run e2e:mock`(playwright.mock.config.ts가 dev:mock을 띄움, 인증번호는 목의 123456).
// 가짜 계정 · 가짜 서류만 쓴다(헌법 — 실제 학생 정보 금지). 목은 새로 고치면 가입한 계정이 사라지므로 가입 뒤에는 화면 안에서만 움직인다.

const MOCK = process.env.E2E_MOCK === "1";
const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8025";
const MOCK_CODE = "123456";
const PASSWORD = "Aion2026!smoke";
const NAME = "테스트학생";

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const md = (s: string) => `${Number(s.slice(5, 7))}월 ${Number(s.slice(8))}일`;

/** Mailpit에서 그 주소로 온 가장 최근 메일의 6자리 숫자 */
async function mailCode(request: APIRequestContext, email: string): Promise<string> {
  for (let i = 0; i < 30; i++) {
    const res = await request.get(`${MAILPIT}/api/v1/search`, { params: { query: `to:"${email}"` } });
    const { messages = [] } = (await res.json()) as { messages?: { ID: string; Snippet?: string }[] };
    if (messages.length) {
      const fromSnippet = messages[0].Snippet?.match(/\b\d{6}\b/)?.[0];
      if (fromSnippet) return fromSnippet;
      const full = (await (await request.get(`${MAILPIT}/api/v1/message/${messages[0].ID}`)).json()) as { Text?: string };
      const fromText = full.Text?.match(/\b\d{6}\b/)?.[0];
      if (fromText) return fromText;
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`Mailpit(${MAILPIT})에 ${email} 인증번호 메일이 없어요`);
}

/** 가짜 재학증명서 사진 — 얼굴 검사가 없는 서류(enrollment_cert)라 글자만 읽히면 된다 */
async function fakeEnrollmentCert(page: Page): Promise<Buffer> {
  const doc = await page.context().newPage();
  await doc.setViewportSize({ width: 900, height: 1200 });
  await doc.setContent(`<!doctype html><meta charset="utf-8">
    <body style="margin:0;padding:80px;background:#fff;font-family:'Malgun Gothic','Apple SD Gothic Neo','Noto Sans KR',sans-serif;color:#111">
      <h1 style="font-size:64px;text-align:center;letter-spacing:12px">재학증명서</h1>
      <p style="font-size:34px;line-height:2.2;margin-top:80px">성명 : ${NAME}<br>학교 : 명지전문대학<br>학과 : 정보통신공학과<br>학년 : 1학년<br>
      위 사람은 본교에 재학 중임을 증명합니다.</p>
      <p style="font-size:30px;text-align:center;margin-top:120px">2026년 10월 28일<br>명지전문대학 총장</p>
    </body>`);
  const png = await doc.screenshot({ type: "png" });
  await doc.close();
  return png;
}

test("smoke — 가입부터 로그아웃까지", async ({ page, request }) => {
  test.setTimeout(180_000);
  const email = `smoke.${Date.now()}@example.com`;
  // 목은 응시일(10-24)과 오늘이 같은 달이면 달 이동을 안 거친다 — 브라우저 날짜를 9월로 고정해 실제 서버처럼 한 달 넘기게
  if (MOCK) await page.clock.setFixedTime(new Date("2026-09-20T10:00:00+09:00"));

  // 1) 가입 (06a · 06b · 06c)
  await page.goto("/signup");
  await expect(page.getByRole("heading", { name: "이메일로 가입" })).toBeVisible();
  await page.getByLabel("이메일", { exact: true }).fill(email);
  await page.getByRole("button", { name: "인증번호 받기" }).click();
  const codeInput = page.getByLabel("인증번호 6자리");
  await expect(codeInput).toBeVisible();
  await codeInput.fill(MOCK ? MOCK_CODE : await mailCode(request, email));
  await expect(page.getByRole("heading", { name: "정보 입력" })).toBeVisible();
  await page.getByLabel("비밀번호", { exact: true }).fill(PASSWORD);
  await page.getByLabel("비밀번호 확인", { exact: true }).fill(PASSWORD);
  const school = page.getByLabel("학교", { exact: true });
  if ((await school.evaluate((el) => el.tagName)) === "SELECT" && (await school.isEnabled())) await school.selectOption({ label: "명지전문대학" });
  await page.getByLabel("학과", { exact: true }).selectOption("mjc-itc");
  await page.getByLabel("입학년도", { exact: true }).selectOption("2026");
  await page.getByRole("checkbox", { name: /개인정보 수집·이용 동의/ }).check();
  await page.getByRole("button", { name: "가입하고 시작하기" }).click();

  // 2) 서류 제출(10a) — 낸 뒤(대기)에는 모든 화면을 쓴다(C33)
  await expect(page).toHaveURL(/\/verify$/);
  // 라디오는 숨겨 두고 라벨을 누르는 모양이라 라벨 글자를 누른다
  await page.locator("label", { hasText: "재학증명서" }).click();
  await expect(page.getByRole("radio", { name: "재학증명서" })).toBeChecked();
  await page.getByLabel("이름", { exact: true }).fill(NAME);
  await page.locator("input[type=file]").setInputFiles({ name: "재학증명서.png", mimeType: "image/png", buffer: await fakeEnrollmentCert(page) });
  await page.getByRole("button", { name: /제출하기/ }).click();
  await expect(page.getByRole("heading", { name: "서류를 확인하고 있어요" })).toBeVisible({ timeout: 60_000 });

  // 3) 로드맵(03a) — 정보통신공학과 2026은 3년제라 학기 칩 6개
  await page.getByRole("link", { name: "로드맵", exact: true }).click();
  await expect(page.getByRole("button", { name: /^\d-\d \d+과목/ })).toHaveCount(6);

  // 4) 자격증(04) → 정보처리산업기사 상세 → 캘린더에 추가
  await page.getByRole("link", { name: "자격증", exact: true }).click();
  await page.getByRole("button", { name: /정보처리산업기사/ }).first().click();
  await expect(page.getByRole("heading", { level: 2, name: "정보처리산업기사" })).toBeVisible();
  await page.getByRole("link", { name: "캘린더에 추가" }).click();

  // 5) 일정 추가 창(09a) — 접수가 남은 회차가 있으면 응시일이 채워지고, 없으면(실제 서버는 날짜에 따라) 직접 넣는다
  const modal = page.getByRole("dialog", { name: "일정 추가" });
  await expect(modal.getByText("정보처리산업기사")).toBeVisible();
  // 회차가 정해질 때까지 기다린다 — 회차가 골라졌거나(응시일 = 시험 시작일) "접수가 …" 안내가 떴거나. 종류(자격증/프로젝트)도 radio라 회차 묶음 안에서만 찾는다
  const settled = modal.getByRole("group", { name: "회차" }).getByRole("radio", { checked: true, name: /^(?!회차 없이)/ }).or(modal.getByText(/접수가 (끝난|남은)|고른 회차는 접수가 끝났어요/));
  await expect(settled.first()).toBeVisible();
  const keyInput = modal.getByLabel("응시일", { exact: true });
  if (!(await keyInput.inputValue())) {
    const d = new Date();
    d.setDate(d.getDate() + 21);
    await keyInput.fill(iso(d));
  }
  const key = await keyInput.inputValue();
  await expect(modal.getByLabel("공부 기간 끝")).toHaveValue(key);
  await modal.getByRole("button", { name: "저장" }).click();
  await expect(modal).toBeHidden();

  // 6) 캘린더(05) — 응시일 칸에 칩, 공부 기간이 덮으니 겹침 1단계
  const title = `${Number(key.slice(0, 4))}년 ${Number(key.slice(5, 7))}월 달력`;
  // 누를 때마다 달 제목이 바뀔 때까지 기다린다 — 안 기다리면 같은 달을 두 번 읽고 한 달 더 넘어간다(jp #70 리뷰)
  for (let i = 0; i < 12; i++) {
    const shown = (await page.getByRole("group", { name: /달력$/ }).getAttribute("aria-label")) ?? "";
    if (shown === title) break;
    const [y, m] = shown.match(/\d+/g)!.map(Number);
    await page.getByRole("button", { name: y * 12 + m < Number(key.slice(0, 4)) * 12 + Number(key.slice(5, 7)) ? "다음 달" : "이전 달" }).click();
    await expect(page.getByRole("group", { name: /달력$/ })).not.toHaveAttribute("aria-label", shown);
  }
  const cell = page.getByRole("group", { name: title }).getByRole("button", { name: new RegExp(`^${md(key)} `) });
  await expect(cell).toHaveAccessibleName(/겹친 기간 1개, 정보처리산업기사 \S+ 응시일/);
  await expect(cell).toHaveClass(/bg-heat-1/);
  await cell.click();
  await expect(page.getByRole("list", { name: "이 날 일정" }).getByText(/^정보처리산업기사/)).toBeVisible();

  // 7) 마이페이지(08a) → 로그아웃
  await page.getByRole("link", { name: "마이페이지" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "마이페이지" })).toBeVisible();
  await expect(page.getByText(email)).toBeVisible();
  await page.getByRole("button", { name: "로그아웃" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("button", { name: "로그인" }).first()).toBeVisible();
});
