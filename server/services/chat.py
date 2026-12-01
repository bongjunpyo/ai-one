"""BE-11 /chat — 학교 공지 · 학사일정 글자 검색 + 로컬 Gemma 답 (계획 C8 · C47).

- 검색은 코드가 한다(pg_trgm 글자 유사도 + 단어 일치). 의미 검색(pgvector, C23)은 아직 쓰지 않는다.
- AI는 찾은 발췌를 문장으로 정리할 뿐이다. 판정하지 않는다(제품 원칙 §1). 꺼져 있으면 검색 결과만.
- 질문 · 대화 · 답은 저장하지 않는다. AI로 가는 것은 질문 · 대화 · 공지 발췌뿐 — 계정 정보는 넣지 않는다.
- 로그에는 지연과 결과 종류만 남긴다(질문 글자는 남기지 않는다).
"""

import logging
import re
import time
from datetime import date, timedelta

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from server.core.settings import Settings
from server.db.models import SchoolNotice, SchoolNoticeChunk, User
from server.services.embed import embed

log = logging.getLogger("server.chat")

NOT_FOUND = "공지에서 찾지 못했어요. 학사지원팀에 문의해 주세요."
MIN_SIMILARITY = 0.15           # 단어가 하나도 안 맞을 때 제목 유사도만으로 뽑는 기준
RECENT_DAYS = 60
LLM_NOTICES = 3                 # AI에 보내는 게시판 글 수(화면 출처는 5건 그대로)
LLM_SCHEDULE = 3                # AI에 보내는 학사일정 수
MAX_TOKENS = 300
EXCERPT_CHARS = 300             # 발췌가 길면 맥 Gemma가 10초를 넘긴다(11-24 재 봄: 500자 × 5건 = 5~11초)
# 일정을 묻는 낱말 — 질문에 있으면 다가올 학사일정을 함께 보여 준다
DATE_WORDS = ("일정", "언제", "기간", "수강신청", "등록", "개강", "종강", "방학", "시험", "고사", "휴학", "복학",
              "성적", "계절학기", "졸업", "입학")
GENERIC_DATE_WORDS = {"일정", "언제", "기간"}                  # 일정 제목을 고르는 데는 쓰지 않는다
SCHEDULE_ALIASES = {"시험": "고사", "졸업": "학위수여", "정정": "변경"}   # 학사일정 표가 쓰는 말
# 어느 공지에나 있는 낱말 — 이것만 맞는 글은 찾은 것으로 치지 않는다(순위를 가르는 데만 조금 쓴다)
COMMON_WORDS = {"신청", "기간", "안내", "일정", "학사일정", "학사", "방법", "접수", "대상", "문의", "학교",
                "이번", "다음", "올해", "학기", "전체"}
COMMON_WEIGHT = 0.05
# 의미 검색(BE-14 · C48) — 질문 벡터와 공지 조각 벡터의 코사인 유사도. 글의 점수는 가장 가까운 조각의 것
VEC_WEIGHT = 2.0                # 글자 점수에 더하는 비중
VEC_MIN = 0.6                   # 글자로 찾은 글이 없을 때, 뜻만으로 뽑는 기준
VEC_GAP = 0.05                  # 그때 가장 가까운 글과 이만큼 안쪽인 글만
VEC_DROP = 0.08                 # 글자로 찾은 글이라도 가장 가까운 글보다 이만큼 넘게 멀면 뺀다
VEC_MIN_SCHEDULE = 0.72         # 학사일정은 제목이 짧아 서로 비슷하게 나온다 — 기준을 높게
STOPWORDS = {"언제", "어떻게", "어디", "어디서", "뭐야", "뭐", "무엇", "무슨", "어떤", "알려줘", "알려", "알려주세요",
             "있어", "있나요", "있나", "해야", "하나요", "대해", "관련", "그리고", "그럼", "혹시", "궁금", "궁금해"}
# 어절 끝의 조사 · 어미 — 긴 것부터 한 번만 뗀다. 남는 글자가 2자 미만이면 떼지 않는다
SUFFIXES = sorted(("하나요", "인가요", "할까요", "하나", "해요", "하는", "한다", "하면", "에서", "으로", "까지", "부터",
                   "이야", "인지", "이랑", "은요", "는요", "에는", "에도", "은", "는", "이", "가", "을", "를", "에", "의",
                   "도", "로", "와", "과", "요", "야", "해"), key=len, reverse=True)
