"""BE-11 POST /chat — 공지 · 학사일정 글자 검색 + 로컬 Gemma 답 (명세 chat 태그 askChat · 계획 C8 · C47).

공지 본문은 Git에 없어서(DATA-02) 테스트가 지어낸 공지 5건을 넣고 지운다. 학사일정은 적재된 2026학년도 51건을 쓴다.
LLM은 부르지 않는다 — httpx.MockTransport로 바꿔 요청 모양과 응답 처리만 본다.

    docker compose run --rm app pytest -q tests/api/test_chat.py
"""

import json
from datetime import date

import httpx
import pytest
from sqlalchemy import delete, text

from server.api.chat import llm_transport_dep
from server.core.settings import Settings
from server.db.models import SchoolNotice
from server.services import chat as svc
from tests.api.conftest import TODAY, schema_required, signup_and_login

C = "/api/v1/chat"
NOTICES = [
    # (data_idx, source, title, body, posted_on)
    ("t-1", "notice", "한빛장학금 신청 안내", "한빛장학금 신청 기간은 2026-10-20부터 2026-10-30까지입니다. 학생복지팀으로 내 주세요.", date(2026, 10, 10)),
    ("t-2", "notice", "도서관 휴관 안내", "개교기념일에 도서관이 쉽니다. 한빛장학금 문의는 학생복지팀으로.", date(2026, 10, 12)),
    ("t-3", "academic", "한빛장학금 지난 학기 선발 결과", "한빛장학금 선발 결과를 알립니다.", date(2026, 3, 2)),
    ("t-4", "academic", "교내 주차 등록 안내", "주차 등록은 총무팀에서 받습니다.", date(2026, 10, 15)),
    ("t-5", "notice", "동아리 박람회", "동아리 박람회를 엽니다.", date(2026, 10, 16)),
]


def err(r):
    return r.json()["error"]


@pytest.fixture
def notices(db):
    for idx, source, title, body, posted in NOTICES:
        db.add(SchoolNotice(school_id="mjc", source=source, data_idx=idx, title=title, body=body,
                            url=f"https://example.com/{idx}", posted_on=posted))
    db.commit()
    yield
    db.execute(delete(SchoolNotice).where(SchoolNotice.data_idx.like("t-%")))
    db.commit()


@pytest.fixture
def me(client, db):
    return signup_and_login(client)


def consent(client):
    assert client.patch("/api/v1/me", json={"consent_ai": True}).status_code == 200


def use_llm(app, handler, **cfg):
    """LLM 주소를 켜고(테스트 설정은 기본이 꺼짐) 호출을 handler로 받는다."""
    app.state.settings = Settings(**{**app.state.settings.__dict__, "llm_base_url": "http://llm.test/v1",
                                     "llm_model": "gemma-test", **cfg})
    app.dependency_overrides[llm_transport_dep] = lambda: httpx.MockTransport(handler)


