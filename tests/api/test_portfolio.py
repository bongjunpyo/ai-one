"""BE-10 포트폴리오 PDF — POST /me/portfolio.pdf (명세 exportPortfolioPdf, C9 · 결정 40).

스냅샷(서버가 정리한 내용) → HTML(Jinja2) → PDF(Chromium). 파일은 보관하지 않고 스냅샷만 portfolio_exports에.
PDF에 넣는 이름(display_name)은 서버에 저장하지 않는다(명세). 활동(activities)은 12-11 범위 밖(C2)이라 데이터가 없어 넣지 않는다.
Chromium이 없는 환경(이미지 재빌드 전)에서는 PDF를 실제로 만드는 테스트만 건너뛴다.

    docker compose run --rm app pytest -q tests/api/test_portfolio.py
"""

import io
import os
import re
import shutil
import threading
from pathlib import Path

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from server.core.deps import get_db
from server.db.models import PortfolioExport, User, UserCert, UserCourse
from server.services import portfolio as pf
from tests.api.conftest import TODAY, signup_and_login
from tests.api.test_progress import ITC_1_1, ITC_1_2, ONLY_2025, complete

P = "/api/v1/me/portfolio.pdf"
ALL = ["profile", "courses", "certs", "activities", "roadmap"]
JOB = "시스템응용SW개발엔지니어"
HAS_CHROMIUM = bool(os.environ.get("CHROMIUM_BIN") or shutil.which("chromium-headless-shell") or shutil.which("chromium"))
needs_chromium = pytest.mark.skipif(not HAS_CHROMIUM, reason="Chromium 없음 — docker compose build app 뒤에 돈다")


def user_of(db, me) -> User:
    return db.get_one(User, me["user_id"])


def exports(db) -> int:
    return db.scalar(select(func.count()).select_from(PortfolioExport))


def pdf_text(data: bytes) -> str:
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


# ── 스냅샷 ───────────────────────────────────────────────

def test_snapshot_has_all_sections_by_default(client, db):
    u = user_of(db, signup_and_login(client))
    s = pf.build_snapshot(db, u, ALL, TODAY)
    assert s["sections"] == ["profile", "courses", "roadmap", "certs"]          # C9 순서 · 활동은 범위 밖(C2)
    assert {"profile", "courses", "progress", "roadmap", "certs", "data_as_of", "notices"} <= set(s)
    assert "activities" not in s
    assert s["profile"] == {"school": "명지전문대학", "dept": "정보통신공학과", "program": "regular", "entry_year": 2026,
                            "cur_year": None, "cur_semester": None, "target_job": None}
    assert s["data_as_of"]["generated_on"] == "2026-10-18"
    assert "2026학년도" in s["data_as_of"]["curriculum_title"]
    assert any("학교 공식" in n for n in s["notices"]) and any("본인이 입력" in n for n in s["notices"])


def test_snapshot_sections_filter_drops_keys(client, db):
    u = user_of(db, signup_and_login(client))
    s = pf.build_snapshot(db, u, ["certs", "profile"], TODAY)
    assert s["sections"] == ["profile", "certs"]
    assert not {"courses", "progress", "roadmap"} & set(s)
    assert {"data_as_of", "notices"} <= set(s)                                    # 기준일 · 고지는 늘 (제품 원칙 §3)


def test_snapshot_courses_by_term_and_progress(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, ITC_1_1)
    db.add(UserCourse(user_id=u.user_id, course_id=ITC_1_2, status="planned", taken_year=1, taken_semester=2))
    db.commit()
    s = pf.build_snapshot(db, u, ["courses"], TODAY)
    terms = s["courses"]["terms"]
    assert [(t["term"], t["label"]) for t in terms] == [("1-1", "1학년 1학기"), ("1-2", "1학년 2학기")]
    assert sorted(c["name"] for c in terms[0]["courses"]) == ["디지털공학개론", "인터넷프로그래밍", "정보통신개론", "프로그래밍언어실습"]
    assert all(c["completed"] and c["credits"] == 3 and c["category"] == "전공" for c in terms[0]["courses"])
    assert [(c["name"], c["completed"]) for c in terms[1]["courses"]] == [("C언어I", False)]
    assert (s["courses"]["completed_credits"], s["courses"]["planned_credits"]) == (12, 3)
    major = next(i for i in s["progress"]["items"] if i["key"] == "major_min")
    assert (major["done"], major["required"]) == (12, 66)


