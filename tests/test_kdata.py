"""한국데이터산업진흥원 데이터자격검정 시험일정 파일(공공데이터포털 15062838, CP949 CSV) → 회차."""
import pytest

from pipeline.sources.kdata import KDataError, parse_schedule, read_csv

HEAD = "순번,시험명,시험구분,회차,시험일,시험시작시간,접수시작일,접수마감일,시험장소,합격자발표일,시험유형\n"


def _csv(tmp_path, *lines):
    p = tmp_path / "kdata.csv"
    p.write_bytes((HEAD + "\n".join(lines) + "\n").encode("cp949"))
    return p


def test_written_and_practical_rows_become_one_round(tmp_path):
    # ADP는 같은 회차가 필기 · 실기 두 행이고 시험명 표기도 다르다("데이터분석" / "데이터 분석")
    rows = read_csv(_csv(tmp_path,
        "1,데이터분석 전문가(ADP)-필기,일반검정,37,2026-08-08,10:00:00,2026-07-06,2026-07-10,전국,2026-09-04,필기",
        "2,데이터 분석 전문가(ADP)-실기,일반검정,37,2026-10-17,10:00:00,2026-09-14,2026-09-18,전국,2026-11-13,실기"))
    assert parse_schedule(rows, 2026) == {"kdata-adp": [{
        "impl_year": 2026, "impl_seq": 37, "qualgb": None, "description": "데이터분석 전문가(ADP) (2026년 제37회)",
        "written_reg": ["2026-07-06", "2026-07-10"], "written_reg_extra": None,
        "written_exam": ["2026-08-08", "2026-08-08"], "written_pass": "2026-09-04",
        "practical_reg": ["2026-09-14", "2026-09-18"], "practical_exam": ["2026-10-17", "2026-10-17"],
        "practical_pass": "2026-11-13"}]}


def test_single_phase_exam_fills_written_only(tmp_path):
    rows = read_csv(_csv(tmp_path,
        "1,데이터분석 준전문가(ADsP),일반검정,51,2026-10-31,10:00:00,2026-09-28,2026-10-02,전국,2026-11-20,필기"))
    r = parse_schedule(rows, 2026)["kdata-adsp"][0]
    assert (r["written_reg"], r["written_exam"], r["written_pass"]) == (
        ["2026-09-28", "2026-10-02"], ["2026-10-31", "2026-10-31"], "2026-11-20")
    assert r["practical_reg"] is r["practical_exam"] is r["practical_pass"] is None


@pytest.mark.parametrize("name, cert_id", [
    ("ADsP(국가공인 데이터분석 준전문가)", "kdata-adsp"),     # 옛 표기
    ("데이터분석 준전문가(ADsP)", "kdata-adsp"),
    ("ADP(국가공인 데이터분석 전문가)", "kdata-adp"),
    ("SQLP(국가공인 SQL 전문가)", "kdata-sqlp"),
    ("SQL 개발자(SQLD)", "kdata-sqld"),
    ("DAP(국가공인 데이터아키텍처 전문가)", "kdata-dap"),
    ("데이터아키텍처 준전문가(DAsP)", "kdata-dasp"),          # DAP와 섞이면 안 됨
    ("국가기술 빅데이터분석기사", "kdata-bigdata"),
    ("빅데이터분석기사-실기", "kdata-bigdata"),
])
def test_exam_names_map_to_cert_ids(tmp_path, name, cert_id):
    rows = read_csv(_csv(tmp_path, f"1,{name},일반검정,1,2026-03-07,10:00:00,2026-02-02,2026-02-06,전국,2026-03-27,"
                                   f"{'실기' if '실기' in name else '필기'}"))
    assert list(parse_schedule(rows, 2026)) == [cert_id]


def test_only_general_exams_of_the_year(tmp_path):
    # 특별검정 · 전환검정은 일반 응시자가 고를 회차가 아니고, 옛 연도는 회차 번호가 겹친다
    rows = read_csv(_csv(tmp_path,
        "1,SQL 개발자(SQLD),일반검정,63,2026-11-14,10:00:00,2026-10-12,2026-10-16,전국,2026-12-04,필기",
        "2,SQL 개발자(SQLD),특별검정,63,2026-11-14,10:00:00,2026-10-12,2026-10-16,전국,2026-12-04,필기",
        "3,SQL 개발자(SQLD),전환검정,9,2026-11-14,10:00:00,2026-10-12,2026-10-16,전국,2026-12-04,필기",
        "4,SQLD(국가공인 SQL 개발자),일반검정,63,2019-11-14,10:00:00,2019-10-12,2019-10-16,전국,2019-12-04,필기"))
    assert [r["impl_seq"] for r in parse_schedule(rows, 2026)["kdata-sqld"]] == [63]


def test_rounds_sorted_by_seq(tmp_path):
    rows = read_csv(_csv(tmp_path,
        "1,SQL 개발자(SQLD),일반검정,61,2026-05-31,10:00:00,2026-04-27,2026-05-01,전국,2026-06-19,필기",
        "2,SQL 개발자(SQLD),일반검정,60,2026-03-07,10:00:00,2026-02-02,2026-02-06,전국,2026-03-27,필기"))
    assert [r["impl_seq"] for r in parse_schedule(rows, 2026)["kdata-sqld"]] == [60, 61]


def test_unknown_exam_name_stops(tmp_path):
    rows = read_csv(_csv(tmp_path,
        "1,데이터거버넌스 전문가,일반검정,1,2026-03-07,10:00:00,2026-02-02,2026-02-06,전국,2026-03-27,필기"))
    with pytest.raises(KDataError, match="데이터거버넌스 전문가"):
        parse_schedule(rows, 2026)


def test_same_phase_twice_in_a_round_stops(tmp_path):
    rows = read_csv(_csv(tmp_path,
        "1,SQL 개발자(SQLD),일반검정,60,2026-03-07,10:00:00,2026-02-02,2026-02-06,전국,2026-03-27,필기",
        "2,SQL 개발자(SQLD),일반검정,60,2026-03-14,10:00:00,2026-02-02,2026-02-06,전국,2026-03-27,필기"))
    with pytest.raises(KDataError, match="60"):
        parse_schedule(rows, 2026)
