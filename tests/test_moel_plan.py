"""고용노동부 「2026년도 국가기술자격 검정시행계획」(공고 제2025-412호) → data/exam/moel_plan_2026.json.

PDF 표는 글자로 바꾸면 칸이 깨져 사람이 쪽 번호를 적어 옮긴다 — 이 테스트가 옮긴 값을 지킨다(명세 listCertRounds, A7).
"""
import json
import re
from datetime import date
from pathlib import Path

import pytest

from pipeline.run import load_cert_dict

DATA = Path(__file__).resolve().parent.parent / "data"
PLAN = json.loads((DATA / "exam" / "moel_plan_2026.json").read_text(encoding="utf-8"))
ROUNDS = [(cid, r) for cid, rs in PLAN.items() for r in rs]
RANGES = ("written_reg", "written_reg_extra", "written_exam", "practical_reg", "practical_exam")


def test_certs_and_rounds_from_plan_pages():
    """KCA p.59 종목별 시행회차 · 수시검정 제2회 p.27 · 대한상의 p.31. 통신선로산업기사는 2026 계획에 없다."""
    assert {cid: [r["impl_seq"] for r in rs] for cid, rs in PLAN.items()} == {
        "kca-infosec-industrial": [1, 2, 4], "kca-infocomm-industrial": [1, 2, 4], "kca-radio-industrial": [1, 2, 4],
        "kca-radioelec-industrial": [1],
        "qnet-9772": [2], "qnet-9771": [2], "qnet-9774": [2], "qnet-9775": [2],
        "korcham-ecommerce": [1]}


def test_every_cert_is_in_dictionary():
    known = {e.get("cert_id") for e in load_cert_dict(DATA / "dict")}
    assert set(PLAN) <= known


@pytest.mark.parametrize("cid, r", ROUNDS, ids=[f"{c}-{r['impl_seq']}" for c, r in ROUNDS])
def test_round_shape_and_date_order(cid, r):
    assert r["impl_year"] == 2026 and r["qualgb"] is None and isinstance(r["page"], int), cid
    # 화면 roundName 정규식(web eventForm.ts)에 맞는 이름
    assert re.search(r"\((\d{4}년도? 제\d+회)\)", r["description"])
    for k in RANGES:
        assert r[k] is None or (len(r[k]) == 2 and r[k][0] <= r[k][1]), k
    d = {k: date.fromisoformat(r[k][0] if k in RANGES else r[k]) for k in (*RANGES, "written_pass", "practical_pass")
         if r[k]}
    assert d["written_reg"] < d["written_exam"] <= d["written_pass"]
    if r["practical_reg"]:
        assert d["written_pass"] <= d["practical_exam"] <= d["practical_pass"]
        assert d["practical_reg"] < d["practical_exam"]


def test_kca_practical_dates_differ_by_field():
    """p.57: 제1회 실기 — 전파전자통신 분야 3.28~3.30(발표 4.10), 정보보안 · 정보통신 · 무선설비 분야 4.11~4.26(발표 5.8)."""
    first = {cid: rs[0] for cid, rs in PLAN.items() if cid.startswith("kca-")}
    assert first["kca-radioelec-industrial"]["practical_exam"] == ["2026-03-28", "2026-03-30"]
    assert first["kca-radioelec-industrial"]["practical_pass"] == "2026-04-10"
    for cid in ("kca-infosec-industrial", "kca-infocomm-industrial", "kca-radio-industrial"):
        r = first[cid]
        assert (r["written_reg"], r["written_exam"], r["written_pass"]) == (
            ["2026-01-26", "2026-01-29"], ["2026-02-09", "2026-03-06"], "2026-03-13")
        assert (r["practical_reg"], r["practical_exam"], r["practical_pass"]) == (
            ["2026-03-16", "2026-03-19"], ["2026-04-11", "2026-04-26"], "2026-05-08")
    fourth = PLAN["kca-infosec-industrial"][2]
    assert (fourth["written_reg"], fourth["practical_exam"], fourth["practical_pass"]) == (
        ["2026-08-31", "2026-09-03"], ["2026-11-14", "2026-11-29"], "2026-12-18")


def test_occasional_round_written_only():
    """수시검정 제2회(p.27): 필기 접수 11.2~11.5 · 시험 11.21 · 발표 12.2, 실기는 2027 상반기 미공고 → practical_* null."""
    for cid in ("qnet-9772", "qnet-9771", "qnet-9774", "qnet-9775"):
        r = PLAN[cid][0]
        assert (r["written_reg"], r["written_exam"], r["written_pass"]) == (
            ["2026-11-02", "2026-11-05"], ["2026-11-21", "2026-11-21"], "2026-12-02")
        assert r["practical_reg"] is r["practical_exam"] is r["practical_pass"] is None
        assert r["description"] == "국가기술자격 수시검정 (2026년도 제2회)"


def test_korcham_ecommerce_round():
    """대한상의 p.31: 전자상거래관리사 1회 — 필기 5.21~5.27 · 6.13 · 7.2, 실기 9.24~9.30 · 10.17 · 11.17."""
    r = PLAN["korcham-ecommerce"][0]
    assert (r["written_reg"], r["written_exam"], r["written_pass"]) == (
        ["2026-05-21", "2026-05-27"], ["2026-06-13", "2026-06-13"], "2026-07-02")
    assert (r["practical_reg"], r["practical_exam"], r["practical_pass"]) == (
        ["2026-09-24", "2026-09-30"], ["2026-10-17", "2026-10-17"], "2026-11-17")
