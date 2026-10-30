# AI:ON — 협업 헌법 (CLAUDE.md)

## 이 문서의 위치

이 파일은 **이 저장소에서 일하는 두 사람과 모든 AI**가 따르는 협업 헌법이다.

- 둘 다 이 파일을 먼저 읽는다. Claude Code는 자동으로 읽는다. **개인 `~/.claude/CLAUDE.md`보다 이 파일이 우선**한다.
- 규칙의 근거가 되는 결정은 번호로 부른다(결정 1~43 · 명세 A1~A7·B1~B10 · 계획 C1~C36). 번호의 원천은 아래 "단일 진실 원천" 표에 있다.
- **AI는 이 파일과 `.github/` · `.claude/` · `.githooks/`를 스스로 고치지 않는다.** 제안은 PR로 하고 승인은 팀장이 한다.

## 프로젝트 개요

- 과제: **AI:ON 2026 경진대회** — 전문대 학생이 학과 → 직무 → 학기별 로드맵 → 자격증 → 캘린더로 학교 생활을 계획하고, 이수 체크·포트폴리오 PDF·학교 공지 챗봇까지 쓰는 웹 서비스. 11-06까지는 명지전문대만.
- 팀 2명: **봉준표(jp, 팀장)** 백엔드·데이터·운영 / **이동제(dj)** 프론트·디자인.
- 마감 고정: **11-06 중간보고서 · 12-11 최종보고서 · 12-18 본선**. 범위와 날짜는 [`docs/plan/`](docs/plan/2026-10-19-implementation-plan.html) §1·§2.
- 스택: FastAPI + SQLAlchemy 2 + PostgreSQL 16 + Alembic(Docker) · 수집 파이프라인 Python · React 19 + Vite + TypeScript + Tailwind 4 · 사이트 Cloudflare Pages(fde.stdrd.store), 백엔드 Pi(docker compose + Cloudflare 터널) · 챗봇 로컬 Gemma(지금은 jp 맥) · FactChat은 연결 검증만.

한 문장 — **판정은 코드가 하고, AI는 돕기만 한다. 판정할 수 있는 것만 판정한다.**

## 우리 팀에서 사고가 날 수 있는 경로

규칙은 이 표에서 역추적해 만들었다. 규칙이 이해되지 않으면 대응하는 위험을 먼저 본다.

| # | 위험 | 막는 규칙 |
|---|------|----------|
| 1 | `force push` · `reset --hard` · main 직접 push — 둘뿐이라 복구해 줄 사람이 없다 | [`.githooks/`](.githooks/)가 **실제로 거부** + [`.claude/settings.json`](.claude/settings.json) + GitHub 브랜치 보호 |
| 2 | **명세와 구현이 어긋남** — 프론트와 백엔드가 서로 다른 응답을 가정 | 계약은 [`docs/api/openapi.yaml`](docs/api/openapi.yaml) 하나. 백엔드는 계약 테스트, 프론트는 타입 생성 diff 검사를 CI에서 (아래 "계약 먼저") |
| 3 | 비밀 값 커밋 — `.env`, 공공데이터포털 키, SMTP 비밀번호, `JWT_SECRET`, FactChat 키 | `.gitignore` + `pre-commit` 훅 + "절대 하지 말 것" §1 |
| 4 | **실제 학생 개인정보**가 테스트·fixture·시연 데이터·로그에 섞임 | 테스트는 가짜 계정(`t1@mjc.ac.kr`), 시연은 `scripts/seed_demo.py`, 로그에 비밀번호·인증번호 금지 (결정 41) |
| 5 | 수집이 선을 넘음 — robots.txt 무시, 로그인 필요한 학교 시스템, 민간 포털 우회 | "수집 원칙" (아래 제품 원칙 §5). 파이프라인 현황 문서 §9가 원천 |
| 6 | **두 사람 중 하나가 막히면 전원이 멈춤** | 리뷰 24시간 · 머지 백업 · 비동기 기록(아래 "작업 흐름") |
| 7 | 브랜치 위에 브랜치를 쌓다가 엉뚱한 곳에 머지됨 — **10-19에 실제로 남** ([`docs/PITFALLS.md`](docs/PITFALLS.md) §1) | main에서만 딴다. 쌓지 않는다. `delete_branch_on_merge` 켬 |
| 8 | 문서끼리 숫자·결정이 어긋남 — 같은 수치가 세 문서에 다르게 | **단일 진실 원천** + errata (아래) |
| 9 | OS가 1 대 1 — macOS(jp) / Windows(dj): 줄바꿈·경로·셸 | [`.gitattributes`](.gitattributes)로 LF 통일 · 실행 환경은 Docker · 셸 스크립트는 LF |
| 10 | 팀원마다 AI 동작이 다름 — 한쪽 AI가 force push를 함 | 이 파일 + `.claude/settings.json`의 deny 목록이 개인 설정보다 우선 |

