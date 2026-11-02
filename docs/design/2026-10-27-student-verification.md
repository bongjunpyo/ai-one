# 학생 인증 — 학교 메일 → 서류 사진 OCR + 관리자 승인 (설계)

- 작성 2026-10-27 · 결정 jp(봉준표) · dj(이동제) 동의(카톡, 명세 PR에서 GitHub 승인으로 기록) · 정리 Claude
- 상태: **jp 승인 10-27** (OCR 엔진 RapidOCR 확정 포함). 명세 정본은 `docs/api/openapi.yaml` — 이 문서와 다르면 yaml이 맞다
- 결정 번호: 계획서에 C32~C35로 기록 (§4)

## 1. 왜 바꾸나

- 학교 메일 주소가 학교마다, 학과마다 다르다. 명지만 해도 학교 메일 `mjc.ac.kr`, 학과별 구글 메일(`itc`·`cee`·`civil`·`medinfo`·`skysvc` 5개 학과만, 10-27 DNS 조회), 마이크로소프트 365 계정이 따로 있다. 학교를 늘릴 때마다 이걸 조사해 DB에 넣는 방식은 감당이 안 된다.
- 에브리타임 방식을 따른다: 학생증·재학증명서·합격증 사진을 받고 사람이 확인한다(에브리타임은 휴일 제외 최대 72시간).
- 성공의 모습: 학교 메일이 없어도 어느 학교 학생이든 가입하고 바로 쓴다. 관리자가 하루 안에 승인한다. 서류 원본은 어디에도 남지 않는다.

## 2. 목표 · 안 할 것 · 실패로 보는 것

**목표**

1. 로그인 아이디 = 개인 이메일. 인증번호로 본인 메일인지 확인한다(비밀번호 재설정에 필요).
2. 가입할 때 학교·학과·입학년도를 직접 고른다.
3. 가입 직후 서류 사진 1장을 낸다. 낸 뒤에는 "인증 대기"로 서비스를 그대로 쓴다.
4. OCR로 서류에 학교 이름과 이름이 있는지 확인하고, 얼굴·학번·생년월일·주민번호는 가린다.
5. 관리자가 가린 사진과 확인 결과를 보고 승인·반려한다. 결정하면 사진을 지운다.
6. 11-06 중간보고서 전에 서버와 화면이 돌아간다.

**안 할 것**

- OCR만으로 자동 승인 — 편집한 사진을 못 거른다.
- 서류 진위 조회(문서확인번호·정부24) — 수집 원칙 §5(로그인 필요한 시스템 안 씀).
- 관리자 화면(11-06 전) — API + 명령어로 승인한다. 화면은 그 뒤 dj.
- 졸업생 인증, 학교 추가(11-06까지 명지만), 가입 뒤 학교 바꾸기(바꾸려면 탈퇴 후 재가입).

**실패로 보는 것** (돌아가도 이러면 실패)

- 가리기 전 원본이 디스크·DB·로그에 남는다.
- OCR이 읽은 서류 전체 글자가 저장된다.
- ~~승인 전이라고 서비스를 못 쓴다.~~ (errata 11-02 C40 — 승인 전에는 서류 인증 화면만 쓰는 것으로 바뀜, [2026-11-02-admin-page.md](2026-11-02-admin-page.md))
- 실제 학생 서류가 테스트·fixture·저장소에 들어간다.

## 3. 사용자 흐름

1. 이메일(개인) 입력 → 인증번호 확인
2. 가입 폼: 비밀번호 · 학교 · 학과 · 입학년도 · 학년·학기(선택) · 동의(개인정보 필수 — 서류 처리 문구 추가, AI 선택)
3. 가입 즉시 로그인 → **서류 인증 화면**: 서류 종류(학생증 / 재학증명서 / 합격증) · 이름 입력 · 사진 1장
4. 제출 → 서버가 OCR·가리기 → **인증 대기**. 서비스 사용 가능, 화면 위에 "인증 대기"
5. 관리자 승인 → "OO 님, 명지전문대학 인증 완료" / 반려 → 사유를 보고 다시 제출
6. 아직 안 낸 사용자(`none`)는 로그인할 때마다 서류 인증 화면으로 보낸다. "나중에 하기"는 없다. *(Claude 판단)*

결과는 메일로도 알린다: 새 요청 → 관리자에게 "새 인증 요청 #12"(개인정보 없이), 결정 → 사용자에게 "[fde] 학교 인증 결과". 지금 있는 메일러를 쓴다. *(Claude 판단)*

