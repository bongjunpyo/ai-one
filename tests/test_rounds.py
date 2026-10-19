from pipeline.rounds import merge_extra_registration, round_key

BASE = {"impl_year": 2026, "impl_seq": 3, "qualgb": "T", "description": "국가기술자격 기사 (2026년도 제3회)",
        "written_exam": ["2026-08-07", "2026-09-01"], "written_pass": "2026-09-09",
        "practical_reg": ["2026-09-21", "2026-10-19"], "practical_exam": ["2026-10-24", "2026-11-13"],
        "practical_pass": "2026-12-11"}


def test_extra_registration_merged_into_its_round():
    """Q-Net은 한 회차를 정기 접수·빈자리 추가접수 두 행으로 준다(필기 접수기간만 다름) → 한 회차로."""
    rows = [{**BASE, "written_reg": ["2026-08-01", "2026-08-02"]}, {**BASE, "written_reg": ["2026-07-20", "2026-07-23"]}]
    out = merge_extra_registration(rows)
    assert len(out) == 1
    assert out[0]["written_reg"] == ["2026-07-20", "2026-07-23"]
    assert out[0]["written_reg_extra"] == ["2026-08-01", "2026-08-02"]


def test_rows_that_differ_elsewhere_stay_apart():
    rows = [{**BASE, "written_reg": ["2026-07-20", "2026-07-23"]},
            {**BASE, "impl_seq": 2, "written_reg": ["2026-07-20", "2026-07-23"]}]
    assert [r["written_reg_extra"] for r in merge_extra_registration(rows)] == [None, None]


def test_second_window_after_exam_start_is_not_an_extra_registration():
    rows = [{**BASE, "written_reg": ["2026-07-20", "2026-07-23"]}, {**BASE, "written_reg": ["2026-08-10", "2026-08-12"]}]
    assert len(merge_extra_registration(rows)) == 2


def test_three_rows_left_as_they_are():
    rows = [{**BASE, "written_reg": [f"2026-07-0{d}", f"2026-07-0{d}"]} for d in (1, 3, 5)]
    assert len(merge_extra_registration(rows)) == 3


def test_cert_round_key_survives_date_corrections():
    a = {**BASE, "written_reg": ["2026-07-20", "2026-07-23"], "written_reg_extra": None}
    b = {**a, "written_pass": "2026-09-10"}
    assert round_key("qnet-2290", a) == round_key("qnet-2290", b)      # 종목 회차는 정체성(종목·연도·회차)으로
    assert round_key(None, a) != round_key(None, b)                      # 등급 단위 행은 같은 회차에 여러 시험 → 내용 전체
