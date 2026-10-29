# pipeline — 데이터 파이프라인

설계: `docs/research/2026-10-15-data-model-recommend.html` §3·§5 (결정 43)

| 단계 | 명령 | 입력 → 출력 |
|---|---|---|
| 명지 교과과정표 수집 | `uv run python -m pipeline.run mjc-board --year-from 2024 --year-to 2026` | 학교 게시판(menu_idx=2207) → `data/raw/mjc/curricula/{연도}/{과정}/*.pdf` + `manifest.json`(sha256). PDF는 git 제외, 재수집 가능 |
| 명지 교육과정 변환 | `uv run python -m pipeline.run mjc-curricula` | PDF → `data/curricula/mjc/{입학년도}/{regular\|advanced\|contract}/{dept_id}.json` + `_report.json` |
| 명지 학과 소개 | `uv run python -m pipeline.run mjc-faculty [--from-raw]` | 학과 소개 페이지(facultyIntro.do, 코드 A~G×01~15 탐색) → `data/depts/mjc/{코드}.json`(자격증·진로·인재양성유형·참여산업체 — 본문은 탭(교수진소개) 앞까지, 문장(서술 어미로 끝나는 줄 단위, 괄호 안 마침표 제외)은 메모로 두고 그 안의 나열만 자격 항목) + `_links.json`(교육과정 dept_id → 페이지 코드) + `_report.json`(서비스에서 뺀 프로그램의 페이지는 만들지 않고 `excluded_pages`에 코드만 남김) |
| Q-Net 종목 목록 | `uv run python -m pipeline.run qnet-list` | API → `data/dict/certifications_qnet.json`, 원문 `data/raw/qnet/` |
| Q-Net 종목별 자격정보 | `uv run python -m pipeline.run qnet-info [--use-cache]` | 기술자격 전 종목 1회씩 → `data/exam/qnet_info.json`(시험과목 필기·실기 — 괄호 안 쉼표는 나누지 않고, `해당 없음`은 과목이 아니며, 필기시험 없는 종목은 실기 과목으로; 관련학과) + `data/dict/certifications_qnet_aliases.json`(본문에서 찾은 옛 종목명) |
| Q-Net 종목별 일정 | `uv run python -m pipeline.run qnet-schedule-certs --year 2026 [--use-cache]` | 학과 안내 Q-Net 종목 + `data/dict/qnet_schedule_scope.json`(수동 — 등급 전 종목: 기사(전공심화 학사학위로 바로 응시) · 지정 종목: 사회조사분석사 1·2급, DATA-04 jp 2026-10-29)을 종목코드로 → `data/exam/qnet_schedule_2026_by_cert.json` (기능사는 종목마다 회차가 다름. 범위 파일에 사전에 없는 종목이 있으면 멈춘다) |
| 교육부 과목 설명 | `uv run python -m pipeline.run moe-descriptions --xlsx <교육과정_전문대학(날짜).xlsx>` | data.go.kr 15152063(사람이 내려받음, 반기) → `data/descriptions/mjc_moe.json`(교과목해설 498과목 — 계약학과 제외 후 DB 과목에 붙는 설명은 374) |
| Q-Net 출제기준 | (사람이 Q-Net 자료실 뷰어에서 PDF 저장 → `data/raw/qnet/criteria/`) `uv run python -m pipeline.run qnet-criteria` | → `data/exam/qnet_criteria.json` (필기·실기 > 주요항목 > 세부항목 > 세세항목, 적용기간별 버전) |
| NCS 능력단위 ↔ 자격종목 | (사람이 data.go.kr 15157045·15153998 CSV를 `data/raw/ncs/`에) `uv run python -m pipeline.run ncs` | → `data/exam/ncs_cert_units.json` (과정평가형 202종목 · 능력단위 5,715, 세분류 코드 포함). 15157045는 과정평가형 자격만, 15153998은 08(디자인) 대분류가 빠져 있음 |
| Q-Net 밖 자격 시험과목 | (사람이 공식 사이트 원문을 옮김) `data/exam/manual_subjects.json` | 네트워크관리사 2급(ICQA)·리눅스마스터 2급(KAIT)·정보통신산업기사(KCA 출제기준 2026~2028, PDF는 `data/raw/kca/criteria/`), 출처 URL·확인일·대조한 원문 사본(`data/raw/{icqa,kait,kca}/`, git 제외)과 sha256 포함 → links·load·review가 qnet_info와 함께 읽음(`pipeline/subjects.py`) |
| 과목 ↔ 시험과목 연결 | `uv run python -m pipeline.run links` | 교육과정 + 학과 안내 자격 + 시험과목 → `data/links/mjc_course_subject_links.json` + `_report.json`. 규칙: 수동 키워드(`data/dict/subject_keywords.json`, core/support/exclude — IT 8종 + 토목·측량·지적·건설재료·건설안전 11종(2026-10-19), 키는 Q-Net 취득방법 원문의 `phase:시험과목명`과 정확히 같아야 하며 `tests/test_subject_keywords.py`가 확인) → 없으면 시험과목 핵심어 자동 일치(보조 — 일반어와 두 글자 일반어 9개 `설비·기구·장치·전기·기계·안전·시험·재료·정비`는 핵심어에서 뺀다: `승강기구조`⊃`기구`처럼 낱말 경계를 넘어 걸린다. 이 말이 핵심이면 수동 사전으로). 그 자격을 안내하는 학과 과목만, 한 학과 8개 초과로 걸리는 자동 연결은 제외. 출제기준 용어(오늘 적용 버전의 세부·세세항목)가 과목명·설명에 있으면 보조(`criteria_term*`), 키워드 연결엔 교차 확인(`criteria_matched`) — 기능사 통합 필기 용어는 교차 확인에만, 용어는 3글자 이상(`로그`⊂`프로그래밍` 방지), 넓은 말(인터넷·네트워크·시스템 등)은 교차 확인에만. 과목명에 없고 과목 설명에만 있으면 보조(`*_description`, 자동 핵심어는 3글자 이상). NCS 교차 확인(`ncs`, 과정평가형 자격만): 능력단위명(일반어 제외 3글자 이상)이 과목명에 있으면 `units`, 설명에만 있으면 `units_description`; 인재양성유형 → 세분류(수동 사전 `data/dict/talent_ncs.json`)가 자격의 능력단위 세분류와 겹치면 `subclass`. 연결을 새로 만들거나 빼지는 않음. 전부 '추정' |
| Q-Net 시험일정 | `uv run python -m pipeline.run qnet-schedule --year 2027` | API → `data/exam/qnet_schedule_2027_T.json` |
| Q-Net 응시자격 | (사람이 Q-Net 「응시자격별 안내」 등급별 탭을 브라우저로 열어 본문을 `data/raw/qnet/eligibility/elig_{10,20,30,31,32,40}.json`으로 저장) `uv run python -m pipeline.run qnet-eligibility` | → `data/exam/qnet_eligibility.json` (등급별 응시 경로·용어 정의 원문 그대로 — 정의는 `{term, text}`, 문장 맨 앞 `“용어”(이)란`에서 뽑고 없으면 term null, text는 원문 문장 + 경로 종류·판정 가능 여부 + 기능사·산업기사·기사 요약, 확인일, 원문 sha256) → 적재 시 DB `grade_eligibility`(등급 = `certifications.grade`). 페이지가 스크립트로 본문을 채워 HTML 사본으로는 근거가 안 됨 |