## 4. 결정 (계획서 C32~C35)

| 번호 | 결정 | 근거 |
|---|---|---|
| C32 | 학생 인증 = 서류 사진 + OCR + 관리자 승인(에브리타임 방식). 학교 메일 인증 폐지, 로그인 아이디 = 개인 이메일 | jp 10-27 · dj 동의 |
| C33 | 승인 전에도 서비스를 쓴다("인증 대기" 표시). 학교는 가입 때 사용자가 고른다 — **11-02 C40로 바뀜: 승인 전에는 서류 인증 화면만** | jp 10-27 |
| C34 | 서류의 얼굴·학번·생년월일·주민번호는 가린다. 저장 = 가린 사진(결정 즉시 삭제) + 학교 · 이름 + 일치 여부. 원본과 OCR 원문은 저장하지 않는다 | jp 10-27 |
| C35 | 관리자 = `users.is_admin`. 승인은 API 4개 + 명령어, 관리자 화면은 11-06 뒤 | jp 10-27 (명령어 먼저는 Claude 제안) |

## 5. 만드는 방법

**OCR 엔진 — RapidOCR + onnxruntime, PaddleOCR PP-OCRv5 한국어 모바일 모델** *(Claude 판단)*
PaddleOCR 본체(paddlepaddle 3.3.1)는 Python 3.13까지만 있다. 서버는 3.14(`python:3.14-slim`). RapidOCR은 같은 PaddleOCR 모델을 onnxruntime으로 돌리고 3.14 · Pi(ARM) · 맥 모두 설치된다(10-27 PyPI 확인). 한국어 모델 `korean_PP-OCRv5_rec_mobile`.

**얼굴 찾기 — OpenCV FaceDetectorYN(YuNet)** *(Claude 판단)*
ONNX 모델 약 230KB, MIT. ~~모델 파일은 저장소에 넣는다(`server/assets/`).~~ *(errata BE-12 10-27: 저장소에 넣지 않고 Docker 빌드 때 받는다 — opencv_zoo 커밋 `eb9f4f2d` 고정 주소 `face_detection_yunet_2026may.onnx`(OpenCV 5용, 입력 크기 자유), sha256 `ebafce4e…`가 다르면 빌드 실패, `/opt/models`에. 같은 날 Haar도 검토했으나 OpenCV 5.0에는 `CascadeClassifier`가 없다.)* OCR 모델은 Docker 빌드 때 받아 이미지에 넣는다(실행 중 다운로드 없음).

**실행 위치** — API 컨테이너(Pi) 안. 한 번에 1건만 처리하고 나머지는 기다린다.

**처리 순서** (모두 메모리에서만)

1. 파일 확인: JPEG · PNG, 10MB 이하. 긴 변 1600px로 줄인다. *(BE-12: 풀기 전에 화소 수가 5천만을 넘으면 `FILE_TYPE`("사진이 너무 커요") — 압축이 잘 된 10MB PNG가 수 GB로 풀려 Pi가 멈추는 것 방지)*
   - *(BE-12)* 얼굴을 먼저 찾는다 — 없으면 90°씩 돌려 다시 찾고, 찾은 방향으로 세운 이미지를 OCR한다(EXIF 없이 옆으로 찍은 학생증)
2. OCR → 글자 상자 목록(위치 + 글자)
3. 가리기 — 검은 사각형으로 덮는다
   - 얼굴 상자(여백 ~~20%~~ **60%** — errata BE-12: YuNet 상자는 눈썹~턱만 잡아 20%면 머리 · 귀가 남음. 얼굴은 긴 변 640px로 줄인 사본에서 찾는다 — YuNet은 10~300px 얼굴용)
   - 글자 상자는 높이의 15%만큼 넓혀 칠한다(획 끝이 삐져나오지 않게)
   - 숫자 7자리 이상(학번 등)
   - 날짜 모양: `YYYY.MM.DD` · `YYYY-MM-DD` · `YYYY/MM/DD` · `YYYY년 M월 D일` · `YYMMDD`
   - 주민번호 모양 `######-#######`
   - "학번" · "생년월일" · "주민등록번호" 글자 상자와, 같은 줄 바로 오른쪽 상자
