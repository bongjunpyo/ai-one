from pathlib import Path

import pytest

from pipeline.sources.qnet import QnetError, parse_qual_list, parse_schedule

FIX = Path(__file__).parent / "fixtures"


def test_qual_list_to_certifications():
    certs = parse_qual_list((FIX / "qnet_list.xml").read_text())
    c = certs[0]
    assert c["cert_id"] == "qnet-2290"
    assert (c["name"], c["source"], c["kind"], c["series"]) == ("정보처리산업기사", "qnet_tech", "exam", "산업기사")
    assert (c["oblig_fld"], c["md_oblig_fld"]) == ("21", "211")


def test_professional_qualification_source():
    certs = parse_qual_list((FIX / "qnet_list.xml").read_text())
    assert certs[1]["source"] == "qnet_prof"
    assert certs[1]["md_oblig_fld"] is None


def test_schedule_dates_become_iso_ranges():
    r = parse_schedule((FIX / "qnet_schedule.xml").read_text())[0]
    assert (r["impl_year"], r["impl_seq"], r["qualgb"]) == (2027, 1, "T")
    assert r["written_reg"] == ["2027-01-13", "2027-01-16"]
    assert r["written_exam"] == ["2027-02-15", "2027-03-04"]
    assert r["practical_pass"] == "2027-06-11"


def test_schedule_without_written_phase():
    r = parse_schedule((FIX / "qnet_schedule.xml").read_text())[1]
    assert r["written_reg"] is None and r["written_pass"] is None
    assert r["practical_exam"] == ["2027-07-01", "2027-07-10"]


def test_error_result_code_raises():
    with pytest.raises(QnetError, match="22"):
        parse_schedule((FIX / "qnet_error.xml").read_text())
