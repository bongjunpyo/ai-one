"""DB 스키마 (설계: docs/research/2026-10-15-data-model-recommend.html §4).

층 구조
  ① 기준 데이터 — 정본은 Git의 data/ 파일, DB는 적재 사본 (pipeline.load)
  ② 자격 데이터 — Q-Net API + 수동 사전 적재 사본
  ③ 사용자 데이터 — DB가 정본. 탈퇴 시 전부 삭제(ON DELETE CASCADE, 결정 41)
"""

from datetime import date, datetime

from sqlalchemy import (ARRAY, BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint,
                        Index, Integer, LargeBinary, SmallInteger, String, Text, UniqueConstraint, func, text)
from sqlalchemy.dialects.postgresql import DATERANGE, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from pgvector.sqlalchemy import Vector

EMBED_DIM = 1024         # 맥 Ollama bge-m3 (C48, 0013 — 처음에는 me5-small 384, C23)


class Base(DeclarativeBase):
    pass


# ① 기준 데이터 ---------------------------------------------------------------

class School(Base):
    __tablename__ = "schools"
    school_id: Mapped[str] = mapped_column(String(32), primary_key=True)          # 'mjc'
    name: Mapped[str] = mapped_column(Text)
    school_type: Mapped[str] = mapped_column(String(32))                           # junior_college
    email_domains: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    status: Mapped[str] = mapped_column(String(16), server_default="ready")               # ready | preparing
    __table_args__ = (CheckConstraint("status IN ('ready','preparing')"),)


class DeptProfile(Base):
    """학과 소개 페이지 1개 = 1행 (명지 facultyIntro 코드)."""
    __tablename__ = "dept_profiles"
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.school_id"), primary_key=True)
    code: Mapped[str] = mapped_column(String(16), primary_key=True)               # 'A08'
    dept_name: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text)
    careers_text: Mapped[str | None] = mapped_column(Text)
    talent_types: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))  # [{name, ncs_job, description}]
    talent_text: Mapped[str | None] = mapped_column(Text)
    partners: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    certificates_note: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    missing_sections: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))


class Department(Base):
    """교육과정 단위 학과 (과정별: 일반 mjc-itc · 전공심화 mjc-adv-itc · 계약 mjc-con-…)."""
    __tablename__ = "departments"
    dept_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.school_id"))
    name: Mapped[str] = mapped_column(Text)
    program: Mapped[str] = mapped_column(String(16))
    years: Mapped[int | None] = mapped_column(SmallInteger)
    profile_code: Mapped[str | None] = mapped_column(String(16))                   # 학과 소개 페이지 (없으면 NULL)
    __table_args__ = (
        CheckConstraint("program IN ('regular','advanced','contract')"),
        ForeignKeyConstraint(["school_id", "profile_code"], ["dept_profiles.school_id", "dept_profiles.code"]),
    )


class Curriculum(Base):
    """입학년도별 교육과정 버전 = 교과과정표 PDF 1개."""
    __tablename__ = "curricula"
    curriculum_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dept_id: Mapped[str] = mapped_column(ForeignKey("departments.dept_id"))
    entry_year: Mapped[int] = mapped_column(SmallInteger)
    source: Mapped[dict] = mapped_column(JSONB)                                    # {title, data_idx, file, sha256}
    __table_args__ = (UniqueConstraint("dept_id", "entry_year"),)


class Course(Base):
    """과목. course_id는 연도가 달라도 같은 과목명이면 같다 → PK는 (교육과정, course_id)."""
    __tablename__ = "courses"
    curriculum_id: Mapped[int] = mapped_column(ForeignKey("curricula.curriculum_id", ondelete="CASCADE"),
                                               primary_key=True)
    course_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(SmallInteger)
    semester: Mapped[int | None] = mapped_column(SmallInteger)
    session: Mapped[str | None] = mapped_column(String(8))                         # summer | winter
    offered_semesters: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default=text("'{}'"))
    credits: Mapped[int | None] = mapped_column(SmallInteger)
    category: Mapped[str | None] = mapped_column(String(16))
    teaching: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    theory_hours: Mapped[int | None] = mapped_column(SmallInteger)
    practice_hours: Mapped[int | None] = mapped_column(SmallInteger)
    ncs: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    field_based: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    talent_type: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)                          # 교육부 교과목해설 · 교양 교과목 소개 (있으면)
    # 교양 교육과정표의 역량(DATA-05) {year, core[], sub[], basic_skills[](NCS 직업기초능력), area} — 교양만, 나머지는 {}
    competencies: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    liberal: Mapped[dict | None] = mapped_column(JSONB)   # 0012 — 교양표 교양만 {mandatory, remote, note} (C43)
    __table_args__ = (
        CheckConstraint("semester IN (1,2)"),
        CheckConstraint("credits >= 0"),
        CheckConstraint("category IN ('전공','교양','일반선택','교직')"),
    )


