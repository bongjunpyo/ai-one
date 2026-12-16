# Fde — 개발자용 구조 지도

README에서 옮겨 온 개발자용 상세다(2026-12-16). 서비스 소개는 [`README.md`](../README.md).

> 사실의 정본은 링크한 곳에 있다 — 경로·필드는 [`openapi.yaml`](api/openapi.yaml), 표·칼럼은 [`server/db/models.py`](../server/db/models.py), 데이터 수치는 `data/**/_report.json` → [데이터 현황](research/2026-10-17-data-pipeline-status.html), 결정 번호는 [계획서](plan/2026-10-19-implementation-plan.html). 이 문서와 다르면 정본이 맞다.

- 협업 규칙: [`CLAUDE.md`](../CLAUDE.md) — 클론 후 `sh .githooks/setup.sh`
- 개발 환경: [`dev-setup.md`](dev-setup.md)
- 문서 목차: [`index.html`](index.html)

## 언어 · 프레임워크

| 영역 | 언어 | 프레임워크 · 라이브러리 | 위치 |
|---|---|---|---|
| 백엔드 API | Python 3.14 | FastAPI · SQLAlchemy 2 · Alembic · psycopg 3 · PyJWT · argon2-cffi | [`server/`](../server/) |
| 데이터 파이프라인 | Python 3.14 | pdfplumber(교과과정표 PDF) · openpyxl(교육부 XLSX) · defusedxml · numpy | [`pipeline/`](../pipeline/) |
| 학생 인증 OCR | Python 3.14 | RapidOCR(PP-OCRv5 한국어) + onnxruntime · OpenCV(YuNet 얼굴 검출) | [`server/services/doc_ocr.py`](../server/services/doc_ocr.py) |
| 챗봇 AI | — | 답변 FactChat `gemini-3.5-flash-lite`(OpenAI 호환, C49) · 임베딩 맥 Ollama `bge-m3`(1024차원, C48) | [`server/services/chat.py`](../server/services/chat.py) · [`embed.py`](../server/services/embed.py) |
| DB | SQL | PostgreSQL 16 + pgvector · pg_trgm | `docker-compose*.yml` |
| 프론트엔드 | TypeScript | React 19 · Vite · Tailwind CSS 4 · React Router 7 · TanStack Query 5 · date-fns | [`web/`](../web/) |
| 명세 → 타입 | YAML | OpenAPI 3.1 → `openapi-typescript`(`npm run gen:api`) · MSW 목 | [`api/`](api/) |
| 테스트 | — | pytest · Vitest · Testing Library · Playwright | `tests/` · `web/` |
| 실행 · 배포 | — | Docker Compose · uv · Raspberry Pi 4 · Cloudflare Tunnel · Cloudflare Pages(fde.stdrd.store) · Mailpit(개발 메일) | `docker-compose*.yml` |
| CI | — | GitHub Actions — 프론트(`web.yml`)만, 백엔드는 아직(OPS-01) | [`.github/workflows/`](../.github/workflows/) |

판정(졸업 요건 · 응시 가능 · 과목↔시험과목 연결)은 코드와 데이터로 하고, 판정에는 LLM을 쓰지 않는다. 챗봇(답변 FactChat, C49)은 AI가 돕는 기능이고, AI가 꺼져 있어도 나머지 기능은 모두 돈다 ([`CLAUDE.md`](../CLAUDE.md) 제품 원칙 §1).

## API — CRUD

모든 경로는 `/api/v1` 아래. 인증은 httpOnly 쿠키(access 15분 · refresh 회전). 학교 자료(학과 · 로드맵 · 학과 안내 자격 · 공지)는 세션의 `school_id`로만 조회하고, 다른 학교 · 다른 사용자의 것은 404. 자격증 검색 · 상세 · 회차는 학교와 무관한 공통 자료라 로그인 없이도 된다(C24).

