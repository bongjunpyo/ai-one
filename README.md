# Fde — 학과에서 졸업까지, 나의 진로 로드맵

[![사이트](https://img.shields.io/website?url=https%3A%2F%2Ffde.stdrd.store&up_message=%EC%9A%B4%EC%98%81%20%EC%A4%91&down_message=%EC%A0%90%EA%B2%80%20%EC%A4%91&label=fde.stdrd.store)](https://fde.stdrd.store)
[![web CI](https://github.com/bongjunpyo/ai-one/actions/workflows/web.yml/badge.svg)](https://github.com/bongjunpyo/ai-one/actions/workflows/web.yml)

전문대 학생이 **학과 → 직무 → 학기별 과목 → 자격증 → 일정**을 한곳에서 계획하는 웹 서비스입니다.
이수 체크로 졸업요건 진행률을 보고, 포트폴리오 PDF를 저장하고, 학교 공지는 챗봇에게 물어봅니다.

**[→ fde.stdrd.store 바로가기](https://fde.stdrd.store)** · 지금은 명지전문대학 59개 학과 과정 · AI:ON 2026 경진대회 본선 출품작 · 팀 정통즈

> 학교 공식 서비스가 아닙니다. 공개된 학교 · Q-Net 자료로 만들었고, 사용자가 입력한 이수 · 자격은 「자기 기재」입니다.

## 목차

1. [왜 만들었나](#왜-만들었나)
2. [주요 기능](#주요-기능)
3. [시연](#시연)
4. [판정은 코드, AI는 보조](#판정은-코드-ai는-보조)
5. [기술적 도전](#기술적-도전)
6. [구성](#구성)
7. [팀 정통즈](#팀-정통즈)
8. [개발자용](#개발자용)

## 왜 만들었나

- **전문대는 취업이 목적인 학교입니다.** 전문대 취업률 72.1%(일반대 62.8%), 국가기술자격 응시자의 39.5%가 20대입니다.
- **그런데 시간이 짧습니다.** 수업연한은 2 ~ 3년이고, 산업기사를 학력(졸업예정자)으로 응시할 수 있는 기간은 마지막 1년입니다.
- **필요한 정보는 네 곳에 흩어져 있습니다.** 교과과정표 PDF(학교 게시판) · 자격증 응시 요건(Q-Net) · 시험 일정(시행처마다) · 학교 공지(게시판마다). 2026년 2학기에는 중간고사와 산업기사 실기, 기말고사와 합격 발표가 같은 주에 몰렸습니다.

<sub>출처: 교육부 「2024 고등교육기관 졸업자 취업통계」, 「2026 국가기술자격 통계연보」, 고등교육법 제48조, Q-Net 응시자격 안내, 명지전문대학 학사일정 · Q-Net 2026 시행일정 대조.</sub>

## 주요 기능

| 로드맵 | 자격증 |
|---|---|
| ![로드맵 — 학기별 과목과 도움이 되는 시험과목](docs/images/readme/roadmap.png) | ![자격증 — 응시 요건 · 시험 과목 · 접수 일정](docs/images/readme/certs.png) |
| 학과 · 입학년도 · 직무를 고르면 학기별 과목이 교과과정표 그대로 나오고, 과목마다 **도움이 되는 자격증 시험과목**이 붙습니다. | 직무 관련도 순으로 추천합니다. 응시 요건은 Q-Net 원문 그대로이고, 자료로 판정할 수 없는 경로는 <b>「(안내만)」</b>으로 표시합니다. 시험 과목마다 이어진 내 학기 과목을 보여 줍니다. |

| 캘린더 | 이수 체크 · 포트폴리오 PDF |
|---|---|
| ![캘린더 — 응시일과 공부 기간](docs/images/readme/calendar.png) | ![이수 체크 — 졸업요건 진행률](docs/images/readme/progress.png) |
| 자격증 화면에서 「캘린더에 추가」하면 응시일과 공부 기간이 들어갑니다. 공모전 · 과제도 함께 넣고, **기간이 겹치는 날일수록 색이 진해집니다.** | 들은 과목을 체크하면 전공 · 교양 · 이수 학기 **진행률을 코드가 계산**합니다. 이수 과목 · 자격증을 포트폴리오 PDF 한 장으로 저장합니다. |

| 학교 공지 챗봇 | 재학생 인증 · 개인정보 |
|---|---|
| ![학교 공지 챗봇 — 답과 출처 번호](docs/images/readme/chat.png) | 가입할 때 학생증 · 재학증명서 · 합격증 중 하나로 재학생인지 확인합니다. 얼굴 · 학번 · 생년월일은 **자동으로 가리고**, 원본 사진과 읽은 글자는 저장하지 않습니다. 관리자가 승인 · 반려하면 가린 사진도 바로 지우고, 탈퇴하면 입력한 정보를 전부 지웁니다. 성적 · 적성은 받지 않습니다. |
| 학교 공지 · 학사일정에서 찾아 **출처 번호를 붙여** 답합니다. 「겨울방학」으로 물어도 「동계방학」 일정을 찾습니다. AI가 꺼지면 검색 결과만 보여 줍니다. | |

<sub>화면은 운영 사이트(2026-12-16)에서 연습용 가짜 학생 계정으로 찍었습니다. 이메일은 가렸습니다.</sub>

## 시연

한 학생의 흐름 — 정보통신공학과 2학년이 직무를 고르고 → 로드맵에서 학기별 과목과 시험과목을 확인하고 → 자격증 응시 요건 · 회차를 보고 캘린더에 추가하고 → 이수 체크로 졸업요건 진행률을 보고 → 포트폴리오 PDF를 저장하고 → 챗봇에 학교 공지를 묻습니다.

- 직접 써 보기: [fde.stdrd.store](https://fde.stdrd.store) — 학교 이메일 또는 개인 메일로 가입한 뒤 재학생 인증 승인을 받아야 쓸 수 있습니다.
- 시연 영상(약 5분)은 대회 제출물로 냈습니다.

## 판정은 코드, AI는 보조

졸업요건 · 응시 요건 · 과목↔시험과목 연결을 AI가 틀리면 학생이 졸업이나 응시에서 손해를 봅니다. 그래서 **판정은 규칙과 데이터로만** 하고, 자료로 확인할 수 없는 요건은 충족으로 표시하지 않고 안내만 합니다. AI는 아래 일만 돕습니다.

```mermaid
flowchart LR
    Q["질문<br/>「겨울방학 언제 시작해?」"] --> S["의미 검색 + 글자 검색<br/>맥 Ollama bge-m3 임베딩"]
    S --> X["발췌 6건<br/>학사일정 3 · 공지 3<br/>로그인한 학생의 학교 것만"]
    X --> A["답변 + 출처 번호<br/>FactChat gemini-3.5-flash-lite<br/>찾은 글 안에서만"]
    A -. "멈추거나 늦으면" .-> F["검색 결과만<br/>(오류 없이)"]
```

| AI가 돕는 곳 | 모델 |
|---|---|
| 학교 공지 챗봇 — 답변 | FactChat `gemini-3.5-flash-lite` |
| 학교 공지 챗봇 — 의미 검색 | Ollama `bge-m3` (1024차원) + 글자 유사도(pg_trgm) 합산 |
| 재학생 인증 서류 — 글자 읽기 · 얼굴 찾기 | RapidOCR(PP-OCRv5 한국어) · OpenCV YuNet |

**답변 모델은 재 보고 골랐습니다** (2026-12-13). 실제 공지 114건 · 학사일정 51건으로 16문항(날짜 7 · 본문 5 · 답 없음 3 · 판정 요구 1)을 만들고, 운영과 같은 프롬프트로 다섯 모델에 한 번씩 물었습니다.

| 모델 | 정답 | 출처 번호 | 응답 중앙값 | 최대 |
|---|---|---|---|---|
| **gemini-3.5-flash-lite (선택)** | **16 / 16** | **16 / 16** | **1.2초** | **2.5초** |
| gemma-4-31B-it | 16 / 16 | 16 / 16 | 1.6초 | 19.3초 |
| claude-sonnet-5-5 | 14 / 16 | 12 / 16 | 2.7초 | 3.2초 |
| gpt-5.4-nano | 13 / 16 | 13 / 16 | 1.6초 | 2.5초 |
| claude-haiku-5-5 | 9 / 16 | 9 / 16 | 2.0초 | 2.9초 |

<sub>채점은 글자 규칙(맞는 날짜 · 값이 있는지, 다른 학기 날짜가 섞였는지, 출처 번호). Claude 두 모델의 오답은 대부분 출력 길이 상한(300토큰)에 걸린 빈 답 · 잘린 답이고, 상한을 올린 재측정은 하지 않았습니다. 원자료 [`data/eval/chat_model_compare_2026-12-13.json`](data/eval/chat_model_compare_2026-12-13.json).</sub>

## 기술적 도전

**공개 자료를 판정할 수 있는 데이터로** — 학교 게시판의 교과과정표 PDF 192개를 모아 170개를 과목 데이터로 바꿨습니다(3,320과목 · 59개 학과 과정, 계약학과 · 자유전공 제외). Q-Net 응시자격 · 출제기준과 NCS를 함께 읽어 **과목 ↔ 시험과목 연결 789건**(핵심 220)을 규칙으로 만들었습니다.

**연결을 사람이 검증** — 정보통신공학과 연결 113건을 사람이 하나씩 검토해 **113건 모두 맞았습니다**(정밀도 · 재현율 1.0, [`data/eval/link_review_itc_2026-10-18_score.json`](data/eval/link_review_itc_2026-10-18_score.json)). 연결은 화면에서 「도움이 되는 과목」으로만 보여 주고, 사람 확인 여부는 데이터에만 남깁니다.

**판정할 수 있는 것만 판정** — 졸업요건은 학교 규칙 파일에서 판정할 항목(전공 · 교양 · 이수 학기)을 정하고, 자료가 없는 항목(총 졸업학점 등)은 「참고 요건」으로만 안내합니다. 응시 요건도 학력 · 자격 경로만 계산하고 경력 · 훈련 경로는 「(안내만)」입니다.

**학교 섞임 방지** — 모든 조회는 세션의 `school_id`로만 하고 요청 본문의 학교 값은 믿지 않습니다. 다른 학교 · 다른 사용자의 것은 404입니다. 챗봇도 로그인한 학생의 학교 공지 안에서만 찾습니다.

**서류는 메모리에서만** — 재학생 인증 사진은 라즈베리파이에서 읽고(OCR 장당 4.2초 · 최대 315MB, Pi 4 측정) 얼굴 · 학번 · 생년월일을 칠한 JPEG만 남깁니다. 원본과 읽은 글자는 저장하지도, 로그에 남기지도 않습니다.

## 구성

```mermaid
flowchart LR
    U["브라우저"] --> P["Cloudflare Pages<br/>React 19 · Vite · Tailwind 4<br/>fde.stdrd.store"]
    P -->|"/api/v1 · Cloudflare 터널"| A["FastAPI<br/>Raspberry Pi 4 · Docker"]
    A --> D[("PostgreSQL 16<br/>pgvector · pg_trgm")]
    A --> L["FactChat<br/>챗봇 답변"]
    A -->|"Tailscale"| M["맥 Ollama bge-m3<br/>질문 임베딩"]
    A --> O["RapidOCR · YuNet<br/>서류 읽기 · 가리기"]
    PL["데이터 파이프라인<br/>Python · 사람이 실행"] --> D
```

| 영역 | 기술 |
|---|---|
| 화면 | React 19 · TypeScript · Vite · Tailwind CSS 4 · React Router 7 · TanStack Query 5 · Cloudflare Pages |
| API | Python 3.14 · FastAPI · SQLAlchemy 2 · Alembic · PyJWT · argon2 · httpOnly 쿠키 |
| DB | PostgreSQL 16 · pgvector · pg_trgm |
| 데이터 | pdfplumber · openpyxl · Q-Net OpenAPI · 공공데이터포털 |
| AI | FactChat(gemini-3.5-flash-lite) · Ollama bge-m3 · RapidOCR · OpenCV YuNet |
| 운영 | Docker Compose · Raspberry Pi 4 · Cloudflare Tunnel · Tailscale |
| 검증 | pytest(백엔드 888개 통과, 12-13) · Vitest(화면 257개 통과, 12-15) · Playwright · OpenAPI 계약 테스트 · GitHub Actions |

## 팀 정통즈

| 이름 | GitHub | 맡은 일 |
|---|---|---|
| 봉준표 (팀장) | [@bongjunpyo](https://github.com/bongjunpyo) | 백엔드 · DB · 데이터 수집 파이프라인 · 운영 서버 · AI 연동 · 보고서 |
| 이동제 | [@leedj-cmd](https://github.com/leedj-cmd) | 화면 · 디자인(Figma) · API 클라이언트 · 화면 테스트 · 사이트 배포 |

**둘이서 막히지 않게 일한 방법**
- **계약 먼저** — 경로 · 요청 · 응답을 [`openapi.yaml`](docs/api/openapi.yaml)로 먼저 정하고 둘 다 승인한 뒤 서버와 화면을 동시에 만들었습니다. 명세 · 서버 · 화면 PR은 따로 올립니다.
- **PR 하나 = 작업 하나** — 상대가 24시간 안에 리뷰하고, 결정은 번호를 붙여 문서로 남깁니다(구두로 정한 것은 없는 것으로 칩니다). 머지된 PR 118건(2026-10-05 ~ 12-16).
- **CI가 어긋남을 막음** — 명세 밖 API 경로가 생기면 계약 테스트가, 명세와 화면 타입이 어긋나면 타입 생성 비교가 막습니다.
- 협업 규칙 전체는 [`CLAUDE.md`](CLAUDE.md).

## 개발자용

- 구조 지도 — 기술 스택 · API CRUD · 데이터 아키텍처 · ER · 데이터 흐름도: [`docs/architecture.md`](docs/architecture.md)
- 개발 환경 · 실행: [`docs/dev-setup.md`](docs/dev-setup.md) — 클론 후 먼저 `sh .githooks/setup.sh`
- API 명세: [`docs/api/openapi.yaml`](docs/api/openapi.yaml) · 설명 [`docs/api/index.html`](docs/api/index.html)
- 파이프라인 명령: [`pipeline/README.md`](pipeline/README.md)
- 문서 목차 · 결정 기록: [`docs/index.html`](docs/index.html) · [구현 계획](docs/plan/2026-10-19-implementation-plan.html)