class GradRule(Base):
    """졸업요건 (학교·과정·수업연한·입학년도 구간). 판정 항목만 judged에, 나머지는 advisory(안내)."""
    __tablename__ = "grad_rules"
    rule_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.school_id"))
    program: Mapped[str] = mapped_column(String(16), server_default="regular")    # 0009 — regular | advanced (departments.program과 같은 값)
    years: Mapped[int] = mapped_column(SmallInteger)
    entry_year_from: Mapped[int] = mapped_column(SmallInteger)
    entry_year_to: Mapped[int | None] = mapped_column(SmallInteger)
    major_min: Mapped[int | None] = mapped_column(SmallInteger)
    liberal_min: Mapped[int | None] = mapped_column(SmallInteger)                                      # 0011 — 교양 학점(지정 교양필수 포함, C42)
    liberal_required_min: Mapped[int | None] = mapped_column(SmallInteger)
    min_semesters: Mapped[int | None] = mapped_column(SmallInteger)
    judged: Mapped[list[str]] = mapped_column(ARRAY(Text))
    required_courses: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))            # 지정 교양필수 (인성채플 등)
    advisory: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    source: Mapped[str] = mapped_column(Text)
    checked_at: Mapped[date] = mapped_column(Date)
    __table_args__ = (UniqueConstraint("school_id", "program", "years", "entry_year_from"),)


# ② 자격 데이터 ---------------------------------------------------------------

class Certification(Base):
    __tablename__ = "certifications"
    cert_id: Mapped[str] = mapped_column(String(64), primary_key=True)             # qnet-2290 · lang-toeic · kca-…
    name: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(16))                                  # exam | coursework | score
    grade: Mapped[str | None] = mapped_column(String(16))                          # 기능사·산업기사·기사·서비스…
    qnet_jmcd: Mapped[str | None] = mapped_column(String(8))
    oblig_fld: Mapped[str | None] = mapped_column(String(8))
    md_oblig_fld: Mapped[str | None] = mapped_column(String(8))
    issuer: Mapped[str | None] = mapped_column(Text)
    issuer_checked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    related_depts: Mapped[str | None] = mapped_column(Text)                        # Q-Net 취득방법 '관련학과'
    ladder_key: Mapped[str | None] = mapped_column(Text, index=True)               # 같은 직무 기능사→산업기사→기사 묶음 (pipeline/ladders.py)
    note: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (CheckConstraint("kind IN ('exam','coursework','score')"),)


class GradeEligibility(Base):
    """등급별 응시 조건 — Q-Net 「응시자격별 안내」 원문(paths·definitions)과 서비스 요약(summary). 기준은 paths."""
    __tablename__ = "grade_eligibility"
    grade: Mapped[str] = mapped_column(String(16), primary_key=True)               # certifications.grade와 같은 값 (서비스분야 → 서비스)
    intro: Mapped[str | None] = mapped_column(Text)
    unrestricted: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    paths: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'"))        # [{label, kind, judgeable}] — label은 원문
    definitions: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'"))  # 졸업예정자·이수자 등 용어 정의 원문
    summary: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)                                 # 종목별 표라 나눌 수 없는 등급(서비스)의 본문
    source_url: Mapped[str] = mapped_column(Text)
    source_sha256: Mapped[str] = mapped_column(String(64))
    checked_at: Mapped[date] = mapped_column(Date)


class CertAlias(Base):
    __tablename__ = "cert_aliases"
    alias_norm: Mapped[str] = mapped_column(Text, primary_key=True)
    cert_id: Mapped[str] = mapped_column(ForeignKey("certifications.cert_id", ondelete="CASCADE"))
    basis: Mapped[str] = mapped_column(String(32))                                 # manual | qnet_info_text