_WORD = re.compile(r"[0-9A-Za-z가-힣]+")


def tokens(question: str) -> list[str]:
    """질문 → 찾을 단어. 2글자 이상 어절에서 조사를 떼고 물음말을 뺀다. 순서 유지 · 겹침 제거."""
    out: list[str] = []
    for w in _WORD.findall(question):
        for s in SUFFIXES:
            if w.endswith(s) and len(w) - len(s) >= 2:
                w = w[: -len(s)]
                break
        if len(w) >= 2 and w not in STOPWORDS and w not in out:
            out.append(w)
    return out


def _has(col, tok: str):
    return col.ilike(f"%{tok}%")            # tok은 글자 · 숫자뿐이라 % · _ 가 없다


def near(db: Session, school_id: str, qvec: list[float] | None, schedule: bool) -> dict[int, float]:
    """글마다 질문과의 유사도 {notice_id: 0~1} — 벡터가 있는 글 전부. 질문 벡터가 없으면(맥 꺼짐 · 동의 없음) 빈 dict."""
    if qvec is None:
        return {}
    best = func.max(1 - SchoolNoticeChunk.embedding.cosine_distance(qvec))
    kind = SchoolNotice.source == "schedule" if schedule else SchoolNotice.source != "schedule"
    rows = db.execute(select(SchoolNoticeChunk.notice_id, best)
                      .join(SchoolNotice, SchoolNotice.notice_id == SchoolNoticeChunk.notice_id)
                      .where(SchoolNotice.school_id == school_id, kind, SchoolNoticeChunk.embedding.is_not(None))
                      .group_by(SchoolNoticeChunk.notice_id)).all()
    return {nid: float(v) for nid, v in rows}


def search_notices(db: Session, school_id: str, question: str, today: date, limit: int = 5,
                   qvec: list[float] | None = None) -> list[SchoolNotice]:
    """게시판 글(학사일정 제외)에서 질문과 가까운 순.
    점수 = 제목 글자 유사도 + 제목에 든 단어 수×0.3 + 본문에 든 단어 수×0.2 + 60일 이내 글 0.1.
    흔한 낱말(COMMON_WORDS)은 글을 뽑는 데 쓰지 않고 점수도 0.05만 — 다른 단어가 없을 때만 예전처럼 쓴다.
    qvec이 있으면 점수에 유사도×VEC_WEIGHT를 더하고(C23), 가장 가까운 글보다 VEC_DROP 넘게 먼 글은 뺀다.
    글자로 찾은 글이 없으면 뜻이 아주 가까운 글(VEC_MIN 이상 · 가장 가까운 글에서 VEC_GAP 안쪽)만 뽑는다."""
    toks = tokens(question)
    keys = [t for t in toks if t not in COMMON_WORDS] or toks
    common = [t for t in toks if t not in keys]
    sim = func.similarity(SchoolNotice.title, question)
    match = [sim >= MIN_SIMILARITY] + [_has(c, t) for t in keys for c in (SchoolNotice.title, SchoolNotice.body)]
    rows = db.execute(select(SchoolNotice, sim.label("sim")).where(
        SchoolNotice.school_id == school_id, SchoolNotice.source != "schedule", or_(*match))).all()
    vec = near(db, school_id, qvec, schedule=False)
    top = max(vec.values(), default=0.0)
    if rows:
        rows = [r for r in rows if vec.get(r[0].notice_id, top) >= top - VEC_DROP]
    else:
        close = [i for i, v in vec.items() if v >= VEC_MIN and v >= top - VEC_GAP]
        rows = [(n, 0.0) for n in db.scalars(select(SchoolNotice).where(SchoolNotice.notice_id.in_(close)))] if close else []
    since = today - timedelta(days=RECENT_DAYS)

    def score(n: SchoolNotice, s: float) -> float:
        in_title = sum(t.lower() in n.title.lower() for t in keys)
        in_body = sum(t.lower() in n.body.lower() for t in keys)
        extra = sum(t in n.title + n.body for t in common) * COMMON_WEIGHT
        recent = 0.1 if n.posted_on is not None and n.posted_on >= since else 0.0
        return s + in_title * 0.3 + in_body * 0.2 + extra + recent + vec.get(n.notice_id, 0.0) * VEC_WEIGHT

    ranked = sorted(rows, key=lambda r: (-score(r[0], r[1]), -(r[0].posted_on or date.min).toordinal(), r[0].notice_id))
    return [r[0] for r in ranked[:limit]]


