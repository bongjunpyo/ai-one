"""BE-06 /depts · /jobs · /roadmap — 계획서 BE-06 표 (수치는 개발 DB에서 확인) + 학기 범위 errata."""

import pytest
from sqlalchemy import func, select, text

from server.db.models import Department
from tests.api.conftest import schema_required, signup_and_login

D = "/api/v1/depts"
SW = "시스템응용SW개발엔지니어"


def err(r):
    return r.json()["error"]


@pytest.fixture
def me(client, db):
    return signup_and_login(client)          # mjc-itc · 2026


def course(rm, name):
    return next(c for t in rm["terms"] for c in t["courses"] if c["name"] == name)


# ── /depts ───────────────────────────────────────────────

def test_depts_requires_login(client, db):
    assert client.get(D).status_code == 401


def test_depts_only_my_school(client, me, db):
    db.execute(text("INSERT INTO schools (school_id, name, school_type, email_domains) "
                    "VALUES ('zz-test', '다른대학', 'junior_college', ARRAY['zz.ac.kr'])"))
    db.execute(text("INSERT INTO departments (dept_id, school_id, name, program, years) "
                    "VALUES ('zz-x', 'zz-test', '다른학과', 'regular', 2)"))
    db.commit()
    try:
        items = client.get(D).json()["items"]
        n = db.scalar(select(func.count()).select_from(Department).where(Department.school_id == "mjc"))
        assert len(items) == n and "zz-x" not in {d["dept_id"] for d in items}
        assert client.get(f"{D}/zz-x/roadmap").status_code == 404           # test_roadmap_other_school_dept_404
        assert client.get(f"{D}/zz-x/jobs").status_code == 404
    finally:
        db.execute(text("DELETE FROM departments WHERE dept_id = 'zz-x'"))
        db.execute(text("DELETE FROM schools WHERE school_id = 'zz-test'"))
        db.commit()


def test_depts_program_filter(client, me):
    items = client.get(D, params={"program": "advanced"}).json()["items"]
    assert items and {d["program"] for d in items} == {"advanced"}
    assert client.get(D, params={"program": "x"}).status_code == 400


def test_depts_sorted_by_program_then_ganada(client, me):
    # DB 정렬 규칙(en_US.utf8)에 맡기면 한글이 대략 글자 수 순으로 섞였다 (10-26 INT-1에서 발견)
    rank = {"regular": 0, "advanced": 1, "contract": 2}
    keys = [(rank.get(d["program"], 9), d["name"]) for d in client.get(D).json()["items"]]
    assert keys == sorted(keys)                    # Python 문자열 비교 = 유니코드 순 = 가나다



def test_depts_have_every_required_dept_field(client, me):
    """10-27 INT: years_by_entry_year가 빠져 가입 화면이 입학년도 고르면 깨졌다 — 명세 required를 전부 낸다."""
    need = schema_required("Dept")
    for d in client.get(D).json()["items"]:
        assert need <= set(d), (d["dept_id"], need - set(d))


def test_years_by_entry_year_is_max_of_years_and_curriculum(client, me):
    """C31: 입학년도별 학년 수 = max(수업연한, 그 교육과정 과목의 최대 학년)."""
    items = {d["dept_id"]: d for d in client.get(D).json()["items"]}
    for d in items.values():
        assert list(d["years_by_entry_year"]) == [str(y) for y in d["entry_years"]], d["dept_id"]
        assert all(n >= d["years"] for n in d["years_by_entry_year"].values()), d["dept_id"]
    drone, game = items["mjc-droneinfo"], items["mjc-swcontent"]
    assert (drone["years"], drone["years_by_entry_year"]["2024"], drone["years_by_entry_year"]["2026"]) == (2, 3, 2)
    assert (game["years"], game["years_by_entry_year"]["2024"]) == (3, 3)     # 교육과정 2학년까지여도 수업연한 3

# ── /jobs ────────────────────────────────────────────────

def test_jobs_itc_default_my_entry_year(client, me):
    r = client.get(f"{D}/mjc-itc/jobs")
    assert r.status_code == 200 and r.json()["entry_year"] == 2026
    assert [j["job_key"] for j in r.json()["items"]][0] == SW
    assert client.get(f"{D}/mjc-itc/jobs", params={"entry_year": 2023}).status_code == 400