def test_snapshot_courses_only_my_curriculum(client, db):
    """다른 교육과정에만 있는 과목(입학년도를 바꾸기 전에 체크한 것)은 빠진다 — 진행률(completed_courses)과 같은 기준."""
    u = user_of(db, signup_and_login(client))
    complete(db, u, ITC_1_1[:1] + [ONLY_2025])
    s = pf.build_snapshot(db, u, ["courses"], TODAY)
    names = [c["name"] for t in s["courses"]["terms"] for c in t["courses"]]
    assert names == ["인터넷프로그래밍"] and s["courses"]["completed_credits"] == 3
    major = next(i for i in s["progress"]["items"] if i["key"] == "major_min")
    assert major["done"] == s["courses"]["completed_credits"]


def test_snapshot_without_curriculum(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, ITC_1_1)
    u.entry_year = 2021                                                           # 교육과정 자료가 없는 입학년도
    db.commit()
    s = pf.build_snapshot(db, u, ["courses", "roadmap"], TODAY)
    assert s["courses"]["terms"] == [] and s["courses"]["completed_credits"] == 0
    assert s["roadmap"]["terms"] == [] and "교육과정 자료가 없어요" in s["roadmap"]["note"]


def test_snapshot_roadmap_from_current_term_without_completed(client, db):
    u = user_of(db, signup_and_login(client))
    u.cur_year, u.cur_semester, u.target_job = 1, 2, JOB
    db.commit()
    complete(db, u, [ITC_1_2])
    r = pf.build_snapshot(db, u, ["roadmap"], TODAY)["roadmap"]
    assert r["job"] == "시스템 응용 SW개발 엔지니어"
    assert [t["term"] for t in r["terms"]] == ["1-2", "2-1", "2-2", "3-1", "3-2"]     # 지금 학기부터
    names = [c["name"] for t in r["terms"] for c in t["courses"]]
    assert "C언어I" not in names and "인터넷프로그래밍" not in names              # 이수한 과목 · 지난 학기는 빠진다
    assert any(c["job_match"] for t in r["terms"] for c in t["courses"])
    assert all(set(c) == {"name", "credits", "category", "job_match", "certs", "planned"}
               for t in r["terms"] for c in t["courses"])


def test_snapshot_roadmap_all_terms_without_current(client, db):
    u = user_of(db, signup_and_login(client))
    r = pf.build_snapshot(db, u, ["roadmap"], TODAY)["roadmap"]
    assert r["terms"][0]["term"] == "1-1" and r["job"] is None
    assert not any(c["job_match"] for t in r["terms"] for c in t["courses"])


def test_snapshot_certs_acquired_only(client, db):
    u = user_of(db, signup_and_login(client))
    db.add_all([UserCert(user_id=u.user_id, cert_id="qnet-2290", status="acquired", self_reported=True),
                UserCert(user_id=u.user_id, cert_id="qnet-1320", status="preparing", self_reported=True)])
    db.commit()
    acquired = pf.build_snapshot(db, u, ["certs"], TODAY)["certs"]["acquired"]
    assert acquired == [{"name": "정보처리산업기사", "grade": "산업기사", "acquired_on": None, "score": None,
                         "self_reported": True}]


# ── HTML ─────────────────────────────────────────────────

def test_html_escapes_user_text(client, db):
    u = user_of(db, signup_and_login(client))
    html = pf.render_html(pf.build_snapshot(db, u, ["profile"], TODAY), "<b>홍길동</b>")
    assert "&lt;b&gt;홍길동&lt;/b&gt;" in html and "<b>홍길동</b>" not in html
    assert "default-src 'none'" in html                                           # 밖으로 아무것도 읽지 않는다


def test_html_marks_advisory_and_self_reported(client, db):
    u = user_of(db, signup_and_login(client))
    db.add(UserCert(user_id=u.user_id, cert_id="qnet-2290", status="acquired", self_reported=True))
    db.commit()
    html = pf.render_html(pf.build_snapshot(db, u, ALL, TODAY), None)
    assert re.search(r'<ul class="advisory">\s*<li>총 졸업학점 \(안내만\) — 110학점', html)
    assert '<td class="state">자기 기재</td>' in html
    assert "추정" not in html


# ── PDF · 경로 ───────────────────────────────────────────

def test_401_without_login(client, db):
    assert client.post(P, json={}).status_code == 401


def test_400_bad_body(client, db):
    signup_and_login(client)
    assert client.post(P, json={"sections": ["grades"]}).status_code == 400
    assert client.post(P, json={"display_name": "가" * 41}).status_code == 400


