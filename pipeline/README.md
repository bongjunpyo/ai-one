# pipeline — 데이터 파이프라인

설계: `docs/research/2026-10-15-data-model-recommend.html` §3·§5 (결정 43)

| 단계 | 명령 | 입력 → 출력 |
|---|---|---|
| 명지 교과과정표 수집 | `uv run python -m pipeline.run mjc-board --year-from 2024 --year-to 2026` | 학교 게시판(menu_idx=2207) → `data/raw/mjc/curricula/{연도}/{과정}/*.pdf` + `manifest.json`(sha256). PDF는 git 제외, 재수집 가능 |
| 명지 교육과정 변환 | `uv run python -m pipeline.run mjc-curricula` | PDF → `data/curricula/mjc/{입학년도}/{regular\|advanced\|contract}/{dept_id}.json` + `_report.json` |
| (구) 학과·과목 | `uv run python -m pipeline.run depts --src ~/hackathon_mjc/data/depts` | 해커톤 학과 JSON → `data/depts/mjc/` — 과목은 위 변환으로 대체, 학과 안내 자격증·진로만 아직 여기서 씀 |
| Q-Net 종목 목록 | `DATA_GO_KR_KEY=… uv run python -m pipeline.run qnet-list` | API → `data/dict/certifications_qnet.json`, 원문 `data/raw/qnet/` |
| Q-Net 시험일정 | `DATA_GO_KR_KEY=… uv run python -m pipeline.run qnet-schedule --year 2027` | API → `data/exam/qnet_schedule_2027_T.json` |

- 자동 갱신 없음: 사람이 실행한다. 같은 입력이면 같은 출력(멱등).
- 자격 사전: `data/dict/certifications.json`(어학·대한상의, 수동) + `certifications_qnet.json`(수집). 별명 충돌은 실행 시 오류.
- 학과 코드: `data/schools/mjc_units.json` — 과정별 `{슬러그: [제목·표기들]}`. 이름이 바뀐 학과는 같은 슬러그에 묶는다(과목 ID가 연도를 넘어 이어짐). 확인 안 된 개명은 `_unconfirmed_renames`.
- 학기 표기: `1학기(하계)`→ semester 1 + session summer, `1,2학기`→ semester 1 + offered_semesters [1,2]. 이수구분 `전공(교직)과정`→ 전공 + teaching.
- 학교 설정: `data/schools/mjc.json` (졸업요건 — 확인 안 된 항목은 `unverified`에 둔다).
- 테스트: `uv run pytest` (Q-Net 파서 fixture는 공공데이터포털 명세 기반 — 실제 응답 확인 후 교체)