def test_unknown_dept_404(client, me):
    assert client.get(f"{D}/nope/roadmap").status_code == 404


# ── /roadmap ─────────────────────────────────────────────

def test_roadmap_3y_has_6_terms_in_order(client, me):
    rm = client.get(f"{D}/mjc-itc/roadmap").json()
    assert [t["term"] for t in rm["terms"]] == ["1-1", "1-2", "2-1", "2-2", "3-1", "3-2"]
    assert rm["dept"]["dept_id"] == "mjc-itc" and rm["available_entry_years"] == [2024, 2025, 2026]
    assert rm["data_as_of"]["curriculum_title"] and rm["job"] is None
    # 학기 미정 = 2026 교양 교육과정표의 공통 교양 75과목(DATA-05) − 컴퓨터활용기초(C43) = 74
    # — 지정 교양필수 두 과목(결정 13 · BE-09) 포함
    # + 통합전공교과 13과목(일반선택, jp 수강신청내역서 11-15 · 수강신청 시스템 전체조회 11-17 · 2026-1 교양 시간표)
    names = {c["name"] for c in rm["unscheduled"] if c["category"] == "교양"}
    assert len(names) == 74 and {"성경과삶", "인성채플", "의사소통능력"} <= names
    assert {c["category"] for c in rm["unscheduled"]} == {"교양", "일반선택"}
    opens = [c for c in rm["unscheduled"] if c["category"] == "일반선택"]
    assert len(opens) == 13 and rm["unscheduled"][-13:] == opens and all(c["liberal"] is None for c in opens)
    assert next(c for c in opens if c["name"] == "디자인씽킹")["offered_semesters"] == [2]


def test_roadmap_advanced_1y_has_2_terms(client, me):
    rm = client.get(f"{D}/mjc-adv-itc/roadmap").json()
    assert [t["term"] for t in rm["terms"]] == ["1-1", "1-2"]


def test_roadmap_itc_1_2_credits_15_job_credits_6(client, me):
    rm = client.get(f"{D}/mjc-itc/roadmap", params={"job": SW}).json()
    t = next(t for t in rm["terms"] if t["term"] == "1-2")
    assert (t["credits"], t["job_credits"]) == (17, 6)            # 전공 15 + 학과 교양 「기술변화대응력」 2 (DATA-05)
    assert rm["job"]["job_key"] == SW


def test_roadmap_job_match_flags(client, me):
    rm = client.get(f"{D}/mjc-itc/roadmap", params={"job": "시스템 응용 SW개발 엔지니어"}).json()   # 공백도 job_key로
    assert course(rm, "C언어I")["job_match"] is True
    assert course(rm, "데이터통신")["job_match"] is False
    no_job = client.get(f"{D}/mjc-itc/roadmap").json()
    assert all(not c["job_match"] for t in no_job["terms"] for c in t["courses"])


def test_roadmap_c언어1_helps_qnet_2290_core(client, me):
    helps = course(client.get(f"{D}/mjc-itc/roadmap").json(), "C언어I")["helps"]
    h = next(h for h in helps if h["cert_id"] == "qnet-2290" and h["phase"] == "written")
    assert (h["subject_name"], h["strength"], h["confidence"]) == ("프로그래밍언어 활용", "core", "estimated")
    # 같은 자격 안에서는 필기가 실기보다 먼저
    phases = [x["phase"] for x in helps if x["cert_id"] == "qnet-2290"]
    assert phases == sorted(phases, key=["written", "practical", "section", "required_course"].index)


def test_roadmap_advanced_helps_use_gisa(client, me):
    """C37 — 전공심화 정보통신 로드맵의 '도움이 되는 자격증'은 정보처리기사 시험과목, 정보처리산업기사는 없다."""
    rm = client.get(f"{D}/mjc-adv-itc/roadmap").json()
    helps = {h["cert_id"] for t in rm["terms"] for c in t["courses"] for h in c["helps"]}
    assert "qnet-1320" in helps and "qnet-2290" not in helps


def test_roadmap_invalid_job_400(client, me):
    r = client.get(f"{D}/mjc-itc/roadmap", params={"job": "없는직무"})
    assert r.status_code == 400 and err(r)["code"] == "INVALID_JOB"