## 역할 분담

| 사람 | 영역 | 책임 |
|------|------|------|
| **봉준표** (jp, 팀장) | [`server/`](server/) · [`pipeline/`](pipeline/) · [`data/`](data/) · [`tests/`](tests/) · Docker · 배포 | FastAPI·DB 스키마·마이그레이션 · 수집·적재 · 운영 서버(Pi) · **머지** · 보고서 작성 |
| **이동제** (dj) | [`web/`](web/) · Figma | React 화면·API 클라이언트·목·e2e · Cloudflare Pages · 화면 캡처 |
| 둘 다 | [`docs/`](docs/) | 명세·계획·결정 기록. 거버넌스 파일(이 문서·`.github/`·`.claude/`·`.githooks/`)은 팀장 승인 |

| OS | 사람 |
|---|---|
| macOS (Apple Silicon) | 봉준표 |
| Windows | 이동제 |

**자기 영역 밖은 수정하지 않는다.** 프론트가 백엔드 동작을 바꿔야 하면 이슈나 PR 코멘트로 요청하고, 백엔드가 화면을 바꿔야 해도 같다. 예외는 `docs/`와 명세다 — 둘이 같이 쓰되 승인은 양쪽이 한다.

**둘뿐이라 구두로 정한 것은 없는 것으로 친다.** 결정은 번호를 붙여 문서에, 요청은 이슈에, 리뷰 의견은 PR에 남긴다. 상대가 자리에 없어도 다음 날 아침에 이어서 할 수 있어야 한다.

## 계약 먼저

프론트와 백엔드가 병렬로 갈 수 있는 이유는 계약이 코드보다 먼저 고정되기 때문이다.

| 계약 | 사이 | 위치 | 바꾸는 법 |
|------|------|------|-----------|
| HTTP API (경로·요청·응답·오류 코드) | web ↔ server | [`docs/api/openapi.yaml`](docs/api/openapi.yaml) | **명세 PR 먼저** → 양쪽 승인 → 그다음 구현. `tests/api/test_openapi_contract.py`가 명세 밖 경로를 막고, `web` CI가 `npm run gen:api` diff를 검사한다 |
| DB 스키마 | server ↔ pipeline | [`server/db/models.py`](server/db/models.py) + `server/migrations/` | jp 단독. 번호는 순서대로(지금 head 0005) |
| 기준 데이터 | pipeline ↔ server | [`data/`](data/) (정본은 Git, DB는 `pipeline.load` 사본) | jp 단독. 수치는 `_report.json`에 남긴다 |

계약이 바뀌는 작업은 **PR을 셋으로 나눈다** — ① 명세(`openapi.yaml` + `docs/api/index.html`) ② 서버 구현 ③ 프론트 구현. 한 브랜치에 둘이 push하지 않는다. 사람이 읽는 설명은 `docs/api/index.html`에, 기계가 읽는 정의는 `openapi.yaml`에 — **둘이 다르면 yaml이 맞다.**

