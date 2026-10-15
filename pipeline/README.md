# pipeline — 데이터 파이프라인

설계: `docs/research/2026-10-15-data-model-recommend.html` §3·§5 (결정 43)

| 단계 | 명령 | 입력 → 출력 |
|---|---|---|
| 학과·과목 | `uv run python -m pipeline.run depts --src ~/hackathon_mjc/data/depts` | 해커톤 학과 JSON(읽기 전용) → `data/depts/mjc/*.json` + `_report.json` |
| Q-Net 종목 목록 | `DATA_GO_KR_KEY=… uv run python -m pipeline.run qnet-list` | API → `data/dict/certifications_qnet.json`, 원문 `data/raw/qnet/` |
| Q-Net 시험일정 | `DATA_GO_KR_KEY=… uv run python -m pipeline.run qnet-schedule --year 2027` | API → `data/exam/qnet_schedule_2027_T.json` |

- 자동 갱신 없음: 사람이 실행한다. 같은 입력이면 같은 출력(멱등).
- 자격 사전: `data/dict/certifications.json`(어학·대한상의, 수동) + `certifications_qnet.json`(수집). 별명 충돌은 실행 시 오류.
- 학교 설정: `data/schools/mjc.json` (졸업요건 — 확인 안 된 항목은 `unverified`에 둔다).
- 테스트: `uv run pytest` (Q-Net 파서 fixture는 공공데이터포털 명세 기반 — 실제 응답 확인 후 교체)
