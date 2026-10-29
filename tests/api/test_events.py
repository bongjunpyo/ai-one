"""BE-08 /me/events 4경로 — 계획서 BE-08 테스트 표 + 명세 보충(#65): kind는 days에도 · round_id는 cert_id와 함께 · 수정은 같은 규칙.

회차는 적재 데이터의 정보처리산업기사(qnet-2290) 2026년 회차를 쓴다 — 3회 실기 시험 2026-10-24 ~ 11-13.
"""

import pytest
from sqlalchemy import select

from server.db.models import ExamRound
from tests.api.conftest import schema_required, signup_and_login

E = "/api/v1/me/events"
CERT = "qnet-2290"          # 정보처리산업기사


def err(r):
    return r.json()["error"]


@pytest.fixture
def me(client, db):
    return signup_and_login(client)


@pytest.fixture
def rounds(db) -> dict[int, int]:
    """정보처리산업기사 2026년 회차 → round_id."""
    rows = db.scalars(select(ExamRound).where(ExamRound.cert_id == CERT, ExamRound.impl_year == 2026))
    return {r.impl_seq: r.round_id for r in rows}


def other_round(db) -> int:
    """정보처리산업기사의 회차가 아닌 아무 회차."""
    return db.scalar(select(ExamRound.round_id).where(ExamRound.cert_id.is_not(None), ExamRound.cert_id != CERT).limit(1))


def create(client, **body):
    return client.post(E, json=body)


def listing(client, frm, to, kind=None):
    q = {"from": frm, "to": to} | ({"kind": kind} if kind else {})
    return client.get(E, params=q)


# ── 로그인 ───────────────────────────────────────────────

def test_requires_login(client, db):
    assert client.get(E, params={"from": "2026-11-01", "to": "2026-11-30"}).status_code == 401
    assert create(client, kind="project", title="x", key_date="2026-11-01").status_code == 401
    assert client.patch(f"{E}/1", json={"memo": "x"}).status_code == 401
    assert client.delete(f"{E}/1").status_code == 401


# ── POST ────────────────────────────────────────────────

def test_create_cert_event_with_round_fills_key_date(client, me, rounds):
    r = create(client, kind="cert", cert_id=CERT, round_id=rounds[3], round_phase="practical",
               period={"start": "2026-10-19", "end": "2026-11-13"}, memo="실기 기출 3회독")
    assert r.status_code == 201, r.text
    e = r.json()
    assert set(e) >= schema_required("Event")
    assert e["kind"] == "cert" and e["title"] == "정보처리산업기사 준비"
    assert e["cert"] == {"cert_id": CERT, "name": "정보처리산업기사", "grade": "산업기사", "kind": "exam",
                         "source": "qnet_tech"}
    assert e["round"] == {"round_id": rounds[3], "label": "국가기술자격 기사 (2026년도 제3회)", "phase": "practical"}
    assert e["period"] == {"start": "2026-10-19", "end": "2026-11-13"}
    assert e["key_date"] == "2026-10-24" and e["memo"] == "실기 기출 3회독"
    assert e["created_at"] and e["updated_at"]


def test_create_cert_key_date_inside_round_kept(client, me, rounds):
    r = create(client, kind="cert", cert_id=CERT, round_id=rounds[3], round_phase="practical", key_date="2026-11-13")
    assert r.status_code == 201 and r.json()["key_date"] == "2026-11-13"


def test_key_date_outside_round_400(client, me, rounds):
    r = create(client, kind="cert", cert_id=CERT, round_id=rounds[3], round_phase="practical", key_date="2026-11-14")
    assert r.status_code == 400 and err(r)["code"] == "DATE_OUTSIDE_ROUND"


def test_round_not_of_cert_400(client, me, db):
    r = create(client, kind="cert", cert_id=CERT, round_id=other_round(db), round_phase="written",
               key_date="2026-11-01")
    assert r.status_code == 400 and err(r)["code"] == "INVALID_ROUND"


def test_round_without_cert_400(client, me, rounds):
    r = create(client, kind="cert", title="직접 입력", round_id=rounds[3], round_phase="practical")
    assert r.status_code == 400 and err(r)["code"] == "INVALID_ROUND"


def test_round_without_phase_fields_error(client, me, rounds):
    r = create(client, kind="cert", cert_id=CERT, round_id=rounds[3], key_date="2026-10-24")
    assert r.status_code == 400 and err(r)["fields"] == {"round_phase": "회차를 고르면 필기/실기를 정해 주세요."}