class ExamSubject(Base):
    __tablename__ = "exam_subjects"
    subject_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cert_id: Mapped[str] = mapped_column(ForeignKey("certifications.cert_id", ondelete="CASCADE"))
    phase: Mapped[str] = mapped_column(String(16))                                 # written | practical | section | required_course
    ord: Mapped[int] = mapped_column(SmallInteger)
    name: Mapped[str] = mapped_column(Text)
    keywords: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))                    # {core, support, exclude}
    source: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("cert_id", "phase", "ord"),)


class ExamRound(Base):
    __tablename__ = "exam_rounds"
    round_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cert_id: Mapped[str | None] = mapped_column(ForeignKey("certifications.cert_id", ondelete="CASCADE"))
    qualgb: Mapped[str | None] = mapped_column(String(2))
    impl_year: Mapped[int] = mapped_column(SmallInteger)
    impl_seq: Mapped[int] = mapped_column(SmallInteger)
    description: Mapped[str | None] = mapped_column(Text)
    written_reg = mapped_column(DATERANGE)
    written_reg_extra = mapped_column(DATERANGE)                                   # 빈자리 추가접수 (Q-Net 두 번째 행)
    written_exam = mapped_column(DATERANGE)
    written_pass: Mapped[date | None] = mapped_column(Date)
    practical_reg = mapped_column(DATERANGE)
    practical_exam = mapped_column(DATERANGE)
    practical_pass: Mapped[date | None] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(32))
    # 적재 자연키 (pipeline.rounds.round_key): 종목 회차는 종목·구분·연도·회차·설명 → 날짜가 정정돼도 round_id 유지
    round_key: Mapped[str] = mapped_column(String(64), unique=True)


class DeptProfileCert(Base):
    """학과 페이지가 안내한 자격 문자열 → cert_id (해석 못 하면 cert_id NULL = 판정 불가)."""
    __tablename__ = "dept_profile_certs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[str] = mapped_column(String(32))
    code: Mapped[str] = mapped_column(String(16))
    ord: Mapped[int] = mapped_column(SmallInteger)
    raw: Mapped[str] = mapped_column(Text)
    cert_id: Mapped[str | None] = mapped_column(ForeignKey("certifications.cert_id"))
    __table_args__ = (
        ForeignKeyConstraint(["school_id", "code"], ["dept_profiles.school_id", "dept_profiles.code"],
                             ondelete="CASCADE"),
        UniqueConstraint("school_id", "code", "ord", "cert_id"),
    )


class CourseExamSubjectLink(Base):
    """추천의 심장: 과목 → 시험과목. 규칙 결과(estimated)는 적재마다 파일 그대로 다시 쓰고, basis='human'만 유지한다."""
    __tablename__ = "course_exam_subject_links"
    course_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("exam_subjects.subject_id", ondelete="CASCADE"),
                                            primary_key=True)
    strength: Mapped[str] = mapped_column(String(8))                               # core | support
    basis: Mapped[str] = mapped_column(String(32))
    evidence: Mapped[dict] = mapped_column(JSONB)
    confidence: Mapped[str] = mapped_column(String(16))                            # confirmed | estimated


# ④ 학교 공지 · 학사일정 (챗봇 C8 · 검색 C23) — 수집(DATA-02) 적재 사본. 0007 ---------------

class SchoolNotice(Base):
    """공지사항 · 학사공지 · 학사일정 1건 = 1행. 글자 검색은 pg_trgm(title · body)."""
    __tablename__ = "school_notices"
    notice_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.school_id"))
    source: Mapped[str] = mapped_column(String(16))                                # notice | academic | … | schedule
    data_idx: Mapped[str] = mapped_column(String(64))                              # 게시판 글 번호(학사일정은 수집기가 만든 키)
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text, server_default=text("''"))
    url: Mapped[str | None] = mapped_column(Text)
    posted_on: Mapped[date | None] = mapped_column(Date)
    starts_on: Mapped[date | None] = mapped_column(Date)                           # 학사일정 기간
    ends_on: Mapped[date | None] = mapped_column(Date)
    author: Mapped[str | None] = mapped_column(Text)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        UniqueConstraint("school_id", "source", "data_idx", name="uq_school_notices_source_idx"),
        CheckConstraint("source IN ('notice','academic','scholarship','jobs','schedule')",
                        name="ck_school_notices_source"),
        CheckConstraint("ends_on IS NULL OR starts_on IS NULL OR ends_on >= starts_on", name="ck_school_notices_period"),
        Index("ix_school_notices_title_trgm", "title", postgresql_using="gin", postgresql_ops={"title": "gin_trgm_ops"}),
        Index("ix_school_notices_body_trgm", "body", postgresql_using="gin", postgresql_ops={"body": "gin_trgm_ops"}),
    )