## 작업 흐름

1. `main`에서 브랜치를 딴다 — `<종류>/<작업ID>-<짧은-설명>` (예 `feat/BE-04-auth`, `feat/FE-06-roadmap`, `docs/api-chat`). 작업 ID는 [계획서](docs/plan/2026-10-19-implementation-plan.html) §5의 것.
2. 작게 자른다. **PR 1개 = 작업 카드 1개 이하.** 리뷰가 30분 안에 끝날 크기.
3. PR을 연다. 제목에 작업 ID. 템플릿을 채운다.
4. **상대가 24시간 안에 리뷰한다.** 명세·`docs/` 변경은 양쪽 승인.
5. CI 초록 + 승인 → **팀장이 squash merge** 한다. 원격 브랜치는 자동으로 지워진다.

> **머지 백업 — 이동제.** 팀장이 24시간 안에 응답하지 못하면 dj가 대신 머지한다. 단 CI가 초록이고, 명세·스키마·거버넌스 파일을 건드리지 않은 PR만. 머지하면 팀장에게 한 줄 남긴다.

**브랜치 수명은 3일이다.** 그보다 오래 살면 자른 게 너무 큰 것이다.
**`main` 하나에 짧은 브랜치를 붙였다 뗀다.** develop·release·장기 영역 브랜치는 만들지 않는다.
**브랜치에서 브랜치를 따지 않는다.** PR의 base는 항상 `main`. 앞 PR이 필요하면 머지를 기다린다 — 10-19에 계획서 PR을 명세 PR 위에 쌓았다가 명세 브랜치에 머지돼 main에 없었다 ([`docs/PITFALLS.md`](docs/PITFALLS.md) §1).
오래 걸리면 `git merge origin/main`으로 따라간다. **rebase는 쓰지 않는다.** 머지는 어차피 squash라 main 히스토리는 깨끗하다.

```bash
git switch main && git pull
git switch -c feat/FE-06-roadmap
# … 작업 · 커밋 …
git push -u origin feat/FE-06-roadmap
gh pr create --fill
```

머지된 뒤 로컬 정리: `git switch main && git pull && git branch -d feat/FE-06-roadmap && git fetch --prune`. `-D`는 쓰지 않는다.

## 절대 하지 말 것

1. **비밀 값 커밋** — `.env`, `DATA_GO_KR_KEY`, SMTP 비밀번호·앱 비밀번호, `JWT_SECRET`, FactChat 키, TUNNEL_TOKEN, Pi SSH 키. `pre-commit` 훅이 파일 이름으로 막지만 값을 코드에 적으면 못 막는다. 한 번 올라가면 히스토리에 남는다 — 키를 폐기하고 다시 받는 수밖에 없다.
2. **실제 학생 개인정보를 저장소에** — 이메일·학번·이름이 든 fixture, 로그 덤프, DB 덤프. 테스트와 시연은 가짜 계정으로.
3. **`main`에 직접 push** — 전부 PR로. `pre-push` 훅이 거부한다.
4. **`git push --force` · `git reset --hard` · `git branch -D`** — 되돌릴 수 없다. 필요하면 팀장에게.
5. **브랜치에서 브랜치 따기 · PR base를 main 아닌 곳으로** — 위험 7.
6. **명세에 없는 엔드포인트·필드를 코드에 먼저** — 계약 테스트가 떨어진다. yaml부터.
7. **생성된 파일을 손으로 고치기** — `web/src/api/schema.d.ts`는 `npm run gen:api`로만. `uv.lock`·`package-lock.json`은 명령으로만.
8. **남의 영역 수정** — 이슈나 PR 코멘트로 요청.
9. **거버넌스 파일을 AI가 자동 수정** — `CLAUDE.md` · `.github/` · `.claude/` · `.githooks/`는 제안만.
10. **운영 서버(Pi)에서 `docker compose down -v`** — `-v`가 볼륨을 지워 사용자 DB가 통째로 날아간다. 로컬 개발 DB는 `pipeline.load`로 다시 만들 수 있지만 사용자 데이터는 못 돌린다. 컨테이너만 내리려면 `-v` 없이.
11. **AI에게 판정을 맡기기** — 졸업 요건·응시 가능·과목↔자격 연결을 LLM(Gemma·FactChat) 답으로 정하지 않는다. AI는 문장 정리·검색·후보 제안까지 (결정 42, 제품 원칙 §1).