def test_unknown_cert_400(client, me):
    r = create(client, kind="cert", cert_id="qnet-0000", key_date="2026-11-01")
    assert r.status_code == 400 and err(r)["code"] == "INVALID_CERT"


def test_cert_without_cert_or_title_fields_error(client, me):
    r = create(client, kind="cert", key_date="2026-11-01")
    assert r.status_code == 400 and err(r)["fields"] == {"title": "자격증을 고르거나 이름을 적어 주세요."}


def test_cert_with_title_only(client, me):
    r = create(client, kind="cert", title="  토익 900  ", key_date="2026-11-29")
    assert r.status_code == 201
    e = r.json()
    assert e["title"] == "토익 900" and e["cert"] is None and e["round"] is None and e["period"] is None


def test_project_without_title_fields_error(client, me):
    r = create(client, kind="project", title="  ", period={"start": "2026-11-01", "end": "2026-11-10"})
    assert r.status_code == 400
    assert err(r)["code"] == "VALIDATION_FAILED" and err(r)["fields"] == {"title": "프로젝트 이름을 적어 주세요."}


def test_requires_period_or_key_date(client, me):
    r = create(client, kind="project", title="캡스톤")
    assert r.status_code == 400 and err(r)["fields"] == {"period": "기간이나 날짜 중 하나는 필요해요."}


def test_period_end_before_start_fields_error(client, me):
    r = create(client, kind="project", title="캡스톤", period={"start": "2026-11-10", "end": "2026-11-09"})
    assert r.status_code == 400 and err(r)["fields"] == {"period.end": "종료일이 시작일보다 빠릅니다."}


def test_project_with_cert_id_400(client, me):
    r = create(client, kind="project", title="캡스톤", cert_id=CERT, key_date="2026-11-06")
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED"


def test_title_and_memo_length_limits(client, me):
    r = create(client, kind="project", title="가" * 61, key_date="2026-11-06")
    assert r.status_code == 400 and "title" in err(r)["fields"]
    r = create(client, kind="project", title="캡스톤", key_date="2026-11-06", memo="가" * 501)
    assert r.status_code == 400 and "memo" in err(r)["fields"]


# ── GET ─────────────────────────────────────────────────

def test_list_overlap_edges(client, me):
    def project(title, start=None, end=None, key=None):
        body = {"kind": "project", "title": title} | ({"period": {"start": start, "end": end}} if start else {})
        assert create(client, **body, **({"key_date": key} if key else {})).status_code == 201

    project("전날 끝", "2026-10-20", "2026-10-31")        # from 하루 전에 끝 → 빠짐
    project("첫날 끝", "2026-10-20", "2026-11-01")        # from에 끝 → 포함
    project("마지막날 시작", "2026-11-30", "2026-12-10")  # to에 시작 → 포함
    project("다음날 시작", "2026-12-01", "2026-12-10")    # to 다음날 → 빠짐
    project("마감만", key="2026-11-30")                    # key_date가 to → 포함
    project("마감만 밖", key="2026-12-01")                 # 빠짐
    r = listing(client, "2026-11-01", "2026-11-30")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["from"] == "2026-11-01" and body["to"] == "2026-11-30"
    assert [e["title"] for e in body["events"]] == ["첫날 끝", "마지막날 시작", "마감만"]   # period.start 또는 key_date 순
    days = {d["date"]: d for d in body["days"]}
    assert len(body["days"]) == 30 and set(body["days"][0]) == schema_required("DayLoad")
    assert days["2026-11-01"]["load"] == 1 and days["2026-11-02"]["load"] == 0
    assert days["2026-11-30"] == {"date": "2026-11-30", "load": 1, "level": 1, "key_dates": 1}


def test_kind_filter_applies_to_days(client, me):
    create(client, kind="project", title="캡스톤", period={"start": "2026-11-16", "end": "2026-11-20"})
    create(client, kind="cert", title="토익", period={"start": "2026-11-10", "end": "2026-11-20"}, key_date="2026-11-22")
    every = {d["date"]: d for d in listing(client, "2026-11-01", "2026-11-30").json()["days"]}
    assert every["2026-11-18"]["load"] == 2 and every["2026-11-22"]["key_dates"] == 1
    r = listing(client, "2026-11-01", "2026-11-30", kind="project").json()
    assert [e["title"] for e in r["events"]] == ["캡스톤"]
    days = {d["date"]: d for d in r["days"]}
    assert days["2026-11-18"]["load"] == 1 and days["2026-11-12"]["load"] == 0 and days["2026-11-22"]["key_dates"] == 0


