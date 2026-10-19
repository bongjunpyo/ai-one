"""Q-Net(한국산업인력공단) 공공데이터 OpenAPI — 수집·파싱 (조사 문서 §3.2).

자동 갱신 없음(v2 결정 4): 사람이 `python -m pipeline.run qnet-*`로 실행한다.
응답 원문은 data/raw/qnet/ 에 그대로 남긴다(재처리·출처 추적용).
"""

import html
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from defusedxml import ElementTree as ET  # 외부 응답 XML — XXE·엔티티 폭탄 방어

LIST_URL = "http://openapi.q-net.or.kr/api/service/rest/InquiryListNationalQualifcationSVC/getList"
SCHEDULE_URL = "https://apis.data.go.kr/B490007/qualExamSchd/getQualExamSchdList"
INFO_URL = "http://openapi.q-net.or.kr/api/service/rest/InquiryInformationTradeNTQSVC/getList"
INFO_DELAY = 0.5  # 초
SOURCE_BY_QUALGB = {"T": "qnet_tech", "S": "qnet_prof"}


RETRYABLE = {"99"}  # 99 = 공단 서버 일시 연결 실패(실측)
# 키·한도 문제(공공데이터포털 공통 코드: 20 접근 거부 · 22 일일 한도 초과 · 30 미등록 키 · 31 기한 만료 …) —
# 다음 호출도 똑같이 실패하므로 단계를 멈춘다
FATAL = {"20", "21", "22", "30", "31", "32", "33"}


class QnetError(RuntimeError):
    def __init__(self, msg: str, code: str | None = None, fatal: bool = False):
        super().__init__(msg)
        self.retryable = code in RETRYABLE
        self.fatal = fatal or code in FATAL


def _items(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    code = root.findtext("header/resultCode")
    if code is None:   # 게이트웨이 오류(키 없음·만료·한도)는 resultCode 없이 cmmMsgHeader로 온다 — 빈 결과가 아니다
        h = root.find("cmmMsgHeader")
        reason, msg = (h.findtext("returnReasonCode"), h.findtext("errMsg")) if h is not None else (None, root.tag)
        raise QnetError(f"공공데이터포털 {reason}: {msg}", fatal=True)
    if code != "00":
        raise QnetError(f"resultCode {code}: {root.findtext('header/resultMsg')}", code)
    return [{ch.tag: (ch.text or "").strip() or None for ch in it} for it in root.iter("item")]


def _ymd(s: str) -> str:
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}"


def _iso(ymd: str | None) -> str | None:
    return _ymd(ymd) if ymd else None


def _range(start: str | None, end: str | None) -> list[str] | None:
    return [_ymd(start), _ymd(end or start)] if start else None


def _grade(it: dict) -> str | None:
    """응시자격 규칙에 쓰는 등급. seriescd 03은 기사·산업기사·서비스 1·2급이 섞여 있어 이름으로 가른다."""
    if it["qualgbcd"] != "T":
        return None
    name, cd = it["jmfldnm"], it["seriescd"]
    if cd == "01":
        return "기술사"
    if cd == "02":
        return "기능장"
    if cd == "04":
        return "기능사"
    if "산업기사" in name:
        return "산업기사"
    return "기사" if "기사" in name else "서비스"


def parse_qual_list(xml_text: str) -> list[dict]:
    return [
        {
            "cert_id": f"qnet-{it['jmcd']}",
            "name": it["jmfldnm"],
            "source": SOURCE_BY_QUALGB.get(it["qualgbcd"], "qnet_tech"),
            "kind": "exam",
            "qnet_jmcd": it["jmcd"],
            "series": it["seriesnm"],
            "grade": _grade(it),
            "oblig_fld": it.get("obligfldcd"),
            "md_oblig_fld": it.get("mdobligfldcd"),
        }
        for it in _items(xml_text)
    ]


def parse_schedule(xml_text: str) -> list[dict]:
    return [
        {
            "impl_year": int(it["implYy"]),
            "impl_seq": int(it["implSeq"]),
            "qualgb": it.get("qualgbCd"),
            "description": it.get("description"),
            "written_reg": _range(it.get("docRegStartDt"), it.get("docRegEndDt")),
            "written_exam": _range(it.get("docExamStartDt"), it.get("docExamEndDt")),
            "written_pass": _iso(it.get("docPassDt")),
            "practical_reg": _range(it.get("pracRegStartDt"), it.get("pracRegEndDt")),
            "practical_exam": _range(it.get("pracExamStartDt"), it.get("pracExamEndDt")),
            "practical_pass": _iso(it.get("pracPassDt")),
        }
        for it in _items(xml_text)
    ]


def _clean(s: str | None) -> str:
    return " ".join(html.unescape(s or "").replace("\r", " ").split())


# 시험과목 절이 끝나는 표시: 응시자격, 검정방법(원문 오타 `검벙방법` 포함), 검정기준, 합격기준
_SUBJ_END = re.compile(r"\s*(?:응시자격|검[정벙]\s*방법|검정기준|합격기준)")
_NOTE = re.compile(r"\s*※")   # 안내문 — 그 구분(필기·실기) 본문만 끝낸다
# 구분 표시: `필기 :` · `실기시험 :` · `실기과목 :` · `필기(4과목) :` · `실기(복합형) :` · `필기 및 면접 :` · `- 필기 1. …`.
# 앞은 줄머리·`-`·공백·`:`, 뒤는 콜론이나 번호 — `(실기시험만 시행)`·`(필기시험 없음)`처럼 괄호 안 단어는 표시가 아니다
_PHASE = re.compile(r"(?:^|(?<=[-\s:]))(필기(?:\s*및\s*면접)?|실기|면접)(?:시험|과목)?(?:\s*\([^)]*\))?\s*(?::|(?=\d+\.))")
_NO_SUBJECT = re.compile(r"^(?:해당\s*없음|없음)")
_TAIL = re.compile(r"^등\s*에?\s*관한\s*사항$")   # `…포함),등에 관한 사항` — 앞 과목의 꼬리


