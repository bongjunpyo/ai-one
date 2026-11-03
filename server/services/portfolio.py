"""포트폴리오 PDF (BE-10, C9 · 결정 40) — 스냅샷 → HTML(Jinja2) → PDF(Chromium).

- 스냅샷: 서버가 정리한 내용. portfolio_exports에 남기고 PDF 파일은 보관하지 않는다.
- PDF에 찍는 이름(display_name)은 스냅샷에 넣지 않는다 — 명세 "서버에 저장 안 함".
- 활동(activities)은 12-11 범위 밖(C2)이라 데이터가 없다 — 요청에 있어도 넣지 않는다.
- Chromium은 Debian 패키지 chromium-headless-shell(Dockerfile, CHROMIUM_BIN). 실패하면 RuntimeError → 500 INTERNAL(화면 "지금은 만들 수 없어요").
"""

import logging
import os
import shutil
import signal
import subprocess
import tempfile
import threading
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.orm import Session

from server.db.models import Certification, Course, Department, PortfolioExport, School, User, UserCert, UserCourse
from server.services.catalog import curriculum_exact
from server.services.me import target_job_of
from server.services.progress import grad_progress
from server.services.roadmap import build_roadmap

log = logging.getLogger("server.portfolio")

TEMPLATE_VERSION = "2026-11-a"
ORDER = ("profile", "courses", "roadmap", "certs")      # C9 순서. activities는 범위 밖(C2)
NOTICES = (
    "학교 공식 문서가 아니에요. 학교 공식 서비스가 아닌 Fde에서 만든 자료예요.",
    "이수 과목과 취득 자격증은 본인이 입력한 정보(자기 기재)예요.",
    "졸업요건은 자료로 확인할 수 있는 항목만 계산했어요. (안내만) 항목은 학교 원칙으로 확인해 주세요.",
)
# 대기 + 렌더가 Cloudflare 응답 제한(약 100초) 안에 끝나게 — 넘기면 사용자는 오류만 받고 서버는 계속 일한다
SLOT_WAIT = 10                                          # 초 — 다른 PDF가 끝나길 기다리는 최대
RENDER_TIMEOUT = 45                                     # 초 — Pi 4에서 Chromium 시작 포함
_render_slot = threading.BoundedSemaphore(1)            # 프로세스당 한 번에 하나 (Pi 메모리)
_env = Environment(loader=FileSystemLoader(Path(__file__).resolve().parents[1] / "templates"),
                   autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)


def term_label(year: int, semester: int) -> str:
    return f"{year}학년 {semester}학기"


# ── 스냅샷 ───────────────────────────────────────────────

def build_snapshot(db: Session, user: User, sections: list[str], today: date) -> dict:
    """sections(요청)에서 C9 순서로 고른 부분 + 기준일 · 고지. courses를 고르면 졸업요건 진행률(progress)도 같이."""
    picked = [s for s in ORDER if s in sections]
    dept = db.get_one(Department, user.dept_id)
    cur = curriculum_exact(db, user.dept_id, user.entry_year)
    snap: dict = {"template_version": TEMPLATE_VERSION, "sections": picked}
    if "profile" in picked:
        job = target_job_of(db, user)
        snap["profile"] = {"school": db.get_one(School, user.school_id).name, "dept": dept.name,
                           "program": dept.program, "entry_year": user.entry_year, "cur_year": user.cur_year,
                           "cur_semester": user.cur_semester, "target_job": job["name"] if job else None}
    if "courses" in picked:
        snap["courses"] = _my_courses(db, user, cur)
        snap["progress"] = grad_progress(db, user)
    if "roadmap" in picked:
        snap["roadmap"] = _remaining_roadmap(db, user, dept, cur)
    if "certs" in picked:
        snap["certs"] = {"acquired": _acquired_certs(db, user)}
    snap["data_as_of"] = {"curriculum_title": (cur.source or {}).get("title", "") if cur is not None else "",
                          "generated_on": today.isoformat()}
    snap["notices"] = list(NOTICES)
    return snap