| 리소스 | 표 | Create | Read | Update | Delete | 접근 |
|---|---|---|---|---|---|---|
| 내 계정 | `users` | `POST /auth/signup` | `GET /me` | `PATCH /me` · `PUT /me/password` · `POST /auth/password/reset` | `DELETE /me` — 탈퇴, 내 데이터 전부 삭제 | 로그인 |
| 로그인 세션 | `email_verifications` · `auth_refresh_tokens` | `POST /auth/email/code` · `POST /auth/email/verify` · `POST /auth/login` | — | `POST /auth/refresh` (회전) | `POST /auth/logout` | 공개 |
| 학생 인증 | `student_verifications` | `POST /me/verification` (서류 사진 → OCR · 가림) | `GET /me/verification` · `GET /admin/verifications` · `GET /admin/verifications/{id}/image` | `POST /admin/verifications/{id}/approve` · `…/reject` | 결정하면 사진 자동 삭제 | 로그인 · 관리자 |
| 학과 · 직무 · 로드맵 | `departments` · `curricula` · `courses` · `dept_profiles` | — | `GET /depts` · `GET /depts/{id}/jobs` · `GET /depts/{id}/roadmap` | — | — | 로그인 |
| 자격증 · 회차 | `certifications` · `exam_subjects` · `exam_rounds` · `grade_eligibility` · `cert_aliases` · `dept_profile_certs` · `course_exam_subject_links` | — | `GET /depts/{id}/certs` · `GET /certs?q=` · `GET /certs/{id}` · `GET /certs/{id}/rounds` | — | — | 학과 카드는 로그인, 나머지 공개 |
| 캘린더 일정 | `user_events` | `POST /me/events` | `GET /me/events` | `PATCH /me/events/{id}` | `DELETE /me/events/{id}` | 로그인 |
| 이수 과목 | `user_courses` | `PUT /me/courses` (통째 교체) | `GET /me/courses` | `PUT /me/courses` | `PUT /me/courses` (빈 배열) | 로그인 |
| 내 자격증 | `user_certs` | `PUT /me/certs/{id}` (없으면 만듦) | `GET /me/certs` | `PUT /me/certs/{id}` | `DELETE /me/certs/{id}` | 로그인 |
| 학교 공지 챗봇 | `school_notices` · `school_notice_chunks` (읽기만) | `POST /chat` (질문 · 최근 대화 4개 → 답 · 출처, 저장 안 함) | — | — | — | 로그인 |
| 계산 결과 | (여러 표를 읽기만) | — | `GET /me/progress` | — | — | 로그인 |
| 포트폴리오 | `portfolio_exports` | `POST /me/portfolio.pdf` (파일은 보관 안 함, 스냅샷만) | — | — | — | 로그인 |
| 서버 상태 | — | — | `GET /health` | — | — | 공개 |

**명세에만 있고 아직 안 만든 것** — 대외활동(`/me/activities` 조회 · 추가 · 수정 · 삭제 · AI 초안 · AI 다듬기), `GET /me/recommendations`, `GET /me/todo`. 정본은 [`tests/api/test_openapi_contract.py`](../tests/api/test_openapi_contract.py)의 `PENDING`.

기준 데이터(학과 · 자격증 · 회차 · 공지)는 API로 쓰지 않는다 — 파이프라인만 쓴다. 요청 · 응답 · 오류 코드는 [`api/index.html`](api/index.html).

## 데이터 아키텍처

세 층이다. **원본**은 Git 밖(`data/raw/`), **정본**은 Git의 JSON(`data/`), **DB는 사본**이다. DB를 지워도 `pipeline.load`로 다시 만든다. 사용자 데이터만 DB가 정본이다.

| 층 | 무엇 | 누가 씀 | 다시 만들 수 있나 |
|---|---|---|---|
| 원본 | 교과과정표 PDF · 학과 소개 HTML · Q-Net 응답 · NCS CSV · 교육부 XLSX · 공지 · 학사일정 페이지 | `pipeline.run` 수집 단계 | 다시 받는다 |
| 정본 | `data/curricula` · `depts` · `exam` · `dict` · `links` · `schools` · `descriptions` · `notices` (JSON) | `pipeline.run` 변환 단계 · 사람(사전 · 검토표) | Git 이력 |
| 기준 데이터 표 | 학교 · 학과 · 교육과정 · 과목 · 자격증 · 시험과목 · 회차 · 응시 요건 · 연결 · 공지 · 학사일정 · 공지 조각 벡터 | `pipeline.load` (자연키 upsert, 멱등) · `pipeline.notice_embed`(벡터) | `pipeline.load` 한 번 |
| 사용자 데이터 표 | 계정 · 세션 · 학생 인증 · 일정 · 이수 과목 · 내 자격증 · 활동 · 포트폴리오 기록 | API만 | **못 한다** — 운영에서 `docker compose down -v` 금지 |

파이프라인은 사용자 표에 쓰지 않는다. 사용자가 고른 학과는 파일에서 사라져도 지우지 않고, 회차를 지우면 일정 · 내 자격증의 회차 연결만 비운다(`SET NULL`). 탈퇴하면 `users`에서 `ON DELETE CASCADE`로 사용자 표가 전부 지워진다.