4. 확인: 서류 글자(공백 제거)에 학교 이름(`schools.name`)과 사용자가 입력한 이름이 있나 → `school_match`, `name_match`
   - *(errata 11-01)* 둘 중 하나라도 없으면 **글자 찾기(검출)만 긴 변 960px로 한 번 더** OCR한다. 검출기는 크기에 따라 줄을 놓친다 — 운영 첫 실제 학생증에서 맨 아래 "명지전문대학 총장"이 1600px 검출에선 없고 960px에선 나왔다(학교 일치 X → O). 두 번의 글자는 이어 붙이지 않고 번마다 따로 확인하고, 두 번째에서 찾은 학번 등도 같이 가린다. 둘 다 있으면 한 번만(Pi 장당 약 4초, 다시 하면 약 2배)
5. 거절(아무것도 저장 안 함)
   - 글자가 거의 없음 → 400 `DOC_UNREADABLE`
   - 학생증인데 얼굴을 못 찾음 → 400 `DOC_FACE_NOT_FOUND` (다시 찍기 안내)
6. 가린 사진만 JPEG로 DB에 저장. 원본과 OCR 원문은 버린다.

이름은 **사용자가 입력하고 OCR은 서류에 그 이름이 있는지만 확인**한다. OCR이 서류에서 이름을 골라내게 하면 다른 글자를 이름으로 잘못 고를 수 있어서다. *(Claude 판단)*

**성능 목표** — Pi 4에서 1장 10초 이내. 서버 PR에 측정값을 숫자로 남긴다.
*(측정 10-27, Pi 4 · RAM 3.7GB, 가짜 학생증, 임시 컨테이너)* OCR 장당 4.2초(onnxruntime 스레드 2개 — CPU 4개 중 절반은 다른 요청용, 전부 쓰면 3.5초) · 서버 시작 뒤 첫 장 4.9초 · 얼굴 찾기 68ms · 최대 메모리 315MB. 맥 개발 서버 실제 제출 0.97초.

## 6. API 변경 (명세 PR)

**바뀌는 것**

| 경로 | 변경 |
|---|---|
| `POST /auth/email/code` | 아무 이메일. 응답에서 `school` 삭제, 403 `SCHOOL_PREPARING` 삭제 |
| `POST /auth/email/verify` | 응답에서 `school` 삭제. signup이면 `schools: [{school_id, name, departments, entry_years}]`(준비된 학교만) |
| `POST /auth/signup` | `school_id` 필수 추가. 학과는 그 학교 것만(아니면 400 `INVALID_DEPT`), 준비 안 된 학교면 400 `INVALID_SCHOOL` |
| `Me` | `verification` 추가 |

`Me`에 `name`(승인 뒤 `users.name`, 그 전 null)과 `verification`(`MyVerification` = `{ status: none | pending | approved | rejected, doc_type, submitted_at, decided_at, reject_reason }`)을 더한다. 일치 여부(`school_match`·`name_match`)는 관리자 응답(`AdminVerification`)에만 있다.

**새 경로**

| 경로 | 하는 일 | 오류 |
|---|---|---|
| `POST /me/verification` (multipart: `doc_type`, `name`, `file`) | 제출 → 201 MyVerification | 400 `DOC_UNREADABLE` · `DOC_FACE_NOT_FOUND` · `FILE_TYPE`, 409 `VERIFICATION_EXISTS`(대기 중·승인됨), 413 `FILE_TOO_LARGE`, 429 `VERIFY_LIMIT`(하루 5회, 실패 포함) |
| `GET /me/verification` | 최근 1건(없으면 `status: none`) | |
| `GET /admin/verifications?status=pending` | 목록(관리자만, 오래된 것부터) | 403 `FORBIDDEN` |
| `GET /admin/verifications/{id}/image` | 가린 사진(`image/jpeg`). 결정 뒤엔 404 | 403 · 404 |
| `POST /admin/verifications/{id}/approve` | 승인 → `users.name`·`verified_at` 기록, 사진 삭제, 결과 메일 | 403 · 404 · 409 `ALREADY_DECIDED` |
| `POST /admin/verifications/{id}/reject` `{reason}` | 반려 → 사유 기록, 사진 삭제, 결과 메일 | 403 · 404 · 409 `ALREADY_DECIDED` |

~~서버는 미인증 사용자를 막지 않는다(C33).~~ (errata 11-02 C40 — 승인 전에는 학교 자료 · 내 자료 경로가 403 `VERIFICATION_REQUIRED`, 관리자 제외. [2026-11-02-admin-page.md](2026-11-02-admin-page.md)) 서류 화면으로 보내는 건 프론트가 `Me.verification.status` · `Me.is_admin`으로 한다.

