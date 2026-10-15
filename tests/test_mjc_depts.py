from pipeline.sources.mjc_depts import convert_dept, validate_dept

SRC = {
    "dept_id": "itc", "dept_name": "정보통신공학과", "faculty_type_code": "A08", "years": 3,
    "courses": [
        {"course_id": "itc-인터넷프로그래밍", "name": "인터넷프로그래밍", "year": 1, "semester": 1,
         "credits": 3, "category": "전공", "required": False, "talent_type": "x", "ncs": True,
         "field_based": False},
    ],
    "certificates": ["정보처리 산업기사", "토익(TOEIC)"], "careers": ["웹프로그래머"],
    "talent_types": ["시스템응용SW개발엔지니어"], "source_url": "https://www.mjc.ac.kr/x",
}


def test_ids_get_school_prefix():
    d = convert_dept(SRC, "mjc", 2026)
    assert d["dept_id"] == "mjc-itc"
    assert d["courses"][0]["course_id"] == "mjc-itc-인터넷프로그래밍"


def test_school_and_curriculum_year_recorded():
    d = convert_dept(SRC, "mjc", 2026)
    assert (d["school_id"], d["curriculum_entry_year"]) == ("mjc", 2026)


def test_course_name_norm_added():
    assert convert_dept(SRC, "mjc", 2026)["courses"][0]["name_norm"] == "인터넷프로그래밍"


def test_source_not_mutated():
    convert_dept(SRC, "mjc", 2026)
    assert SRC["dept_id"] == "itc"


def test_valid_dept_has_no_issues():
    assert validate_dept(convert_dept(SRC, "mjc", 2026)) == []


def test_semester_out_of_range_reported():
    d = convert_dept(SRC, "mjc", 2026)
    d["courses"][0]["semester"] = 3
    assert any("semester" in i for i in validate_dept(d))


def test_year_beyond_dept_years_reported():
    d = convert_dept(SRC, "mjc", 2026)
    d["courses"][0]["year"] = 4
    assert any("year" in i for i in validate_dept(d))


def test_duplicate_course_id_reported():
    d = convert_dept(SRC, "mjc", 2026)
    d["courses"].append(dict(d["courses"][0]))
    assert any("duplicate" in i for i in validate_dept(d))