## 단일 진실 원천과 errata

같은 사실을 두 문서에 쓰지 않는다. 한 곳에 쓰고 나머지는 **링크로 위임**한다.

| 사실 | 원천 |
|------|------|
| API 경로·요청·응답·오류 코드 | [`docs/api/openapi.yaml`](docs/api/openapi.yaml) (설명은 [`docs/api/index.html`](docs/api/index.html)) |
| DB 표·칼럼 | [`server/db/models.py`](server/db/models.py) + `server/migrations/versions/` |
| 데이터 수치(과목 수·연결 수·회차 수·해석률) | `data/**/_report.json` → 요약은 [`docs/research/2026-10-17-data-pipeline-status.html`](docs/research/2026-10-17-data-pipeline-status.html) |
| 결정 1~19 | [`docs/handoff/index_v2.html`](docs/handoff/index_v2.html) |
| 결정 20~38 | [`docs/design/`](docs/design/) 2/5~5/5 |
| 결정 39~43 | [`docs/research/2026-10-15-data-model-recommend.html`](docs/research/2026-10-15-data-model-recommend.html) §13 |
| 명세 결정 A1~A7 · 기본값 B1~B10 | [`docs/api/index.html`](docs/api/index.html) §3 |
| 계획 결정 C1~C36 · 작업·일정·담당 | [`docs/plan/2026-10-19-implementation-plan.html`](docs/plan/2026-10-19-implementation-plan.html) |
| 화면 | Figma `NSgSXJ0HBRnSfnzeuK6X7Y` (프레임·컴포넌트 번호는 계획서 §9) |
| 개발 환경 명령 | [`docs/dev-setup.md`](docs/dev-setup.md) |
| 배포·운영 명령 | `docs/ops.md` (OPS-02에서 생김) |
| 실제로 난 실수 | [`docs/PITFALLS.md`](docs/PITFALLS.md) |

**문서와 다르게 만들었으면 코드를 우회하지 말고 문서를 먼저 고친다.** 커밋 메시지에 `docs: errata — <무엇이 왜 달라졌는지>`로 남긴다. 데이터 수치가 바뀌면 그 숫자가 나오는 문서를 전부 검색해서 같이 고친다 — 10-19에 계획서의 192·3,715·641이 188·3,707·757과 어긋나 jp가 잡았다.

## 커밋 메시지

```
feat(api): BE-04 /auth — 인증번호·가입·로그인·갱신
feat(web): FE-06 로드맵 — 학과·직무 선택 · 학기 칩
feat(pipeline): DATA-02 명지 공지·학사일정 수집
feat(db): BE-02 0006 — password_hash · user_events
fix(api): 회차 상태를 필기 접수 기준으로 (C19)
docs(api): /chat 추가 — 요청·응답·429
docs: errata — 학과 안내 자격 301종 → 298종 (자유전공 제외)
test(web): calendar.monthGrid 6주 고정
ops: 운영 compose · cloudflared
chore: gitattributes — LF 통일
```

영역은 `api` · `web` · `pipeline` · `db` · `docs` · `ops`. 작업 ID가 있으면 영역 뒤에 붙인다. 전체에 걸치면 영역을 생략한다.

## 검증은 숫자로 남긴다

"될 것 같다"가 아니라 "이렇게 확인했다"를 PR에 적는다.