def search_schedule(db: Session, school_id: str, question: str, today: date, limit: int = 5,
                    qvec: list[float] | None = None) -> list[SchoolNotice]:
    """질문에 일정을 묻는 낱말이 있으면 아직 안 끝난 학사일정.
    질문 단어가 제목에 든 일정이 있으면 그것만 — 많이 맞는 순(일정 낱말 「복학」 · 「성적」은 2점, 그 밖의 단어 1점),
    같으면 가까운 날짜 순. 흔한 낱말(「신청」 · 「기간」)은 세지 않는다.
    두루 묻는 말("학사일정 알려줘")이면 다가오는 일정을 날짜 순으로. 찾는 단어가 있는데 맞는 일정이 없으면 빈 목록.
    qvec이 있으면 뜻이 가까운 일정도 맞는 것으로 친다(「겨울방학」 → 「동계방학」)."""
    asked = [w for w in DATE_WORDS if w in question]
    if not asked:
        return []
    strong = {w for w in asked if w not in GENERIC_DATE_WORDS} | {SCHEDULE_ALIASES[w] for w in asked if w in SCHEDULE_ALIASES}
    weak = set(tokens(question)) - strong - COMMON_WORDS
    weak |= {SCHEDULE_ALIASES[w] for w in weak if w in SCHEDULE_ALIASES}

    vec = near(db, school_id, qvec, schedule=True) if strong or weak else {}

    def match(n: SchoolNotice) -> float:
        v = vec.get(n.notice_id, 0.0)
        return 2 * sum(k in n.title for k in strong) + sum(k in n.title for k in weak) + (v if v >= VEC_MIN_SCHEDULE else 0.0)

    rows = db.scalars(select(SchoolNotice).where(
        SchoolNotice.school_id == school_id, SchoolNotice.source == "schedule", SchoolNotice.ends_on >= today)).all()
    matched = [n for n in rows if match(n)]
    if not matched and (strong or weak):
        return []
    return sorted(matched or rows, key=lambda n: (-match(n), n.starts_on or n.ends_on, n.notice_id))[:limit]


def to_source(n: SchoolNotice) -> dict:
    period = None
    if n.source == "schedule" and n.starts_on and n.ends_on:
        period = {"start": n.starts_on.isoformat(), "end": n.ends_on.isoformat()}
    return {"title": n.title, "url": n.url, "posted_on": n.posted_on.isoformat() if n.posted_on else None,
            "source": n.source, "period": period}


def _excerpt(i: int, n: SchoolNotice) -> str:
    if n.source == "schedule":
        return f"[{i}] {n.title} (학사일정 {n.starts_on} ~ {n.ends_on})"
    body = " ".join(n.body.split())[:EXCERPT_CHARS]
    return f"[{i}] {n.title} (게시일 {n.posted_on})\n{body}"


def for_llm(hits: list[SchoolNotice]) -> list[tuple[int, SchoolNotice]]:
    """AI에 보낼 발췌 — 학사일정 위 3건 먼저, 그다음 게시판 글 위 3건. 번호는 응답 sources 순서 그대로(1부터).
    화면 출처는 전부 보여 주되 AI가 읽는 양만 줄인다 — 10건을 다 보내면 맥 Gemma가 7 ~ 15초 걸린다(11-25 Pi에서 재 봄)."""
    numbered = list(enumerate(hits, 1))
    schedule = [x for x in numbered if x[1].source == "schedule"][:LLM_SCHEDULE]
    notices = [x for x in numbered if x[1].source != "schedule"][:LLM_NOTICES]
    return schedule + notices