def _my_courses(db: Session, user: User, cur) -> dict:
    """체크한 과목을 이수 학기별로 — 지금 내 교육과정(학과 · 입학년도)에 있는 것만(진행률 completed_courses와 같은 기준).
    학년 · 학기가 없는 것(학기 미정 교양필수 등)은 '학기 미정'으로 맨 뒤."""
    if cur is None:
        return {"terms": [], "completed_credits": 0, "planned_credits": 0}
    rows = db.execute(select(Course, UserCourse).join(UserCourse, UserCourse.course_id == Course.course_id)
                      .where(Course.curriculum_id == cur.curriculum_id, UserCourse.user_id == user.user_id)
                      .order_by(Course.name)).all()
    terms: dict[tuple[int, int], dict] = {}
    unscheduled: dict = {"term": "", "label": "학기 미정", "courses": []}
    done = planned = 0
    for c, uc in rows:
        item = {"name": c.name, "credits": c.credits, "category": c.category, "completed": uc.status == "completed"}
        if uc.taken_year and uc.taken_semester:
            key = (uc.taken_year, uc.taken_semester)
            t = terms.setdefault(key, {"term": f"{key[0]}-{key[1]}", "label": term_label(*key), "courses": []})
        else:
            t = unscheduled
        t["courses"].append(item)
        if item["completed"]:
            done += c.credits or 0
        else:
            planned += c.credits or 0
    out = [terms[k] for k in sorted(terms)] + ([unscheduled] if unscheduled["courses"] else [])
    return {"terms": out, "completed_credits": done, "planned_credits": planned}


def _remaining_roadmap(db: Session, user: User, dept: Department, cur) -> dict:
    """내 교육과정의 지금 학기부터 남은 학기 과목 — 이미 이수한 과목은 뺀다. 지금 학기를 모르면 1-1부터."""
    if cur is None:
        return {"job": None, "terms": [], "note": "이 입학년도의 교육과정 자료가 없어요."}
    job = target_job_of(db, user)
    rm = build_roadmap(db, dept, cur, job["job_key"] if job else None, user)
    start = (user.cur_year or 1, user.cur_semester or 1)
    terms = []
    for t in rm["terms"]:
        if (t["year"], t["semester"]) < start:
            continue
        courses = [{"name": c["name"], "credits": c["credits"], "category": c["category"], "job_match": c["job_match"],
                    "certs": sorted({h["cert_name"] for h in c["helps"]}), "planned": c["my_status"] == "planned"}
                   for c in t["courses"] if c["my_status"] != "completed"]
        terms.append({"term": t["term"], "label": term_label(t["year"], t["semester"]), "courses": courses})
    return {"job": job["name"] if job else None, "terms": terms, "note": None}


def _acquired_certs(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(UserCert, Certification).join(Certification, Certification.cert_id == UserCert.cert_id)
                      .where(UserCert.user_id == user.user_id, UserCert.status == "acquired")
                      .order_by(UserCert.acquired_on.desc().nulls_last(), Certification.name)).all()
    return [{"name": c.name, "grade": c.grade, "acquired_on": uc.acquired_on.isoformat() if uc.acquired_on else None,
             "score": uc.score, "self_reported": uc.self_reported} for uc, c in rows]


# ── HTML · PDF ───────────────────────────────────────────

def render_html(snapshot: dict, display_name: str | None) -> str:
    return _env.get_template("portfolio.html").render(s=snapshot, display_name=display_name)


def render_pdf(html: str) -> bytes:
    """Chromium 헤드리스로 A4 PDF. 페이지 크기 · 여백은 템플릿의 @page. 외부 요청은 템플릿 CSP로 막는다."""
    exe = os.environ.get("CHROMIUM_BIN") or shutil.which("chromium-headless-shell") or shutil.which("chromium")
    if not exe:
        raise RuntimeError("Chromium 없음 (CHROMIUM_BIN)")
    if not _render_slot.acquire(timeout=SLOT_WAIT):
        raise RuntimeError("다른 PDF를 만드는 중")
    try:
        with tempfile.TemporaryDirectory(prefix="portfolio-", ignore_cleanup_errors=True) as d:
            src, out = Path(d, "portfolio.html"), Path(d, "portfolio.pdf")
            src.write_text(html, encoding="utf-8")
            _run_chromium([exe, "--headless", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
                           "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                           "--disable-background-networking", f"--user-data-dir={d}/profile",
                           "--no-pdf-header-footer", f"--print-to-pdf={out}", src.as_uri()])
            if not out.exists() or out.stat().st_size == 0:
                raise RuntimeError("PDF 렌더 실패")
            return out.read_bytes()
    finally:
        _render_slot.release()


def _run_chromium(cmd: list[str]) -> None:
    """새 프로세스 그룹으로 띄우고, 시간을 넘기면 그룹째 죽인다 — Chromium이 띄운 렌더러 · GPU 프로세스까지.
    죽은 하위 프로세스는 컨테이너 init(compose init: true)이 거둔다."""
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        code = proc.wait(timeout=RENDER_TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        raise RuntimeError("Chromium 시간 초과") from None
    if code != 0:
        log.warning("PDF 렌더 실패 (exit %s)", code)


def record_export(db: Session, user: User, snapshot: dict) -> PortfolioExport:
    """만든 PDF의 스냅샷만 남긴다(결정 40). 커밋은 호출자."""
    row = PortfolioExport(user_id=user.user_id, template_version=TEMPLATE_VERSION, snapshot=snapshot,
                          data_as_of=snapshot["data_as_of"])
    db.add(row)
    return row