## 7. DB (마이그레이션 0008)

- `users`: `name`(null) · `verified_at`(null) · `is_admin`(기본 false) · `verify_attempts`(기본 0) · `verify_attempts_since`(null) — 뒤 둘은 하루 5회 한도 *(errata BE-12)*
- 사용자당 대기 요청 1건 — `uq_verification_pending` 부분 유니크 인덱스(동시 제출 → 409) *(errata BE-12)*
- `student_verifications`: `verification_id` · `user_id`(FK, 탈퇴 시 삭제) · `school_id` · `doc_type` · `claimed_name` · `school_match` · `name_match` · `masked_image`(bytea, 결정 시 null) · `status` · `reject_reason` · `created_at` · `decided_at` · `decided_by`(FK, null 허용)
- `schools.email_domains`: 더 쓰지 않는다. 칼럼은 남기고 다음 정리 때 지운다.
- 탈퇴하면 전부 삭제(결정 41 유지).

## 8. 관리자 명령어 (Pi)

```bash
docker compose exec api python -m server.admin grant <email>       # 관리자 지정 (errata: 서비스 이름 app → api — exec는 떠 있는 api에)
docker compose exec api python -m server.admin list                # 대기 목록 (이름 · 이메일은 출력 안 함)
docker compose exec api python -m server.admin approve <id>
docker compose exec api python -m server.admin reject <id> "<사유>"
```

가린 사진은 관리자로 로그인한 브라우저에서 `/api/v1/admin/verifications/<id>/image`로 본다.

## 9. 테스트

- **실제 학생 서류 금지.** 테스트 이미지는 코드로 그린다(가짜 이름 "홍길동", 가짜 학번).
- 가리기 규칙: OCR 결과(상자 + 글자)를 직접 넣어 단위 테스트. 얼굴 찾기는 가짜로 바꿔 끼운다.
- 실제 OCR 1건: 합성 이미지로. 모델이 없으면 건너뛴다.
- 원본이 남지 않는지: 처리 뒤 DB·임시 폴더·로그에 원본 바이트·OCR 원문이 없는지 검사.
- 기존 가입 테스트(`t1@mjc.ac.kr`)는 `school_id`를 넘기도록 바꾼다.

## 10. 같이 바뀌는 것

- 명세: `openapi.yaml` · `index.html`
- 계획서: C32~C35, errata(BE-04 · FE-04 범위)
- `pipeline/README.md`의 메일 도메인 줄
- CLAUDE.md 제품 원칙 4에 "이름 · 서류 사진(처리 후 삭제)" 추가 — **AI는 제안만**, jp가 고친다
- 개인정보 동의 문구(서류 사진 처리 · 이름 저장 · 삭제 시점) — 프론트
- 프론트(dj, 이슈로 안내): 가입 1단계 문구(학교 메일 → 이메일), 3단계 학교 선택, 4단계 서류 인증 화면, 인증 상태 표시, 반려 시 다시 제출, MSW 목, `gen:api`. 관리자 화면은 11-06 뒤.

## 11. 위험

| 위험 | 대응 |
|---|---|
| Pi 4 RAM 미확인 — OCR 모델 + onnxruntime 300~500MB 예상 | `free -h` 확인. 부족하면 OCR만 맥에서(챗봇 Gemma처럼) |
| 얼굴 못 찾음 · 잘못 찾음 | 학생증은 못 찾으면 거절. 재학증명서·합격증은 사진이 있으면 같이 가린다 |
| 위조 | 사람 확인으로 줄이지만 다 못 막는다. 화면에 "서류 확인 기준 인증" 문구 |
| 개인정보 | 원본은 메모리에서만, 가린 사진은 결정 즉시 삭제, 관리자만 열람, 로그에 이름·파일 내용 안 남김 |

## 12. 순서

1. **명세 PR**: `openapi.yaml` · `index.html` · 계획서 C32~C35 · 이 문서 → dj GitHub 승인 → 머지
2. **서버 PR**(명세 머지 뒤 main에서): 0008 · OCR · API · 명령어 · Docker · 테스트 — **프론트 이슈와 동시에** 올린다
3. **프론트 PR**(dj)

학과 정렬 수정(`fix/api-dept-order`)은 이것과 따로 간다.