- **DB 적재**: `docker compose run --rm app python -m pipeline.load` — data/ 파일 → PostgreSQL. 자연키 upsert라 재실행해도 같은 결과, 사용자 데이터(이수·자격 상태·목표 회차)는 유지. 규칙 연결은 매번 파일 그대로 교체하고 사람 확인(`basis='human'`)만 남긴다. 파일에서 사라진 시험과목·회차는 지운다. Q-Net이 정기·빈자리 추가접수를 두 행으로 주는 회차는 한 행으로(`written_reg_extra`, `pipeline/rounds.py`). 환경 준비는 `docs/dev-setup.md`.
- 공공데이터포털 인증키: 루트 `.env`에 `DATA_GO_KR_KEY=…` (git 제외). 실행 시 자동으로 읽는다. `openapi.q-net.or.kr`(종목 목록·자격정보)는 HTTPS를 지원하지 않아 키가 평문으로 오간다(10-18 확인) — 공용 와이파이에서는 실행하지 않는다.
- Q-Net 오류: 키·한도 문제(공공데이터포털 20·22·30 등 — resultCode 없이 오는 게이트웨이 오류 포함)는 단계를 멈추고 산출물을 쓰지 않는다. `qnet-info`에서 한 종목만 실패하면 그 종목은 이전 값을 남기고 `qnet_info_failed.json`에 적는다. 오류 응답 원문은 `*_error.xml`로 따로 저장.
- 교육과정 변환 출력 = 원본 목록(manifest): 목록에 없는 학과 파일은 지우고, 두 PDF가 같은 파일로 가면 멈춘다.
- `--use-cache`(이전 정상 원문 재사용) · `--from-raw`(저장 HTML 재파싱): 파서·사전만 바뀌었을 때 재수집 없이 다시 만든다.
- 자동 갱신 없음: 사람이 실행한다. 같은 입력이면 같은 출력(멱등).
- 자격 사전: `certifications.json`(수동 — Q-Net 밖 국가·민간·벤더·어학, `issuer_checked`로 시행기관 확인 여부 표시) + `certifications_qnet.json`(수집) + `certifications_qnet_aliases.json`(공단 본문에서 찾은 옛 이름 — `qnet-info`가 매번 새로 쓴다) + `certifications_school_aliases.json`(수동 — 학과 페이지가 쓰는 표기 → Q-Net 공식 종목: 측량 및 지형정보(산업)기사·건설재료기사, 사용자 확정 2026-10-19). 별명 충돌은 실행 시 오류.
- 해석 규칙(`resolve_many`): 정확·별칭 → `A/B`·`X(산업)기사` 분리 → 꼬리말(`자격증`·`자격 이수`) 제거 → 등급 위치(`X 3급`↔`3급 X`) → 분야 종목: 분야를 안 밝힌 이름(`소방설비기사`)은 모든 분야, 밝힌 이름(`미용사(네일아트)`·`소방설비기사(기계, 전기)`)은 그 분야들만, 밝힌 분야 중 하나라도 사전에 없으면(`(풍력)`) 판정 불가, `(국가기술자격)` 같은 분류 꼬리표는 분야가 아님. 쉼표가 빠진 `X국가자격증 Y`는 두 이름으로. 못 찾으면 판정 불가.
- 학과 페이지 연결: 같은 학과(일반·계약) → 전공심화는 같은 슬러그의 일반 학과 → 예외는 `mjc_units.json`의 `profile_overrides`(뷰티 4개 전공 → 뷰티매니지먼트과 등).
- 서비스에서 뺀 학과: `data/schools/mjc_units.json`의 `excluded`(dept_id 목록, 현재 자유전공 3개 — 팀 결정 2026-10-19). 변환 단계가 건너뛰고, 적재는 파일에서 사라진 학과·교육과정을 지운다(가입 학생·사람 확인 연결이 걸린 학과는 남기고 보고). 프로그램째 뺄 때는 `excluded_programs`(현재 `contract` — 계약학과 7개, 사용자 판단 2026-10-19·dj 확인 전): 교육과정과 소개 페이지(F계열) 변환을 건너뛰고, 적재는 학과·교육과정과 파일에서 사라진 소개 페이지를 지운다(남은 학과가 가리키는 페이지는 남김). 슬러그와 학과 분리는 다시 넣을 때를 위해 그대로 둔다.
- 자격 사다리(`pipeline/ladders.py` → `certifications.ladder_key`): 이름에서 등급 꼬리를 뗀 이름이 같으면 같은 직무의 기능사 → 산업기사 → 기사. 이름이 바뀐 자격은 Q-Net 본문의 옛 이름으로 잇는다(프로그래밍기능사 ← 정보처리기능사 — 정보처리 사다리의 기능사 단계로 확정, 사용자 확정 2026-10-19: Q-Net 직무분야 21/211이 세 종목 같고 본문에 옛 이름이 있다). 한 등급에 둘 이상이면 묶지 않는다. 사다리는 같은 직무의 단계 안내이지 응시 선수조건이 아니다(응시 요건은 `grade_eligibility`).
- 학교 메일 도메인: `data/schools/mjc.json`의 `email_domains` — C32(10-27)부터 가입은 개인 이메일 + 서류 인증이라 서버가 쓰지 않는다(칼럼은 다음 정리 때 삭제).
- 학과 코드: `data/schools/mjc_units.json` — 과정별 `{슬러그: [제목·표기들]}`. 이름이 바뀐 학과는 같은 슬러그에 묶는다(과목 ID가 연도를 넘어 이어짐). 과목이 하나도 겹치지 않으면 나눈다 — 계약학과 스마트건설공학과(2024·2025 입학, F01)와 AI융합서비스학과(2026 입학, F07)는 별도 학과(사용자 확정 2026-10-19). 서비스에서는 계약학과를 모두 빼므로 지금은 산출물에 나오지 않는다.
- 학기 표기: `1학기(하계)`→ semester 1 + session summer, `1,2학기`→ semester 1 + offered_semesters [1,2]. 이수구분 `전공(교직)과정`→ 전공 + teaching.
- 학교 설정: `data/schools/mjc.json` (졸업요건 — 확인 안 된 항목은 `unverified`에 둔다).
- 테스트: `uv run pytest` (Q-Net 파서 fixture는 공공데이터포털 명세 기반 — 실제 응답 확인 후 교체)