class SchoolNoticeChunk(Base):
    """공지 본문 조각 + 임베딩. 긴 본문은 조각내 넣는다(C23). 임베딩은 pipeline.notice_embed가 채우기 전 NULL(C48)."""
    __tablename__ = "school_notice_chunks"
    notice_id: Mapped[int] = mapped_column(ForeignKey("school_notices.notice_id", ondelete="CASCADE"), primary_key=True)
    ord: Mapped[int] = mapped_column(SmallInteger, primary_key=True)               # 0부터
    content: Mapped[str] = mapped_column(Text)                                     # 제목 + 본문 조각
    embedding = mapped_column(Vector(EMBED_DIM), nullable=True)                    # bge-m3(C48), 정규화 후 저장
    __table_args__ = (
        Index("ix_school_notice_chunks_embedding", "embedding", postgresql_using="hnsw",
              postgresql_ops={"embedding": "vector_cosine_ops"}),
    )


# ③ 사용자 데이터 (결정 41: 가입 시 동의, 탈퇴 시 전부 삭제) -----------------------

class User(Base):
    __tablename__ = "users"
    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.school_id"))
    dept_id: Mapped[str] = mapped_column(ForeignKey("departments.dept_id"))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    entry_year: Mapped[int] = mapped_column(SmallInteger)
    cur_year: Mapped[int | None] = mapped_column(SmallInteger)
    cur_semester: Mapped[int | None] = mapped_column(SmallInteger)
    target_job: Mapped[str | None] = mapped_column(Text)
    consent_privacy_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # 가입 필수
    consent_ai_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # AI 전송 동의 (결정 42)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # 0006 — 로그인 (A1: 이메일 + 비밀번호) · 5회 실패 잠금 (C14). email은 서버가 소문자로 저장
    password_hash: Mapped[str] = mapped_column(String(255))                        # argon2id
    failed_logins: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 0008 — 학생 인증 (C32~C35). name은 승인된 서류의 이름(승인 전 NULL)
    name: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_admin: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    verify_attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))       # 하루 5회 (실패 포함)
    verify_attempts_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))    # 첫 시도 + 24시간이 창


class StudentVerification(Base):
    """학생 인증 요청 (C32~C35). 가린 사진만 두고 승인·반려 때 지운다. 원본 사진 · OCR 원문은 저장하지 않는다."""
    __tablename__ = "student_verifications"
    verification_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"))    # 탈퇴 시 삭제 (결정 41)
    school_id: Mapped[str] = mapped_column(ForeignKey("schools.school_id"))
    doc_type: Mapped[str] = mapped_column(String(16))           # student_card | enrollment_cert | admission_letter
    claimed_name: Mapped[str] = mapped_column(Text)
    school_match: Mapped[bool] = mapped_column(Boolean)
    name_match: Mapped[bool] = mapped_column(Boolean)
    masked_image: Mapped[bytes | None] = mapped_column(LargeBinary)                         # 가린 JPEG
    status: Mapped[str] = mapped_column(String(16), server_default="pending")              # pending | approved | rejected
    reject_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.user_id", ondelete="SET NULL"))
    __table_args__ = (
        CheckConstraint("doc_type IN ('student_card','enrollment_cert','admission_letter')",
                        name="ck_student_verifications_doc_type"),
        CheckConstraint("status IN ('pending','approved','rejected')", name="ck_student_verifications_status"),
        Index("ix_student_verifications_user_created", "user_id", "created_at"),
        Index("ix_student_verifications_pending", "status", postgresql_where=text("status = 'pending'")),
        Index("uq_verification_pending", "user_id", unique=True, postgresql_where=text("status = 'pending'")),  # 두 번 누르기
    )