| 무엇 | 명령 | 지금 기준 |
|------|------|-----------|
| 백엔드 전체 | `docker compose run --rm app pytest -q` | 컨테이너 290 / 호스트 266(`--ignore=tests/db`) 통과 — 떨어뜨린 채 머지하지 않는다 |
| 명세 ↔ 서버 | `pytest tests/api/test_openapi_contract.py` | 명세 밖 경로 0건, `PENDING` 목록이 아직 안 만든 경로와 일치 |
| 명세 ↔ 프론트 | `npm run gen:api && git diff --exit-code src/api/schema.d.ts` | diff 없음 |
| 프론트 | `npm run test && npm run build` | 통과 |
| 통합 | 계획서 §6 INT-1~6 시나리오 | 결과를 이슈에 숫자로(통과/실패, 발견 버그 수) |
| 추천 품질 | `pipeline.review score data/eval/*.xlsx` | 정밀도·재현율 (M4) |

시험·측정 결과는 날짜와 함께 커밋한다(`data/eval/`, `docs/`). 보고서의 표는 거기서 만든다.

## 처음 온 사람 (새 컴퓨터도 같다)

**클론하고 가장 먼저 훅을 켠다.** 이걸 안 하면 아무것도 막히지 않는다.

```bash
sh .githooks/setup.sh
```

그 다음 [`docs/dev-setup.md`](docs/dev-setup.md)대로 Docker를 띄우고, 아래가 되면 준비 끝이다.

```bash
docker compose run --rm app pytest -q        # 290 passed
cd web && npm ci && npm run build            # (web/ 생긴 뒤)
```

Windows에서 "LF will be replaced by CRLF" 경고가 보이면 `git add --renormalize .` 한 번. `.gitattributes`가 LF로 통일한다.

## 제품 원칙 (선긋기)

인수인계 v2 §9와 설계 문서의 원칙이고 **코드와 화면 문구가 이를 어기면 안 된다.**

1. **판정은 코드, AI는 보조.** 졸업 요건·응시 가능 시점·과목↔시험과목 연결은 결정론 규칙과 데이터로. LLM은 문장 정리·검색 답변·후보 제안에만(결정 42 재개정 · C27). AI 서버가 꺼져 있으면 검색 결과만 보여 준다. 키가 없어도 모든 기능이 돌아야 한다.
2. **판정할 수 있는 것만 판정한다.** 자료로 확인 못 하는 요건은 충족으로 표시하지 않고 안내만(`judged: false`, 화면 "(안내만)"). 과목↔자격 연결은 화면에 확인 여부 표시(✓ · 글자)를 두지 않고 "도움이 되는 과목"으로만 보여 준다. 사람 확인 여부는 데이터(`confidence`)에만 남긴다(C36).
3. **공식 서비스가 아니다.** "학교 공식 서비스가 아님"은 소개 · 가입 · 로그인 화면과 포트폴리오 PDF에, 데이터 기준일은 PDF에 쓴다. 로그인 뒤 화면 아래에는 안내 문구를 두지 않는다(C36). 사용자가 입력한 이수·자격은 "자기 기재".
4. **개인정보 최소화.** 학교 이메일·학과·입학년도·이수 과목·일정·자격 입력값만. 가입 때 동의, 탈퇴하면 전부 삭제(결정 41). 성적·적성은 받지 않는다.
5. **수집 원칙.** robots.txt를 지키고, 확인이 안 되는 곳은 자동 크롤링 대신 한 건씩. 로그인이 필요한 학교 시스템과 민간 포털은 수집하지 않고 차단을 우회하지 않는다. 원본 파일은 Git 밖, 변환 결과만 커밋.
6. **학교 섞임 방지.** 모든 조회는 세션의 `school_id`로. 요청 본문의 학교 값은 믿지 않는다. 다른 학교·다른 사용자의 것은 404.