@needs_chromium
def test_render_pdf_a4_with_korean(client, db):
    u = user_of(db, signup_and_login(client))
    data = pf.render_pdf(pf.render_html(pf.build_snapshot(db, u, ALL, TODAY), "홍길동"))
    assert data[:5] == b"%PDF-"
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        w, h = pdf.pages[0].width, pdf.pages[0].height
    assert (round(w), round(h)) == (595, 842)                                     # A4 (pt)
    text = pdf_text(data)
    assert "홍길동" in text and "정보통신공학과" in text and "학교 공식" in text


@needs_chromium
def test_endpoint_returns_pdf_and_records_snapshot_without_name(client, db):
    u = user_of(db, signup_and_login(client))
    complete(db, u, ITC_1_1)
    r = client.post(P, json={"display_name": "김포트폴리오", "sections": ALL})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith("attachment;") and "20261018" in r.headers["content-disposition"]
    assert "김포트폴리오" in pdf_text(r.content)
    row = db.scalars(select(PortfolioExport)).one()
    assert row.user_id == u.user_id and row.template_version == pf.TEMPLATE_VERSION
    assert "김포트폴리오" not in str(row.snapshot)                                # 이름은 PDF에만 (명세 display_name)
    assert row.snapshot["sections"] == ["profile", "courses", "roadmap", "certs"]
    assert row.data_as_of == row.snapshot["data_as_of"]


@needs_chromium
def test_endpoint_default_body_is_all_sections(client, db):
    signup_and_login(client)
    assert client.post(P, json={}).status_code == 200
    assert db.scalars(select(PortfolioExport)).one().snapshot["sections"] == ["profile", "courses", "roadmap", "certs"]


def test_render_failure_is_500_without_record(app, db, monkeypatch):
    monkeypatch.setenv("CHROMIUM_BIN", shutil.which("false"))                     # 실행은 되지만 PDF를 안 만든다
    with TestClient(app, raise_server_exceptions=False) as c:                     # 운영처럼 500 응답으로 받는다
        signup_and_login(c)
        r = c.post(P, json={})
        assert r.status_code == 500 and r.json()["error"]["code"] == "INTERNAL"  # 화면은 "지금은 만들 수 없어요"
    assert exports(db) == 0


def test_render_waits_briefly_then_fails_when_busy(monkeypatch):
    """다른 PDF를 만드는 중이면 잠깐만 기다리고 500 — 요청이 Cloudflare 제한(약 100초)을 넘겨 쌓이지 않게."""
    busy = threading.BoundedSemaphore(1)
    busy.acquire()
    monkeypatch.setattr(pf, "_render_slot", busy)
    monkeypatch.setattr(pf, "SLOT_WAIT", 0.2, raising=False)
    result: list = []
    t = threading.Thread(target=lambda: result.append(_raises(lambda: pf.render_pdf("<p>x</p>"))), daemon=True)
    t.start()
    t.join(timeout=5)
    busy.release()
    assert not t.is_alive() and result == [True]


def test_render_timeout_kills_whole_process_group(monkeypatch, tmp_path):
    """시간을 넘기면 Chromium이 띄운 하위 프로세스까지 죽인다 — 남으면 Pi에 쌓인다."""
    script = tmp_path / "fake-chromium"
    script.write_text("#!/bin/sh\nsleep 31.7 &\nwait\n")
    script.chmod(0o755)
    monkeypatch.setenv("CHROMIUM_BIN", str(script))
    monkeypatch.setattr(pf, "RENDER_TIMEOUT", 0.5)
    assert _raises(lambda: pf.render_pdf("<p>x</p>"))
    assert not _running("31.7")


def _raises(fn) -> bool:
    try:
        fn()
    except RuntimeError:
        return True
    return False


def _running(marker: str) -> bool:
    """/proc에서 명령줄에 marker가 있는 살아 있는 프로세스 (좀비는 명령줄이 비어 안 잡힌다)."""
    for d in Path("/proc").glob("[0-9]*"):
        try:
            if marker in (d / "cmdline").read_bytes().decode(errors="ignore"):
                return True
        except OSError:
            continue
    return False


def test_endpoint_releases_db_before_render(client, db, monkeypatch):
    """PDF를 만드는 동안(Pi에서 수십 초) DB 연결을 잡고 있지 않는다 — 동시 요청에 연결 풀이 바닥나지 않게."""
    signup_and_login(client)
    base = client.app.dependency_overrides[get_db]
    sessions: list = []

    def tracking():
        for s in base():
            sessions.append(s)
            yield s

    monkeypatch.setitem(client.app.dependency_overrides, get_db, tracking)
    in_tx: list[bool] = []
    monkeypatch.setattr(pf, "render_pdf", lambda html: in_tx.append(sessions[-1].in_transaction()) or b"%PDF-1.4 x")
    r = client.post(P, json={})
    assert r.status_code == 200 and in_tx == [False], r.text
