"""BE-07 자격증 카드 · 상세 · 회차 · 검색 — 계획서 BE-07 표 + 10-27 jp 결정.

기준일 2026-10-18(conftest TODAY). 수치는 개발 DB(pipeline.load)에서 확인했다.
10-27 결정: ① 해석 못 한 학과 안내 자격 = 웹마스터전문가(ESDP는 이제 private-esdp로 해석됨)
② 빈자리 추가접수 기간도 접수 중(C29) ③ /certs* 쿠키가 없거나 깨졌으면 비로그인
④ 요건 요약이 없는 등급은 상황별 대체 문구 ⑤ upcoming = 필기·추가·실기 접수 중 하나라도 마감 전
"""

from datetime import date
from types import SimpleNamespace

import pytest
import yaml
from sqlalchemy import text
from sqlalchemy.dialects.postgresql import Range

from server.services.rounds import next_round, round_status, to_range
from tests.api.conftest import ROOT, TODAY, signup_and_login

D = "/api/v1/depts"
C = "/api/v1/certs"
SW = "시스템응용SW개발엔지니어"
ITC = "mjc-itc"


def rng(a: str, b: str) -> Range:
    """양 끝 포함 날짜 → DB와 같은 [a, b+1) 범위."""
    from datetime import timedelta
    return Range(date.fromisoformat(a), date.fromisoformat(b) + timedelta(days=1), bounds="[)")


def rnd(round_id=1, written_reg=None, written_reg_extra=None, written_exam=None, practical_reg=None,
        practical_exam=None, label="국가기술자격 기사 (2026년도 제3회)"):
    return SimpleNamespace(round_id=round_id, description=label, impl_year=2026, impl_seq=3,
                           written_reg=written_reg, written_reg_extra=written_reg_extra, written_exam=written_exam,
                           written_pass=None, practical_reg=practical_reg, practical_exam=practical_exam,
                           practical_pass=None)


@pytest.fixture
def me(client, db):
    return signup_and_login(client)          # mjc-itc · 2026


