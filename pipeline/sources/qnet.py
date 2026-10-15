"""Q-Net(한국산업인력공단) 공공데이터 OpenAPI — 수집·파싱 (조사 문서 §3.2).

자동 갱신 없음(v2 결정 4): 사람이 `python -m pipeline.run qnet-*`로 실행한다.
응답 원문은 data/raw/qnet/ 에 그대로 남긴다(재처리·출처 추적용).
"""

import os
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from defusedxml import ElementTree as ET  # 외부 응답 XML — XXE·엔티티 폭탄 방어

LIST_URL = "http://openapi.q-net.or.kr/api/service/rest/InquiryListNationalQualifcationSVC/getList"
SCHEDULE_URL = "https://apis.data.go.kr/B490007/qualExamSchd/getQualExamSchdList"
SOURCE_BY_QUALGB = {"T": "qnet_tech", "S": "qnet_prof"}


class QnetError(RuntimeError):
    pass


def _items(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    code = root.findtext("header/resultCode")
    if code not in (None, "00"):
        raise QnetError(f"resultCode {code}: {root.findtext('header/resultMsg')}")
    return [{ch.tag: (ch.text or "").strip() or None for ch in it} for it in root.iter("item")]


def _ymd(s: str) -> str:
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}"


def _iso(ymd: str | None) -> str | None:
    return _ymd(ymd) if ymd else None


def _range(start: str | None, end: str | None) -> list[str] | None:
    return [_ymd(start), _ymd(end or start)] if start else None


def parse_qual_list(xml_text: str) -> list[dict]:
    return [
        {
            "cert_id": f"qnet-{it['jmcd']}",
            "name": it["jmfldnm"],
            "source": SOURCE_BY_QUALGB.get(it["qualgbcd"], "qnet_tech"),
            "kind": "exam",
            "qnet_jmcd": it["jmcd"],
            "series": it["seriesnm"],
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


def fetch(url: str, params: dict, raw_dir: Path, tag: str) -> str:
    """API를 1회 호출하고 원문을 저장한다. 키는 환경변수 DATA_GO_KR_KEY (공공데이터포털 발급)."""
    key = os.environ.get("DATA_GO_KR_KEY")
    if not key:
        raise QnetError("DATA_GO_KR_KEY 환경변수가 없습니다 (공공데이터포털 인증키)")
    query = urllib.parse.urlencode({"serviceKey": key, **params})
    with urllib.request.urlopen(f"{url}?{query}", timeout=30) as resp:
        text = resp.read().decode("utf-8")
    raw_dir.mkdir(parents=True, exist_ok=True)
    (raw_dir / f"{tag}_{date.today():%Y%m%d}.xml").write_text(text, encoding="utf-8")
    return text