class EmailVerification(Base):
    """인증번호 (가입 · 비밀번호 재설정). 가입 전이라 users와 FK 없음 — 탈퇴 때는 서버가 같은 email 행을 지운다."""
    __tablename__ = "email_verifications"
    email: Mapped[str] = mapped_column(String(255), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(16), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))           # 발급 + 3분 (C30)
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))  # 5회 → locked_until
    resend_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))            # 발급 + 60초
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("purpose IN ('signup','reset_password')", name="ck_email_verifications_purpose"),)


class AuthRefreshToken(Base):
    """refresh 토큰 (회전 · 로그아웃 · 비밀번호 바꾸면 전부 폐기). 원문은 쿠키에만, DB엔 해시만."""
    __tablename__ = "auth_refresh_tokens"
    token_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(255), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserEvent(Base):
    """캘린더 일정 (화면 05). 회차가 재적재로 지워져도 key_date는 남는다(round_id SET NULL)."""
    __tablename__ = "user_events"
    event_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))                                   # cert | project
    title: Mapped[str] = mapped_column(Text)
    cert_id: Mapped[str | None] = mapped_column(ForeignKey("certifications.cert_id", ondelete="SET NULL"))
    round_id: Mapped[int | None] = mapped_column(ForeignKey("exam_rounds.round_id", ondelete="SET NULL"))
    round_phase: Mapped[str | None] = mapped_column(String(16))                     # written | practical
    period = mapped_column(DATERANGE)                                              # 공부 기간 / 프로젝트 기간
    key_date: Mapped[date | None] = mapped_column(Date)                            # 응시일 / 마감일
    memo: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(),
                                                 onupdate=func.now())
    __table_args__ = (
        CheckConstraint("kind IN ('cert','project')", name="ck_user_events_kind"),
        CheckConstraint("round_phase IN ('written','practical')", name="ck_user_events_round_phase"),
        CheckConstraint("period IS NOT NULL OR key_date IS NOT NULL", name="ck_user_events_when"),
        CheckConstraint("kind = 'cert' OR (cert_id IS NULL AND round_id IS NULL)", name="ck_user_events_project_no_cert"),
        Index("ix_user_events_period", "period", postgresql_using="gist"),
    )


class UserCourse(Base):
    __tablename__ = "user_courses"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    course_id: Mapped[str] = mapped_column(String(160), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))                                # completed | planned
    taken_year: Mapped[int | None] = mapped_column(SmallInteger)
    taken_semester: Mapped[int | None] = mapped_column(SmallInteger)
    __table_args__ = (CheckConstraint("status IN ('completed','planned')"),)


class UserCert(Base):
    __tablename__ = "user_certs"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), primary_key=True)
    cert_id: Mapped[str] = mapped_column(ForeignKey("certifications.cert_id"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16))
    target_round_id: Mapped[int | None] = mapped_column(ForeignKey("exam_rounds.round_id", ondelete="SET NULL"))
    acquired_on: Mapped[date | None] = mapped_column(Date)
    score: Mapped[int | None] = mapped_column(Integer)
    score_expires_on: Mapped[date | None] = mapped_column(Date)
    self_reported: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        CheckConstraint("status IN ('interested','preparing','registered','written_passed','acquired')"),)


class UserActivity(Base):
    __tablename__ = "user_activities"
    activity_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(Text)
    organizer: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str | None] = mapped_column(Text)
    period = mapped_column(DATERANGE)
    description: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    summary_source: Mapped[str | None] = mapped_column(String(24))                 # user | ai_edited_confirmed
    result: Mapped[str | None] = mapped_column(Text)
    award_name: Mapped[str | None] = mapped_column(Text)
    award_rank: Mapped[str | None] = mapped_column(Text)
    link_url: Mapped[str | None] = mapped_column(Text)
    include_in_portfolio: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        CheckConstraint("kind IN ('external','contest','volunteer','club','intern','campus','other')"),)


class PortfolioExport(Base):
    __tablename__ = "portfolio_exports"
    export_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.user_id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    template_version: Mapped[str] = mapped_column(String(32))
    snapshot: Mapped[dict] = mapped_column(JSONB)
    data_as_of: Mapped[dict] = mapped_column(JSONB)