def reply(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": content}}]})


# ── 검색 (서비스) ─────────────────────────────────────────

def test_search_title_match_ranks_first(db, notices):
    # 지어낸 낱말만 묻는다 — 개발 PC에 실제 공지(notices.json)가 적재돼 있어도 결과가 같다
    hits = svc.search_notices(db, "mjc", "한빛장학금 알려줘", TODAY)
    assert [h.title for h in hits] == ["한빛장학금 신청 안내",            # 제목 + 본문 + 최근 글
                                       "한빛장학금 지난 학기 선발 결과",    # 제목 + 본문, 오래된 글
                                       "도서관 휴관 안내"]                 # 본문에만
    assert all(h.source != "schedule" for h in hits)
    assert svc.search_notices(db, "mjc", "한빛장학금 신청은 어떻게 해?", TODAY)[0].title == "한빛장학금 신청 안내"


def test_search_strips_particles(db, notices):
    assert svc.tokens("한빛장학금은 언제까지 신청하나요?") == ["한빛장학금", "신청"]
    assert svc.search_notices(db, "mjc", "한빛장학금은요?", TODAY)[0].title == "한빛장학금 신청 안내"


def test_search_nothing_for_unrelated_question(db, notices):
    assert svc.search_notices(db, "mjc", "쿼카체육대회 뭐야", TODAY) == []


def test_search_other_school_sees_nothing(db, notices):
    assert svc.search_notices(db, "other", "한빛장학금", TODAY) == []


def test_search_adds_schedule_for_date_words(db):
    hits = svc.search_schedule(db, "mjc", "겨울방학 언제 시작해?", TODAY)
    assert 1 <= len(hits) <= 5
    assert all(h.source == "schedule" and h.ends_on >= TODAY for h in hits)
    assert all("방학" in h.title for h in hits)                   # 질문 단어가 든 일정이 있으면 그것만
    assert svc.search_schedule(db, "mjc", "2학기 성적 조회는 언제부터야?", TODAY)[0].title == "2학기 성적조회·이의신청"   # 많이 맞는 순
    assert "복학" in svc.search_schedule(db, "mjc", "복학 신청 언제야?", TODAY)[0].title        # 일정 낱말이 「신청」보다 무겁다
    generic = svc.search_schedule(db, "mjc", "학사일정 알려줘", TODAY)
    assert len(generic) == 5 and generic == sorted(generic, key=lambda n: n.starts_on)     # 없으면 다가오는 순
    assert svc.search_schedule(db, "mjc", "한빛장학금 알려줘", TODAY) == []     # 날짜 낱말이 없으면 일정은 안 붙는다


def test_search_common_words_alone_do_not_pull_notices(db, notices):
    # 「신청」 · 「기간」은 어느 공지에나 있다 — 그 낱말만 맞는 글은 올리지 않는다(11-29 「국가장학금 신청 기간」)
    assert svc.search_notices(db, "mjc", "쿼카체육대회 신청 기간 알려줘", TODAY) == []
    hits = svc.search_notices(db, "mjc", "한빛장학금 신청 기간 알려줘", TODAY)
    assert hits[0].title == "한빛장학금 신청 안내"
    assert all("한빛장학금" in h.title + h.body for h in hits)


def test_schedule_common_words_alone_do_not_pull_items(db):
    # 「신청」이 「성적조회·이의신청」에 걸리면 안 된다. 질문 낱말이 맞는 일정이 없으면 일정을 붙이지 않는다
    assert svc.search_schedule(db, "mjc", "쿼카체육대회 신청 기간 알려줘", TODAY) == []
    assert len(svc.search_schedule(db, "mjc", "이번 학기 일정 알려줘", TODAY)) == 5       # 두루 묻는 말은 다가오는 순 그대로
    assert svc.to_source(svc.search_schedule(db, "mjc", "겨울방학 언제 시작해?", TODAY)[0])["period"]      # 일정 출처에는 기간


def test_schedule_alias_jeongjeong_finds_change_period(db):
    hits = svc.search_schedule(db, "mjc", "수강신청 정정 기간 알려줘", date(2026, 7, 1))
    assert hits[0].title == "2학기 수강신청변경기간"                # 학사일정 표는 「변경」이라고 쓴다 — 더 이른 「2학기 수강신청」보다 먼저


def test_build_messages_numbers_excerpts_and_keeps_history(db, notices):
    hits = svc.search_notices(db, "mjc", "한빛장학금 신청", TODAY)
    msgs = svc.build_messages("한빛장학금 신청", hits, [{"role": "user", "content": "안녕"},
                                                  {"role": "assistant", "content": "네"}])
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user"]
    assert "[1] 한빛장학금 신청 안내" in msgs[0]["content"] and "2026-10-10" in msgs[0]["content"]
    assert msgs[-1]["content"] == "한빛장학금 신청"


def test_build_messages_sends_top3_each_schedule_first_with_source_numbers():
    def n(i, source):
        return SchoolNotice(school_id="mjc", source=source, data_idx=str(i), title=f"글{i}", body="본문",
                            posted_on=date(2026, 10, 1), starts_on=date(2026, 11, 1), ends_on=date(2026, 11, 2))
    hits = [n(i, "notice") for i in range(1, 6)] + [n(i, "schedule") for i in range(6, 11)]
    assert [i for i, _ in svc.for_llm(hits)] == [6, 7, 8, 1, 2, 3]          # 학사일정 먼저 · 번호는 sources 순서
    system = svc.build_messages("언제야", hits, [], TODAY)[0]["content"]
    assert system.index("[6] 글6") < system.index("[1] 글1")
    assert all(f"[{i}] " not in system for i in (4, 5, 9, 10))             # 나머지는 화면 출처에만


# ── POST /chat ───────────────────────────────────────────

def test_requires_login_and_approval(client, db):
    assert client.post(C, json={"question": "x"}).status_code == 401
    signup_and_login(client, approved=False)
    r = client.post(C, json={"question": "x"})
    assert r.status_code == 403 and err(r)["code"] == "VERIFICATION_REQUIRED"


def test_chat_search_only_without_consent(app, client, me, notices):
    called = []
    use_llm(app, lambda req: called.append(req) or reply("x"))
    r = client.post(C, json={"question": "한빛장학금 신청"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert set(out) >= schema_required("ChatOut")
    assert (out["mode"], out["answer"], out["reason"]) == ("search_only", None, "no_consent")
    assert out["sources"][0]["title"] == "한빛장학금 신청 안내"
    assert set(out["sources"][0]) >= schema_required("ChatSource")
    assert out["sources"][0] == {"title": "한빛장학금 신청 안내", "url": "https://example.com/t-1",
                                 "posted_on": "2026-10-10", "source": "notice", "period": None}
    assert called == []                                           # 동의 없으면 질문이 AI로 가지 않는다


def test_chat_search_only_when_llm_not_configured(client, me, notices):
    consent(client)                                               # 테스트 설정은 LLM 주소가 비어 있다
    out = client.post(C, json={"question": "한빛장학금 신청"}).json()
    assert (out["mode"], out["answer"], out["reason"]) == ("search_only", None, "ai_unavailable")
    assert out["sources"]


def test_chat_ai_mode_with_mock_transport_returns_answer_and_sources(app, client, me, notices):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["body"], seen["auth"] = str(req.url), json.loads(req.content), req.headers.get("authorization")
        return reply("신청 기간은 2026-10-20 ~ 2026-10-30이에요 [1].")

    use_llm(app, handler)
    consent(client)
    r = client.post(C, json={"question": "한빛장학금 신청 기간 알려줘",
                             "history": [{"role": "user", "content": "안녕"}, {"role": "assistant", "content": "네"}]})
    assert r.status_code == 200, r.text
    out = r.json()
    assert (out["mode"], out["reason"]) == ("ai", None)
    assert out["answer"] == "신청 기간은 2026-10-20 ~ 2026-10-30이에요 [1]."
    assert out["sources"][0]["title"] == "한빛장학금 신청 안내"
    assert all(s["source"] != "schedule" for s in out["sources"])      # 한빛장학금이 든 학사일정은 없다 — 붙이지 않는다
    body = seen["body"]
    assert seen["url"] == "http://llm.test/v1/chat/completions" and seen["auth"] is None   # 키 없으면 헤더도 없다
    assert (body["model"], body["temperature"], body["max_tokens"], body["reasoning_effort"]) == ("gemma-test", 0.2, 300, "none")
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "user"]
    assert "t1@mjc.ac.kr" not in json.dumps(body, ensure_ascii=False)               # 계정 정보는 보내지 않는다


@pytest.mark.parametrize("handler", [
    lambda req: httpx.Response(503),
    lambda req: (_ for _ in ()).throw(httpx.ConnectError("꺼짐")),
    lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("10초")),
    lambda req: reply("   "),                                     # 생각만 쓰고 답이 빈 경우
    lambda req: httpx.Response(200, text="not json"),
])
def test_chat_falls_back_when_llm_fails(app, client, me, notices, handler):
    use_llm(app, handler)
    consent(client)
    r = client.post(C, json={"question": "한빛장학금 신청"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert (out["mode"], out["answer"], out["reason"]) == ("search_only", None, "ai_unavailable")
    assert out["sources"][0]["title"] == "한빛장학금 신청 안내"


def test_chat_no_hits_answers_without_calling_llm(app, client, me, notices):
    called = []
    use_llm(app, lambda req: called.append(req) or reply("지어낸 답"))
    consent(client)
    out = client.post(C, json={"question": "쿼카체육대회 뭐야"}).json()
    assert (out["mode"], out["reason"], out["sources"]) == ("ai", None, [])
    assert out["answer"] == svc.NOT_FOUND and called == []        # 근거가 없으면 AI에게 묻지 않는다


def test_chat_sends_key_when_set(app, client, me, notices):
    seen = {}
    use_llm(app, lambda req: seen.update(auth=req.headers.get("authorization")) or reply("답 [1]"), llm_api_key="k-test")
    consent(client)
    assert client.post(C, json={"question": "한빛장학금"}).json()["mode"] == "ai"
    assert seen["auth"] == "Bearer k-test"


def test_chat_validation(client, me):
    for body in ({"question": ""}, {"question": "   "}, {"question": "가" * 301}, {},
                 {"question": "x", "history": [{"role": "user", "content": "a"}] * 5},
                 {"question": "x", "history": [{"role": "system", "content": "a"}]},
                 {"question": "x", "history": [{"role": "user", "content": "가" * 501}]}):
        r = client.post(C, json=body)
        assert r.status_code == 400 and err(r)["code"] == "VALIDATION_FAILED", body


def test_chat_rate_limit_429(client, clock, me, notices):
    for _ in range(10):
        assert client.post(C, json={"question": "한빛장학금"}).status_code == 200
    r = client.post(C, json={"question": "한빛장학금"})
    assert r.status_code == 429 and err(r)["code"] == "CHAT_RATE_LIMITED"
    assert 1 <= err(r)["details"]["retry_after"] <= 60 and r.headers["Retry-After"] == str(err(r)["details"]["retry_after"])
    clock.advance(seconds=61)
    assert client.post(C, json={"question": "한빛장학금"}).status_code == 200      # 1분 지나면 다시


def test_chat_stores_nothing(client, me, notices, db):
    before = {t: db.execute(text(f"SELECT count(*) FROM {t}")).scalar() for t in ("school_notices", "users")}
    client.post(C, json={"question": "한빛장학금 비밀질문"})
    tables = db.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")).scalars().all()
    assert not [t for t in tables if "chat" in t]                 # 대화 표가 없다
    assert before == {t: db.execute(text(f"SELECT count(*) FROM {t}")).scalar() for t in before}