```mermaid
erDiagram
    schools ||--o{ departments : ""
    schools ||--o{ dept_profiles : ""
    schools ||--o{ grad_rules : ""
    schools ||--o{ school_notices : ""
    school_notices ||--o{ school_notice_chunks : "vector(1024)"
    departments ||--o{ curricula : "입학년도별"
    curricula ||--o{ courses : ""
    dept_profiles ||..o{ dept_profile_certs : "학과 안내 자격"
    certifications |o..o{ dept_profile_certs : "해석 못 하면 null"
    certifications ||--o{ cert_aliases : "옛 이름"
    certifications ||--o{ exam_subjects : "필기 · 실기"
    certifications ||--o{ exam_rounds : "종목 회차"
    grade_eligibility ||..o{ certifications : "등급별 응시 요건"
    exam_subjects ||--o{ course_exam_subject_links : ""
    courses ||..o{ course_exam_subject_links : "핵심 · 보조, 사람 확인 여부"

    schools ||--o{ users : ""
    departments ||--o{ users : ""
    users ||--o{ auth_refresh_tokens : ""
    users ||--o{ student_verifications : ""
    users ||--o{ user_events : ""
    users ||--o{ user_courses : ""
    users ||--o{ user_certs : ""
    users ||--o{ user_activities : ""
    users ||--o{ portfolio_exports : ""
    courses ||..o{ user_courses : ""
    certifications ||--o{ user_certs : ""
    exam_rounds |o--o{ user_certs : "목표 회차"
    exam_rounds |o--o{ user_events : ""
    certifications |o--o{ user_events : "자격증 일정"
```

실선은 외래키, 점선은 코드가 잇는 관계(자연키 · 학과 코드 · 등급). 연결의 `strength`는 core · support, `confidence`는 사람이 확인했는지를 남긴다(화면에는 표시하지 않음, C36). 마이그레이션은 [`server/migrations/versions/`](../server/migrations/versions/)(head 0013), 표마다의 역할은 `models.py`의 주석이 정본이다.

## 데이터 흐름도

위는 사람이 실행하는 오프라인 적재(자동 갱신 없음), 아래는 사용자 요청이다. 둘은 PostgreSQL에서만 만난다.

```mermaid
flowchart TB
    subgraph OFF["오프라인 — 수집 · 적재 (사람이 실행, 멱등)"]
        direction LR
        S1["명지 교육과정 게시판<br/>교과과정표 PDF"]
        S2["명지 학과 소개 페이지"]
        S3["Q-Net OpenAPI<br/>응시자격 안내 · 출제기준 PDF"]
        S4["공공데이터포털<br/>NCS CSV · 교육부 교육과정 XLSX"]
        S5["Q-Net 밖 자격 사전<br/>(사람이 정리)"]
        S6["명지 공지 · 학사일정"]
        RUN["python -m pipeline.run 단계<br/>수집 → 변환"]
        RAW[("data/raw<br/>원본 · Git 밖")]
        JSON[("data/*.json<br/>정본 · Git")]
        LINK["links<br/>과목 ↔ 시험과목<br/>규칙 + 근거 라벨"]
        LOAD["python -m pipeline.load<br/>자연키 upsert + 정리"]
        EMB["python -m pipeline.notice_embed<br/>공지 조각 → 맥 Ollama bge-m3"]
        S1 & S2 & S3 & S4 & S5 & S6 --> RUN
        RUN --> RAW
        RUN --> JSON
        JSON --> LINK --> JSON
        JSON --> LOAD
    end

    DB[("PostgreSQL 16 + pgvector<br/>기준 데이터 표 · 사용자 표")]
    LOAD -->|"기준 데이터만"| DB
    EMB -->|"공지 조각 벡터"| DB

    subgraph ON["온라인 — 사용자 요청"]
        direction LR
        WEB["브라우저<br/>React · httpOnly 쿠키"]
        PAGES["Cloudflare Pages<br/>fde.stdrd.store · /api 프록시"]
        TUN["Cloudflare Tunnel<br/>cloudflared"]
        API["FastAPI · uvicorn<br/>Raspberry Pi 4 (Docker)"]
        OCR["서류 사진 OCR · 얼굴 가림<br/>원본은 메모리에서만"]
        MAIL["SMTP<br/>인증번호 · 인증 결과 메일"]
        LLM["챗봇 답변<br/>FactChat gemini-3.5-flash-lite"]
        VEC["질문 임베딩<br/>맥 Ollama bge-m3 (Tailscale)"]
        PDF["포트폴리오 PDF<br/>Chromium"]
        WEB -->|"/api/v1"| PAGES --> TUN --> API
        API --> OCR
        API --> MAIL
        API --> VEC
        API --> LLM
        API --> PDF
    end

    API -->|"기준 데이터 읽기 · 사용자 데이터 읽기/쓰기<br/>학교 자료는 세션 school_id로만"| DB
    ADMIN["관리자 명령어<br/>python -m server.admin grant"] --> DB
```

단계별 명령과 산출 파일은 [`pipeline/README.md`](../pipeline/README.md). 엔드포인트마다 어느 표를 읽고 쓰는지의 표는 [`api/data-flow.html`](api/data-flow.html)(10-19 기준 — 그 뒤 생긴 학생 인증 · 공지 표는 아직 반영 전). 개발 환경은 Pages 대신 Vite 개발 서버가 `/api`를 `localhost:8000`으로 넘긴다. AI가 꺼지거나 늦으면 `/chat`은 검색 결과만 돌려주고(search_only), 맥이 꺼지면 의미 검색만 빠지고 글자 검색으로 찾는다.