def build_messages(question: str, hits: list[SchoolNotice], history: list[dict], today: date | None = None) -> list[dict]:
    """AI에 보낼 메시지. 번호는 응답 sources 순서와 같다."""
    system = (
        "너는 대학 공지 안내 도우미야. 아래 [발췌]에 있는 내용만 근거로 한국어로 답해.\n"
        f"- 발췌에 답이 없으면 꼭 이렇게만 답해: {NOT_FOUND}\n"
        "- 근거로 쓴 발췌의 번호를 문장 끝에 [1]처럼 붙여.\n"
        "- 두세 문장으로 짧게. 목록 · 굵은 글씨 같은 꾸밈 기호는 쓰지 마. 날짜는 YYYY-MM-DD로 써.\n"
        "- 날짜를 물으면 학사일정 발췌를 먼저 봐. 게시판 글은 제목의 학기 · 연도가 질문과 같을 때만 써.\n"
        "- 졸업 · 자격 요건을 채웠는지처럼 판정이 필요한 것은 답하지 말고 공지에 적힌 내용만 전해.\n"
        + (f"- 오늘은 {today}야. 이미 지난 날짜는 지났다고 말해.\n" if today else "")
        + "\n[발췌]\n" + "\n\n".join(_excerpt(i, n) for i, n in for_llm(hits))
    )
    return [{"role": "system", "content": system},
            *({"role": h["role"], "content": h["content"]} for h in history),
            {"role": "user", "content": question}]


def ask_llm(messages: list[dict], cfg: Settings, transport: httpx.BaseTransport | None = None) -> str | None:
    """OpenAI 호환 /chat/completions. 꺼짐 · 제한 시간 넘음 · 오류 · 빈 답이면 None — 부르는 쪽이 검색 결과만 돌려준다."""
    if not cfg.llm_base_url or not cfg.llm_model:
        return None
    headers = {"Authorization": f"Bearer {cfg.llm_api_key}"} if cfg.llm_api_key else {}
    started = time.monotonic()
    result = "error"
    try:
        with httpx.Client(transport=transport, timeout=cfg.llm_timeout_seconds) as c:
            r = c.post(f"{cfg.llm_base_url.rstrip('/')}/chat/completions", headers=headers, json={
                "model": cfg.llm_model, "messages": messages, "temperature": 0.2, "max_tokens": MAX_TOKENS,
                "reasoning_effort": "none",         # Gemma가 생각만 쓰고 답을 비우지 않게 (C47)
            })
            r.raise_for_status()
            content = (r.json()["choices"][0]["message"].get("content") or "").strip()
        result = "ok" if content else "empty"
        return content or None
    except httpx.TimeoutException:
        result = "timeout"
        return None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        result = type(e).__name__
        return None
    finally:
        log.info("llm %s %.1fs", result, time.monotonic() - started)


def answer(db: Session, user: User, question: str, history: list[dict], today: date, cfg: Settings,
           transport: httpx.BaseTransport | None = None) -> dict:
    """ChatOut. 학교는 세션 사용자의 것만(제품 원칙 §6)."""
    # 질문 벡터는 맥에서 받는다 — AI 동의가 없으면 질문을 맥으로 보내지 않고 글자로만 찾는다
    qvec = (embed([question], cfg, transport) or [None])[0] if user.consent_ai_at is not None else None
    hits = (search_notices(db, user.school_id, question, today, qvec=qvec)
            + search_schedule(db, user.school_id, question, today, qvec=qvec))
    sources = [to_source(n) for n in hits]
    db.commit()                                     # 읽기 끝 — AI를 기다리는 동안 DB 연결을 풀에 돌려준다

    def out(mode: str, text: str | None, reason: str | None) -> dict:
        return {"mode": mode, "answer": text, "reason": reason, "sources": sources}

    if user.consent_ai_at is None:
        return out("search_only", None, "no_consent")
    if not hits:
        return out("ai", NOT_FOUND, None)           # 근거가 없으면 AI를 부르지 않는다 — 지어낸 답을 막는다
    text = ask_llm(build_messages(question, hits, history, today), cfg, transport)
    return out("ai", text, None) if text else out("search_only", None, "ai_unavailable")
