from pipeline.certs import build_index
from pipeline.report import build_report

DEPTS = [
    {"dept_id": "mjc-itc", "years": 3, "certificates": ["토익(TOEIC)", "알수없는자격"],
     "courses": [{"course_id": "mjc-itc-a", "category": "전공", "credits": 3, "year": 1, "semester": 1},
                 {"course_id": "mjc-itc-b", "category": "교양", "credits": 2, "year": 1, "semester": 2}]},
    {"dept_id": "mjc-tax", "years": 2, "certificates": ["• TOEIC"],
     "courses": [{"course_id": "mjc-tax-a", "category": "전공", "credits": 3, "year": 3, "semester": 1}]},
]
INDEX = build_index([{"cert_id": "lang-toeic", "name": "TOEIC", "aliases": ["토익"]}])


def test_counts_courses_by_category():
    r = build_report(DEPTS, INDEX)
    assert r["courses"] == {"total": 3, "by_category": {"전공": 2, "교양": 1}}


def test_cert_resolution_rate_uses_unique_strings():
    r = build_report(DEPTS, INDEX)["certificates"]
    assert (r["unique_strings"], r["resolved"], r["unresolved"]) == (3, 2, 1)
    assert r["unresolved_top"] == [{"raw": "알수없는자격", "depts": 1}]


def test_validation_issues_listed_per_dept():
    r = build_report(DEPTS, INDEX)
    assert r["issues"] == {"mjc-tax": ["year out of range: mjc-tax-a (3)"]}