def test_roadmap_entry_year_2027_falls_back_to_2026(client, me):
    assert client.get(f"{D}/mjc-itc/roadmap", params={"entry_year": 2027}).json()["entry_year"] == 2026
    r = client.get(f"{D}/mjc-itc/roadmap", params={"entry_year": 2023})
    assert r.status_code == 400 and err(r)["code"] == "INVALID_ENTRY_YEAR"


def test_roadmap_my_status_only_for_my_dept(client, me, db):
    c_id = course(client.get(f"{D}/mjc-itc/roadmap").json(), "C언어I")["course_id"]
    db.execute(text("INSERT INTO user_courses (user_id, course_id, status) VALUES (:u, :c, 'completed')"),
               {"u": me["user_id"], "c": c_id})
    db.commit()
    assert course(client.get(f"{D}/mjc-itc/roadmap").json(), "C언어I")["my_status"] == "completed"
    other = client.get(f"{D}/mjc-adv-itc/roadmap").json()
    assert all(c["my_status"] is None for t in other["terms"] for c in t["courses"])


def test_roadmap_terms_cover_curriculum_years(client, me):
    """errata 10-26: 드론정보 2024 교육과정은 3학년 과목 8개 — 수업연한(2)으로 자르지 않고 3-2까지."""
    old = client.get(f"{D}/mjc-droneinfo/roadmap", params={"entry_year": 2024}).json()
    assert [t["term"] for t in old["terms"]][-1] == "3-2"
    assert sum(len(t["courses"]) for t in old["terms"] if t["year"] == 3) == 8
    new = client.get(f"{D}/mjc-droneinfo/roadmap", params={"entry_year": 2026}).json()
    assert [t["term"] for t in new["terms"]][-1] == "2-2"



def test_roadmap_dept_has_required_fields(client, me):
    rm = client.get(f"{D}/mjc-droneinfo/roadmap", params={"entry_year": 2024}).json()
    assert schema_required("Dept") <= set(rm["dept"])
    assert rm["dept"]["years_by_entry_year"]["2024"] == 3 == int(rm["terms"][-1]["term"][0])   # 학기 범위와 같은 값

def test_roadmap_course_shape_and_order(client, me):
    rm = client.get(f"{D}/mjc-itc/roadmap").json()
    keys = {"course_id", "name", "credits", "category", "session", "offered_semesters", "theory_hours", "practice_hours",
            "ncs", "field_based", "talent_type", "job_match", "description", "my_status", "liberal", "helps"}
    order = {"전공": 0, "교양": 1, "일반선택": 2, "교직": 3}
    for t in rm["terms"]:
        assert all(set(c) == keys for c in t["courses"])
        ranks = [(order.get(c["category"], 9), c["name"]) for c in t["courses"]]
        assert ranks == sorted(ranks)
        assert t["credits"] == sum(c["credits"] or 0 for c in t["courses"])


def test_roadmap_unscheduled_liberal_groups_in_order(client, me):
    """C43 — 학기 미정 교양은 교양필수 → 대면 → 원격 → 교양표 밖 순, 같은 묶음은 이름순. 학점교류 · 다른 과정 전용은 없다."""
    un = client.get(f"{D}/mjc-itc/roadmap").json()["unscheduled"]
    order = {"전공": 0, "교양": 1, "일반선택": 2, "교직": 3}

    def group(c):
        lib = c["liberal"]
        return 3 if lib is None else 0 if lib["mandatory"] else 2 if lib["remote"] else 1
    ranks = [(order.get(c["category"], 9), group(c) if c["category"] == "교양" else 0, c["name"]) for c in un]
    assert ranks == sorted(ranks)
    assert [c["name"] for c in un[:2]] == ["성경과삶", "인성채플"]
    names = {c["name"]: c for c in un}
    assert "컴퓨터활용기초" not in names and sum(c["category"] == "교양" for c in un) == 74
    assert names["TOPIK한국어활용"]["liberal"]["note"] == "외국인 전용"
    assert names["테마중국어"]["liberal"]["note"].startswith("수강신청 묶음 이름 「생활중국어Ⅰ」(2과목 · 2학점)")   # C45 ⑤
    assert not any("활용능력Ⅰ" in c["name"] or "생활중국어Ⅰ" in c["name"] for c in un)        # 묶음은 과목으로 넣지 않는다
    assert all(set(c["offered_semesters"]) <= {1, 2} for c in un)
    assert names["취업전략과사회진출"]["offered_semesters"] == [2]