def cards(client, **params):
    r = client.get(f"{D}/{ITC}/certs", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def card(body, cert_id=None, raw=None):
    return next(c for c in body["items"] if (cert_id and c["cert_id"] == cert_id) or (raw and c["raw_name"] == raw))


# ── rounds.py ───────────────────────────────────────────

def test_to_range_end_inclusive():
    assert to_range(Range(date(2026, 7, 20), date(2026, 7, 24), bounds="[)")) == {"start": "2026-07-20",
                                                                                 "end": "2026-07-23"}
    assert to_range(Range(date(2026, 7, 20), date(2026, 7, 23), bounds="[]")) == {"start": "2026-07-20",
                                                                                 "end": "2026-07-23"}
    assert to_range(None) is None
    assert to_range(Range(empty=True)) is None


def test_round_status_extra_reg_counts_as_open():
    """② 정기 접수 전 upcoming → 정기 open → 사이 upcoming → 추가접수 open → 뒤 closed."""
    r = rnd(written_reg=rng("2026-07-20", "2026-07-23"), written_reg_extra=rng("2026-08-01", "2026-08-02"),
            practical_reg=rng("2026-09-21", "2026-10-19"))
    assert round_status(r, date(2026, 7, 1)) == "upcoming"
    assert round_status(r, date(2026, 7, 23)) == "open"
    assert round_status(r, date(2026, 7, 28)) == "upcoming"
    assert round_status(r, date(2026, 8, 2)) == "open"
    assert round_status(r, date(2026, 10, 18)) == "closed"          # 실기 접수 중이어도 필기 기준
    assert round_status(rnd(practical_reg=rng("2026-10-12", "2026-11-10")), TODAY) == "open"   # 실기만
    assert round_status(rnd(), TODAY) == "closed"


def test_next_round_uses_extra_reg_window():
    """② 정기 접수가 끝나도 추가접수가 남았으면 그 회차의 필기 — reg는 추가접수 기간."""
    r = rnd(written_reg=rng("2026-07-20", "2026-07-23"), written_reg_extra=rng("2026-08-01", "2026-08-02"),
            written_exam=rng("2026-08-07", "2026-09-01"))
    nr = next_round([r], date(2026, 7, 28))
    assert nr["phase"] == "written" and nr["reg"] == {"start": "2026-08-01", "end": "2026-08-02"}
    assert next_round([r], date(2026, 7, 21))["reg"] == {"start": "2026-07-20", "end": "2026-07-23"}
    assert next_round([r], date(2026, 8, 3)) is None


def test_round_status_2026_rounds(client, db):
    """정보처리산업기사 1~3회 모두 closed — 3회 필기 접수 07-20~07-23, 실기 접수 중이어도 open 아님."""
    items = client.get(f"{C}/qnet-2290/rounds").json()["items"]
    assert [(r["impl_seq"], r["status"]) for r in items] == [(1, "closed"), (2, "closed"), (3, "closed")]
    third = items[2]
    assert third["written_reg"] == {"start": "2026-07-20", "end": "2026-07-23"}
    assert third["written_reg_extra"] == {"start": "2026-08-01", "end": "2026-08-02"}
    assert third["practical_reg"] == {"start": "2026-09-21", "end": "2026-10-19"}
    assert third["label"] == "국가기술자격 기사 (2026년도 제3회)"


# ── /depts/{dept_id}/certs ──────────────────────────────

def test_dept_certs_requires_login(client, db):
    assert client.get(f"{D}/{ITC}/certs").status_code == 401


def test_itc_cards_include_unresolved_without_detail(client, me):
    """① 해석 못 한 학과 안내 문자열도 카드 — cert_id null · has_detail false · 이름은 원문."""
    body = cards(client)
    assert body["dept_id"] == ITC and body["entry_year"] == 2026 and body["job"] is None and body["note"] is None
    assert len(body["items"]) == 16
    web = card(body, raw="웹마스터전문가")
    assert web["cert_id"] is None and web["has_detail"] is False and web["next_round"] is None
    assert web["name"] == "웹마스터전문가" and web["grade"] is None and web["kind"] is None
    assert web["relevance"] == {"linked_subjects": 0, "linked_courses": 0, "job_linked_courses": 0}
    esdp = card(body, cert_id="private-esdp")
    assert esdp["raw_name"] == "ESDP"


def test_itc_jeongbocheori_card(client, me):
    c = card(cards(client), cert_id="qnet-2290")
    assert c["raw_name"] == "정보처리 산업기사" and c["name"] == "정보처리산업기사" and c["grade"] == "산업기사"
    assert c["has_detail"] is True
    assert c["relevance"] == {"linked_subjects": 4, "linked_courses": 18, "job_linked_courses": 0}


def test_itc_jeongbocheori_card_next_round_null_on_2026_10_18(client, me):
    """필기 접수(추가접수 포함)가 남은 2026 회차가 없다 → null (카드 "2027 일정 공고 전")."""
    assert card(cards(client), cert_id="qnet-2290")["next_round"] is None


def test_next_round_includes_practical_when_written_passed(client, me, db):
    """C19 — 필기 합격자는 실기 접수가 남은 회차도 후보: 2026-3회 실기, 접수 ~10-19."""
    db.execute(text("INSERT INTO user_certs (user_id, cert_id, status) "
                    "SELECT user_id, 'qnet-2290', 'written_passed' FROM users WHERE email = 't1@mjc.ac.kr'"))
    db.commit()
    nr = card(cards(client), cert_id="qnet-2290")["next_round"]
    assert nr["phase"] == "practical" and nr["label"] == "국가기술자격 기사 (2026년도 제3회)"
    assert nr["reg"] == {"start": "2026-09-21", "end": "2026-10-19"}
    assert nr["exam"] is not None


def test_itc_cards_sorted_linked_first(client, me):
    """A6 job 없음: linked_courses ↓ → has_detail ↓ → 이름."""
    items = cards(client)["items"]
    keys = [(-c["relevance"]["linked_courses"], not c["has_detail"], c["name"]) for c in items]
    assert keys == sorted(keys)
    assert [c["cert_id"] for c in items[:3]] == ["qnet-2290", "qnet-6921", "kca-infocomm-industrial"]


def test_itc_cards_sorted_job_linked_first(client, me):
    """A6 job 있음: job_linked_courses ↓ → linked_courses ↓ → has_detail ↓ → 이름."""
    body = cards(client, job=SW)
    assert body["job"]["job_key"] == SW
    items = body["items"]
    keys = [(-c["relevance"]["job_linked_courses"], -c["relevance"]["linked_courses"], not c["has_detail"], c["name"])
            for c in items]
    assert keys == sorted(keys)
    assert card(body, cert_id="qnet-2290")["relevance"]["job_linked_courses"] == 11


def test_dept_certs_invalid_job_400(client, me):
    r = client.get(f"{D}/{ITC}/certs", params={"job": "없는직무"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_JOB"


def test_dept_without_profile_returns_note(client, me):
    body = client.get(f"{D}/mjc-adv-enter/certs").json()
    assert body["items"] == [] and body["note"] == "학과 소개 페이지가 없어 안내 자격이 없어요"


def test_dept_certs_other_school_404(client, me, db):
    db.execute(text("INSERT INTO schools (school_id, name, school_type, email_domains) "
                    "VALUES ('zz-test', '다른대학', 'junior_college', ARRAY['zz.ac.kr'])"))
    db.execute(text("INSERT INTO departments (dept_id, school_id, name, program, years) "
                    "VALUES ('zz-x', 'zz-test', '다른학과', 'regular', 2)"))
    db.commit()
    try:
        assert client.get(f"{D}/zz-x/certs").status_code == 404
        assert client.get(f"{C}/qnet-2290", params={"dept_id": "zz-x"}).status_code == 404   # 학교 섞임 방지
    finally:
        db.execute(text("DELETE FROM departments WHERE dept_id = 'zz-x'"))
        db.execute(text("DELETE FROM schools WHERE school_id = 'zz-test'"))
        db.commit()


# ── /certs?q= ───────────────────────────────────────────

def test_search_jeongbocheori_returns_qnet_2290(client, db):
    items = client.get(C, params={"q": "정보처리"}).json()["items"]
    ids = [c["cert_id"] for c in items]
    assert "qnet-2290" in ids and "qnet-1320" in ids
    assert items[ids.index("qnet-2290")] == {"cert_id": "qnet-2290", "name": "정보처리산업기사", "grade": "산업기사",
                                             "kind": "exam", "source": "qnet_tech"}


def test_search_ignores_spaces_and_prefix_first(client, db):
    items = client.get(C, params={"q": "정보 처리"}).json()["items"]
    assert {"qnet-2290", "qnet-1320"} <= {c["cert_id"] for c in items}
    names = [c["name"] for c in client.get(C, params={"q": "정보"}).json()["items"]]
    middle = names.index("공간정보융합기능사")                           # 가운데 일치
    assert all(names.index(n) < middle for n in names if n.startswith("정보"))   # 앞글자 일치가 먼저
    assert len(client.get(C, params={"q": "기사"}).json()["items"]) == 20  # 최대 20


def test_search_alias_old_name_hits(client, db):
    """옛 이름 별칭(certifications_qnet_aliases.json): 기계정비산업기사 → 설비보전산업기사."""
    ids = [c["cert_id"] for c in client.get(C, params={"q": "기계정비산업기사"}).json()["items"]]
    assert ids[0] == "qnet-2035"


def test_search_validation(client, db):
    assert client.get(C, params={"q": ""}).status_code == 400
    assert client.get(C, params={"q": "가" * 51}).status_code == 400
    assert client.get(C).status_code == 400
    assert client.get(C, params={"q": "   "}).json()["items"] == []


# ── /certs/{cert_id} ────────────────────────────────────

def test_detail_qnet_2290_written_3_practical_1(client, db):
    d = client.get(f"{C}/qnet-2290").json()
    assert d["cert_id"] == "qnet-2290" and d["name"] == "정보처리산업기사" and d["grade"] == "산업기사"
    assert len(d["subjects"]["written"]) == 3 and len(d["subjects"]["practical"]) == 1
    assert [s["ord"] for s in d["subjects"]["written"]] == [1, 2, 3]
    assert d["subjects"]["other"] == []
    assert [r["impl_seq"] for r in d["rounds"]] == [1, 2, 3]            # 올해 + 내년(없음)
    assert d["data_as_of"] == {"schedule_years": [2026], "note": "2027년 일정은 Q-Net 공고 전"}


def test_detail_unknown_cert_404(client, db):
    assert client.get(f"{C}/qnet-0000").status_code == 404
    assert client.get(f"{C}/qnet-0000/rounds").status_code == 404


def linked(d):
    return [c for ph in ("written", "practical") for s in d["subjects"][ph] for c in s["linked_courses"]]


def test_detail_linked_courses_only_with_dept(client, db):
    """C24 — 비로그인은 dept_id를 무시, 로그인했으면 dept_id를 줬을 때만 연결 과목."""
    assert linked(client.get(f"{C}/qnet-2290", params={"dept_id": ITC}).json()) == []
    signup_and_login(client)
    assert linked(client.get(f"{C}/qnet-2290").json()) == []
    lc = linked(client.get(f"{C}/qnet-2290", params={"dept_id": ITC, "job": SW}).json())
    assert lc and {c["confidence"] for c in lc} <= {"estimated", "confirmed"}
    assert any(c["job_match"] for c in lc) and not all(c["job_match"] for c in lc)
    assert set(lc[0]) == {"course_id", "name", "year", "semester", "strength", "confidence", "job_match"}


def test_detail_entry_year_without_curriculum_is_not_400(client, me):
    """명세 getCert에는 400이 없다 — 그 해 교육과정이 없으면 연결 과목 없이 200."""
    r = client.get(f"{C}/qnet-2290", params={"dept_id": ITC, "entry_year": 2020})
    assert r.status_code == 200 and linked(r.json()) == []


def test_detail_broken_cookie_is_anonymous(client, db):
    """③ 쿠키가 깨졌으면 401이 아니라 비로그인 — 공통 자료는 그대로, 학교 자료는 비움."""
    client.cookies.set("access_token", "broken", path="/api")
    r = client.get(f"{C}/qnet-2290", params={"dept_id": ITC})
    assert r.status_code == 200 and linked(r.json()) == []
    assert client.get(f"{C}/qnet-2290/rounds").status_code == 200
    assert client.get(C, params={"q": "정보처리"}).status_code == 200


def test_detail_eligibility_sanupgisa_eight_paths_from_db(client, db):
    e = client.get(f"{C}/qnet-2290").json()["eligibility"]
    assert len(e["paths"]) == 8 and e["judged"] is False
    assert set(e["paths"][0]) == {"label", "kind", "judgeable"}
    assert e["definitions"] and set(e["definitions"][0]) == {"term", "text"}
    assert e["source"].startswith("http") and "(확인 " in e["source"]


def test_detail_eligibility_gisa_ten_paths(client, db):
    e = client.get(f"{C}/qnet-1320").json()["eligibility"]
    assert len(e["paths"]) == 10
    assert "전문대학 졸업(예정)자만으로는 응시할 수 없" in e["summary"]


def test_detail_eligibility_fallback_summaries(client, db):
    """④ 요약이 없는 등급 — 기술사는 경로 원문 안내, 서비스는 종목별, Q-Net 밖은 발급기관."""
    pe = client.get(f"{C}/qnet-0011").json()["eligibility"]                 # 용접기술사
    assert pe["summary"] == "아래 Q-Net 응시 경로 원문을 확인하세요" and len(pe["paths"]) == 11
    sv = client.get(f"{C}/qnet-9777").json()["eligibility"]                 # 공공조달관리사(서비스)
    assert sv["summary"] == "종목별로 다름 — Q-Net 안내 참고" and sv["paths"] == []
    pv = client.get(f"{C}/private-esdp").json()["eligibility"]
    assert pv["summary"] == "발급기관 안내를 확인하세요" and pv["paths"] == [] and pv["definitions"] == []
    assert all(isinstance(e["source"], str) and e["source"] for e in (pe, sv, pv))


def test_detail_ladder_jeongbocheori_three_steps(client, db):
    ladder = client.get(f"{C}/qnet-2290").json()["ladder"]
    assert ladder == [{"grade": "기능사", "cert_id": "qnet-6921", "name": "프로그래밍기능사"},
                      {"grade": "산업기사", "cert_id": "qnet-2290", "name": "정보처리산업기사"},
                      {"grade": "기사", "cert_id": "qnet-1320", "name": "정보처리기사"}]
    assert client.get(f"{C}/private-esdp").json()["ladder"] == []


def test_detail_aliases(client, db):
    assert client.get(f"{C}/qnet-6921").json()["aliases"] == ["정보처리기능사"]


# ── 명세 필드 대조 ───────────────────────────────────────

def spec_fields(name: str) -> tuple[set, set]:
    """openapi.yaml components.schemas[name] → (required, properties)."""
    s = yaml.safe_load((ROOT / "docs/api/openapi.yaml").read_text(encoding="utf-8"))["components"]["schemas"][name]
    return set(s.get("required", [])), set(s["properties"])


def fits(obj: dict, name: str) -> bool:
    """필수 필드가 다 있고, 명세에 없는 필드가 없다(명세 밖 필드를 코드에 먼저 넣지 않는다)."""
    req, props = spec_fields(name)
    assert req <= set(obj) <= props, (name, set(obj) ^ props)
    return True


def test_responses_match_spec_fields(client, me, db):
    db.execute(text("INSERT INTO user_certs (user_id, cert_id, status) "
                    "SELECT user_id, 'qnet-2290', 'written_passed' FROM users WHERE email = 't1@mjc.ac.kr'"))
    db.commit()
    c = card(cards(client), cert_id="qnet-2290")
    assert fits(c, "CertCard") and fits(c["next_round"], "RoundBrief")
    d = client.get(f"{C}/qnet-2290", params={"dept_id": ITC}).json()
    assert fits(d, "CertDetail") and fits(d["eligibility"], "Eligibility") and fits(d["rounds"][0], "Round")
    assert fits(d["subjects"]["written"][0], "ExamSubject") and fits(linked(d)[0], "LinkedCourse")
    assert fits(client.get(C, params={"q": "정보처리"}).json()["items"][0], "CertBrief")


# ── /certs/{cert_id}/rounds ─────────────────────────────

def test_rounds_upcoming_filter_2026_10_18(client, db):
    """⑤ 필기·추가·실기 접수 중 하나라도 마감 전이면 남김 — 3회 실기 접수 ~10-19."""
    items = client.get(f"{C}/qnet-2290/rounds", params={"upcoming": True}).json()["items"]
    assert [r["impl_seq"] for r in items] == [3]
    assert client.get(f"{C}/qnet-2290/rounds", params={"year": 2027}).json()["items"] == []


def test_rounds_own_rows_only_no_duplicates(client, db):
    """종목 지정 행이 있으면 그것만 — 등급 공통 행과 합치면 정보처리산업기사가 중복된다(10-19 jp)."""
    body = client.get(f"{C}/qnet-2290/rounds", params={"year": 2026}).json()
    assert body["cert_id"] == "qnet-2290"
    ids = [r["round_id"] for r in body["items"]]
    assert len(ids) == 3 and len(set(ids)) == 3


def test_rounds_sanupgisa_without_own_rows_uses_gisa_grade(client, db):
    """건축산업기사: 종목 행 없음 → 「기사」 등급 공통 회차 3건."""
    items = client.get(f"{C}/qnet-2530/rounds").json()["items"]
    assert [r["label"] for r in items] == [f"국가기술자격 기사 (2026년도 제{n}회)" for n in (1, 2, 3)]


def test_rounds_occasional_plan_round_instead_of_gisa_grade(client, db):
    """스마트공장산업기사: 검정시행계획 수시검정 제2회가 종목 행 → 「기사」 공통 회차를 쓰지 않는다. 실기는 미공고(null)."""
    items = client.get(f"{C}/qnet-9772/rounds").json()["items"]
    assert [(r["label"], r["written_reg"], r["practical_reg"], r["status"]) for r in items] == [
        ("국가기술자격 수시검정 (2026년도 제2회)", {"start": "2026-11-02", "end": "2026-11-05"}, None, "upcoming")]


def test_rounds_kca_from_moel_plan(client, db):
    """KCA 정보보안산업기사: 검정시행계획 정기검정 1 · 2 · 4회(p.57 · p.59)."""
    items = client.get(f"{C}/kca-infosec-industrial/rounds").json()["items"]
    assert [r["label"] for r in items] == [f"KCA 국가기술자격 정기검정 (2026년도 제{n}회)" for n in (1, 2, 4)]
    assert items[2]["practical_exam"] == {"start": "2026-11-14", "end": "2026-11-29"}


def test_rounds_non_qnet_sanupgisa_is_empty(client, db):
    """KCA 통신선로산업기사: 2026 검정시행계획에 없고, 「기사」 공통 회차는 Q-Net 회차라 Q-Net 산업기사만 쓴다 —
    명세 listCertRounds '공식 일정이 없는 자격은 빈 목록'."""
    assert client.get(f"{C}/kca-line-industrial/rounds").json()["items"] == []
    assert client.get(f"{C}/kca-line-industrial").json()["rounds"] == []


def test_kca_card_with_plan_rounds_has_detail(client, me):
    """컴퓨터공학과 안내 정보보안산업기사: 시험과목은 없어도 회차가 있으면 has_detail true. 10-18 기준 필기 접수가 남은
    회차가 없어(4회 필기 접수 9.3 마감) 다음 회차는 없다."""
    r = client.get(f"{D}/mjc-mjcs/certs")
    assert r.status_code == 200, r.text
    c = card(r.json(), cert_id="kca-infosec-industrial")
    assert c["has_detail"] is True and c["next_round"] is None


def test_card_without_subjects_or_rounds_has_no_detail(client, me):
    """컴퓨터공학과 안내 OCJP: 시험과목 · 회차 모두 없음 → has_detail false(카드 '상세 정보 준비 중')."""
    c = card(client.get(f"{D}/mjc-mjcs/certs").json(), cert_id="vendor-oracle-java")
    assert c["has_detail"] is False and c["next_round"] is None


def test_rounds_gineungsa_without_own_rows_is_empty(client, db):
    """가구제작기능사: 기능사 등급 회차는 종목마다 달라 쓰지 않는다."""
    assert client.get(f"{C}/qnet-7140/rounds").json()["items"] == []
    assert client.get(f"{C}/qnet-7140").json()["rounds"] == []


def test_advanced_cards_show_gisa_instead_of_sanupgisa(client, me):
    """C37 — 전공심화 정보통신: 정보처리산업기사 카드 대신 정보처리기사. 원문 표기도 기사 이름이라 '학과 안내 표기'가 안 붙는다."""
    body = client.get(f"{D}/mjc-adv-itc/certs").json()
    assert "qnet-2290" not in {c["cert_id"] for c in body["items"]}
    c = card(body, cert_id="qnet-1320")
    assert c["raw_name"] == c["name"] == "정보처리기사" and c["grade"] == "기사"
    assert c["relevance"]["linked_courses"] > 0


def test_advanced_drops_sanupgisa_when_gisa_already_listed(client, me):
    """C37 — 전공심화 전기: 안내 자격에 기사가 이미 있어 산업기사 카드만 빠진다. 일반 전기공학과는 그대로."""
    adv = client.get(f"{D}/mjc-adv-electrical/certs").json()["items"]
    reg = client.get(f"{D}/mjc-electrical/certs").json()["items"]
    assert [c["name"] for c in adv if c["grade"] == "산업기사"] == []
    assert any(c["grade"] == "산업기사" for c in reg)
    assert len({c["cert_id"] for c in adv}) == len(adv)