def test_list_range_too_long_400(client, me):
    assert listing(client, "2026-10-01", "2027-01-01").status_code == 200            # to − from = 92일
    r = listing(client, "2026-10-01", "2027-01-02")
    assert r.status_code == 400 and err(r)["code"] == "RANGE_TOO_LONG"
    r = listing(client, "2026-11-02", "2026-11-01")
    assert r.status_code == 400 and err(r)["fields"] == {"to": "기간을 확인해 주세요."}
    r = client.get(E, params={"to": "2026-11-01"})
    assert r.status_code == 400 and "from" in err(r)["fields"]


def test_list_only_mine(client, me, app):
    create(client, kind="project", title="내 것", key_date="2026-11-06")
    from fastapi.testclient import TestClient
    with TestClient(app) as other:
        signup_and_login(other, email="t2@mjc.ac.kr")
        assert listing(other, "2026-11-01", "2026-11-30").json()["events"] == []


# ── PATCH ───────────────────────────────────────────────

def test_patch_memo_null_clears(client, me):
    e = create(client, kind="project", title="캡스톤", key_date="2026-11-06", memo="발표 자료").json()
    r = client.patch(f"{E}/{e['event_id']}", json={"memo": None})
    assert r.status_code == 200 and r.json()["memo"] is None
    assert r.json()["title"] == "캡스톤" and r.json()["key_date"] == "2026-11-06"


def test_patch_revalidates_merged_event(client, me):
    e = create(client, kind="project", title="캡스톤", period={"start": "2026-11-01", "end": "2026-11-10"}).json()
    r = client.patch(f"{E}/{e['event_id']}", json={"period": None})
    assert r.status_code == 400 and err(r)["fields"] == {"period": "기간이나 날짜 중 하나는 필요해요."}
    r = client.patch(f"{E}/{e['event_id']}", json={"period": {"start": "2026-11-05", "end": "2026-11-04"}})
    assert r.status_code == 400 and err(r)["fields"] == {"period.end": "종료일이 시작일보다 빠릅니다."}


def test_patch_round_change_refills_key_date(client, me, rounds):
    e = create(client, kind="cert", cert_id=CERT, round_id=rounds[3], round_phase="practical").json()
    assert e["key_date"] == "2026-10-24"
    r = client.patch(f"{E}/{e['event_id']}", json={"round_phase": "written"})
    assert r.status_code == 200 and r.json()["key_date"] == "2026-08-07"
    assert r.json()["round"]["phase"] == "written"
    r = client.patch(f"{E}/{e['event_id']}", json={"round_id": rounds[3], "round_phase": "practical",
                                                    "key_date": "2026-11-14"})
    assert r.status_code == 400 and err(r)["code"] == "DATE_OUTSIDE_ROUND"


def test_patch_memo_keeps_round_key_date(client, me, rounds):
    e = create(client, kind="cert", cert_id=CERT, round_id=rounds[3], round_phase="practical",
               key_date="2026-11-01").json()
    r = client.patch(f"{E}/{e['event_id']}", json={"memo": "2주 남음"})
    assert r.status_code == 200 and r.json()["key_date"] == "2026-11-01"


def test_patch_kind_or_empty_body_400(client, me):
    e = create(client, kind="project", title="캡스톤", key_date="2026-11-06").json()
    assert client.patch(f"{E}/{e['event_id']}", json={"kind": "cert"}).status_code == 400
    assert client.patch(f"{E}/{e['event_id']}", json={}).status_code == 400


def test_patch_project_with_cert_400(client, me):
    e = create(client, kind="project", title="캡스톤", key_date="2026-11-06").json()
    r = client.patch(f"{E}/{e['event_id']}", json={"cert_id": CERT})
    assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED"


# ── DELETE · 남의 일정 ──────────────────────────────────

def test_delete_own_event_204(client, me):
    e = create(client, kind="project", title="캡스톤", key_date="2026-11-06").json()
    assert client.delete(f"{E}/{e['event_id']}").status_code == 204
    assert listing(client, "2026-11-01", "2026-11-30").json()["events"] == []
    assert client.delete(f"{E}/{e['event_id']}").status_code == 404


def test_delete_other_users_event_404(client, me, app):
    e = create(client, kind="project", title="캡스톤", key_date="2026-11-06").json()
    from fastapi.testclient import TestClient
    with TestClient(app) as other:
        signup_and_login(other, email="t2@mjc.ac.kr")
        assert other.patch(f"{E}/{e['event_id']}", json={"memo": "x"}).status_code == 404
        assert other.delete(f"{E}/{e['event_id']}").status_code == 404
    assert listing(client, "2026-11-01", "2026-11-30").json()["events"][0]["memo"] is None
