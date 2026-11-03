# 개발 환경 (macOS · Windows 공통, Docker)

DB와 Python 실행 환경을 Docker로 통일한다. 각자 컴퓨터에는 **Docker Desktop**과 **Git**만 있으면 된다.

## 1. 처음 한 번

```bash
git clone https://github.com/bongjunpyo/ai-one.git
cd ai-one
cp .env.example .env            # Windows PowerShell: copy .env.example .env
# .env 안의 DATA_GO_KR_KEY는 Q-Net 수집을 직접 돌릴 때만 필요 (DB 적재·테스트엔 불필요)

docker compose up -d db         # PostgreSQL 16 (호스트 포트 5435)
docker compose build app        # Python 3.14 + 의존성 이미지
docker compose run --rm app alembic upgrade head      # 표 만들기 (마이그레이션 적용)
docker compose run --rm app python -m pipeline.load   # data/ 파일 → DB 적재
```

## 2. 자주 쓰는 명령

| 하는 일 | 명령 |
|---|---|
| API 서버 띄우기 (코드 고치면 자동 재시작) | `docker compose up -d db api mailpit` → http://localhost:8000/api/v1/health · 문서 http://localhost:8000/api/v1/docs · 메일함 http://localhost:8025 |
| API 서버 로그 / 끄기 | `docker compose logs -f api` / `docker compose stop api mailpit` |
| 테스트 전체 (DB 포함) | `docker compose run --rm app pytest -q` |
| API 테스트만 | `docker compose run --rm app pytest tests/api -q` |
| 스키마 변경 반영 | `docker compose run --rm app alembic upgrade head` |
| 의존성 변경 반영 (`pyproject.toml`·`uv.lock`·`Dockerfile`을 pull로 받았을 때) | `docker compose build app api` |
| 데이터 다시 적재 (사용자 데이터 유지) | `docker compose run --rm app python -m pipeline.load` |
| DB 직접 보기 (psql) | `docker compose exec db psql -U aione -d aione` |
| DB 툴(DBeaver 등) 접속 | host `localhost` · port `5435` · db `aione` · user/pw `aione` / `aione` |
| 끄기 / DB까지 초기화 | `docker compose down` / `docker compose down -v` (데이터 삭제됨) |

## 3. 스키마를 바꿀 때 (Alembic)

1. `server/db/models.py` 수정
2. `docker compose run --rm app alembic revision --autogenerate -m "무엇을 바꿨는지"`
3. 생성된 `server/migrations/versions/*.py`를 **눈으로 확인** (자동 생성은 컬럼 이름 변경을 삭제+추가로 오해할 수 있다)
4. `docker compose run --rm app alembic upgrade head` → 테스트 → 커밋 (마이그레이션 파일도 함께)

## 4. 구조

```
docker-compose.yml   db(PostgreSQL 16, 볼륨 pgdata) + app(Python, 코드는 호스트 폴더 공유) + api(uvicorn 8000) + mailpit(개발 메일 8025·1025)
Dockerfile           app 이미지. 가상환경은 /opt/venv (호스트 .venv와 섞이지 않음)
alembic.ini          마이그레이션 설정 → server/migrations/
server/main.py       FastAPI 앱 — 라우터는 server/api/<이름>.py, 공용은 server/core/(settings·errors·deps)
server/db/models.py  DB 스키마 (표 17개)
pipeline/            수집·변환·적재 (pipeline/README.md)
data/                기준 데이터 정본 (Git). DB는 이 파일의 적재 사본
```

## 5. 문제가 생기면

- `port is already allocated` → 다른 프로그램이 5435를 쓰는 중. `docker-compose.yml`의 `"5435:5432"` 왼쪽 숫자를 바꾼다
- Windows에서 줄바꿈 경고 → `git config core.autocrlf input` 권장
- `alembic` 실패 후 꼬였을 때(로컬 개발 DB 한정) → `docker compose down -v` 후 1번부터

## 6. 프론트 (`web/`)

Node 22 이상이 필요하다. API는 컨테이너의 FastAPI(8000)로 프록시되므로 먼저 `docker compose up -d db api mailpit`을 띄운다.

```bash
cd web
npm ci                      # 의존성
npm run dev                 # http://localhost:5173
npm run gen:api             # docs/api/openapi.yaml → src/api/schema.d.ts — 명세가 바뀌면 다시 돌리고 같이 커밋
npm run test                # vitest
npm run build               # tsc -b && vite build
npm run lint                # oxlint
```

| 하는 일 | 명령 |
|---|---|
| 목 서버로만 개발 (백엔드 없이, 계획 C17) | `npm run dev:mock` — 화면 왼쪽 아래에 "목 데이터" 표시. 시연 계정 `hong@mjc.ac.kr` / `aion1234`, 인증번호는 항상 `123456`, 목의 "오늘"은 2026-10-18 (`web/src/mocks/`) |
| 목 데이터 다시 만들기 (`data/`가 바뀌었을 때) | `npm run mock:data` → `web/src/mocks/data/catalog.json` (생성 파일 — 손으로 고치지 않는다) |
| 가입 인증번호 확인 | Mailpit http://localhost:8025 |
| e2e smoke (INT-3부터) | compose 스택 + `npm run dev` 띄운 뒤 `npm run e2e` |

## 7. 학생 인증 관리자 (BE-12 · C35)

관리자 화면은 11-06 뒤. 그 전에는 명령어로 처리한다(개발은 `api`, 운영 Pi도 같은 명령). 목록에는 이름 · 이메일이 나오지 않는다.

```bash
docker compose exec api python -m server.admin grant <email>          # 관리자 지정 (먼저 그 이메일로 가입)
docker compose exec api python -m server.admin list                   # 인증 대기 목록
docker compose exec api python -m server.admin approve <번호>
docker compose exec api python -m server.admin reject <번호> "<사유>"
```

- 가린 사진: 관리자로 로그인한 브라우저에서 `/api/v1/admin/verifications/<번호>/image`.
- 새 요청 알림 메일: `.env`의 `ADMIN_NOTIFY_EMAIL`(비우면 안 보냄). 개발은 Mailpit으로 간다.
- 이미지를 다시 빌드하면(`docker compose build app api`) OCR · 얼굴 모델이 이미지 안에 받아진다 — 처음 한 번 몇 분.
- 포트폴리오 PDF(BE-10)는 이미지 안의 `chromium-headless-shell` · `fonts-noto-cjk`로 만든다(Dockerfile). 이미지를 다시 빌드하기 전에는 PDF 테스트가 건너뛰어지고 `POST /me/portfolio.pdf`는 500.