def _split_top(s: str) -> list[str]:
    """괄호 밖 쉼표에서만 나눈다: `A(x, y)등에 관한 사항, B` → [`A(x, y)등에 관한 사항`, `B`]."""
    out, depth, cur = [], 0, []
    for ch in s:
        depth += (ch in "([") - (ch in ")]" and depth > 0)
        if ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


def _subject_list(s: str) -> list[str]:
    s = s.strip(" -:")
    if not s or _NO_SUBJECT.match(s):
        return []
    parts = re.split(r"\d+\.\s*", s) if re.search(r"(?:^|\s)\d+\.", s) else _split_top(s)
    out: list[str] = []
    for x in parts:
        p = x.strip(" -,.")
        if p and _TAIL.match(p) and out:
            out[-1] += p
        elif p:
            out.append(p)
    return out


def _exam_subjects(section: str) -> dict:
    """`시험과목` 뒤 본문 → {written, practical}. 필기·실기 표시마다 끊고, 같은 표시가 또 나오면 첫 번째만."""
    section = _SUBJ_END.split(section, maxsplit=1)[0]
    marks = list(_PHASE.finditer(section))
    got: dict[str, str] = {}
    for m, nxt in zip(marks, [*marks[1:], None]):
        phase = "practical" if m.group(1) == "실기" else "written" if m.group(1).startswith("필기") else None
        if phase and phase not in got:     # 면접 단독은 과목이 아니라 구간 끝으로만 쓴다
            got[phase] = _NOTE.split(section[m.end():nxt.start() if nxt else len(section)], maxsplit=1)[0]
    if not marks and "필기시험 없음" in section:   # `: 석재붙임(건식, 습식)(필기시험 없음)` — 적힌 과목은 실기
        got["practical"] = re.sub(r"\(?\s*필기시험\s*없음\s*\)?", "", _NOTE.split(section, maxsplit=1)[0])
    return {ph: _subject_list(got.get(ph, "")) for ph in ("written", "practical")}


def parse_trade_info(xml_text: str) -> dict:
    """종목별 자격정보(출제경향·출제기준·취득방법) → 시험과목·관련학과·옛 종목명.

    옛 이름: 본문 첫머리의 `{종목명} 출제경향` 표기가 현재 종목명과 다르면 같은 종목코드의 이전 이름이다.
    """
    items = _items(xml_text)
    name = items[0]["jmfldnm"] if items else None
    infos = {it["infogb"]: _clean(it["contents"]) for it in items}
    old = []
    for text in infos.values():
        # 옛 이름은 한글 종목명이어야 한다(`- 출제경향`처럼 기호로 시작하는 본문은 제외)
        m = re.match(r"([가-힣A-Za-z0-9()]*[가-힣][가-힣A-Za-z0-9()]*)\s+(출제경향|출제기준|취득방법)", text)
        if m and m.group(1) != name and m.group(1) not in old:
            old.append(m.group(1))
    how = infos.get("취득방법", "")
    rel = re.search(r"관련학과\s*:\s*(.*?)\s*시험과목", how)
    subj = re.search(r"시험과목\s*(.*)", how)
    subjects = _exam_subjects(subj.group(1)) if subj else {"written": [], "practical": []}
    return {"name": name, "infos": infos, "related_depts": rel.group(1) if rel else None,
            "subjects": subjects, "old_names": old}


def fetch(url: str, params: dict, raw_dir: Path, tag: str, use_cache: bool = False) -> str:
    """API를 1회 호출하고 원문을 저장한다. 키는 환경변수 DATA_GO_KR_KEY (공공데이터포털 발급).

    use_cache: 이전에 저장한 정상 응답(resultCode 00)이 있으면 호출하지 않는다 — 일일 한도 절약.
    """
    if use_cache:
        for f in sorted(raw_dir.glob(f"{tag}_[0-9]*.xml"), reverse=True):
            text = f.read_text(encoding="utf-8")
            if "<resultCode>00</resultCode>" in text:
                return text
    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        raise QnetError("DATA_GO_KR_KEY 환경변수가 없습니다 (공공데이터포털 인증키)")
    query = urllib.parse.urlencode({"serviceKey": key, **params})
    for attempt in range(3):
        with urllib.request.urlopen(f"{url}?{query}", timeout=30) as resp:
            text = resp.read().decode("utf-8")
        if not any(f"<resultCode>{c}</resultCode>" in text for c in RETRYABLE):
            break
        time.sleep(2 * (attempt + 1))
    raw_dir.mkdir(parents=True, exist_ok=True)
    suffix = "" if "<resultCode>00</resultCode>" in text else "_error"   # 오류 응답이 같은 날 받은 정상 원문을 덮지 않게
    (raw_dir / f"{tag}_{date.today():%Y%m%d}{suffix}.xml").write_text(text, encoding="utf-8")
    return text
