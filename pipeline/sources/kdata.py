"""한국데이터산업진흥원 데이터자격검정 시험일정 — 공공데이터포털 파일데이터 15062838 (CP949 CSV).

dataq.or.kr · kdata.or.kr는 robots.txt가 전부 막아(`Disallow: /`) 사이트를 긁지 않고 공식 파일을 받는다(수집 원칙).
파일은 사람이 공공데이터포털에서 내려받아 data/raw/kdata/ 에 두고 `pipeline.run kdata-schedule`로 변환한다.

한 회차는 시험유형(필기 · 실기)마다 한 행이다. 필기 · 실기 구분이 없는 시험(ADsP · SQLD 등)은 필기 한 행 → written_* 만.
"""

import csv
import re
from pathlib import Path

# 시험명 표기가 해마다 다르다: `ADsP(국가공인 데이터분석 준전문가)` · `데이터분석 준전문가(ADsP)` · `데이터 분석 전문가(ADP)-실기`
_CODE = re.compile(r"(?<![A-Za-z])(ADsP|ADP|SQLP|SQLD|DAsP|DAP)(?![A-Za-z])")
CERT_BY_CODE = {"ADP": "kdata-adp", "ADsP": "kdata-adsp", "SQLP": "kdata-sqlp", "SQLD": "kdata-sqld",
                "DAP": "kdata-dap", "DAsP": "kdata-dasp"}
BIGDATA = "kdata-bigdata"
NAMES = {"kdata-adp": "데이터분석 전문가(ADP)", "kdata-adsp": "데이터분석 준전문가(ADsP)",
         "kdata-sqlp": "SQL 전문가(SQLP)", "kdata-sqld": "SQL 개발자(SQLD)",
         "kdata-dap": "데이터아키텍처 전문가(DAP)", "kdata-dasp": "데이터아키텍처 준전문가(DAsP)",
         BIGDATA: "빅데이터분석기사"}
PHASE = {"필기": "written", "실기": "practical"}


class KDataError(ValueError):
    pass


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="cp949", newline="") as f:
        return list(csv.DictReader(f))


def cert_of(name: str) -> str:
    if "빅데이터분석기사" in name.replace(" ", ""):
        return BIGDATA
    if m := _CODE.search(name):
        return CERT_BY_CODE[m.group(1)]
    raise KDataError(f"자격을 알 수 없는 시험명: {name!r} — kdata.CERT_BY_CODE에 추가")


def parse_schedule(rows: list[dict], year: int) -> dict[str, list[dict]]:
    """그 해(시험일 기준) 일반검정 행 → {cert_id: [회차]} 회차 번호 순. 옛 연도는 회차 번호가 다시 시작해 섞지 않는다."""
    rounds: dict[tuple[str, int], dict] = {}
    for r in rows:
        if r["시험구분"].strip() != "일반검정" or not r["시험일"].startswith(f"{year}-"):
            continue
        cid, seq = cert_of(r["시험명"]), int(r["회차"])
        phase = PHASE.get(r["시험유형"].strip())
        if phase is None:
            raise KDataError(f"시험유형을 알 수 없음: {r['시험유형']!r} ({r['시험명']} {seq}회)")
        rd = rounds.setdefault((cid, seq), {
            "impl_year": year, "impl_seq": seq, "qualgb": None, "description": f"{NAMES[cid]} ({year}년 제{seq}회)",
            "written_reg": None, "written_reg_extra": None, "written_exam": None, "written_pass": None,
            "practical_reg": None, "practical_exam": None, "practical_pass": None})
        if rd[f"{phase}_exam"] is not None:
            raise KDataError(f"{NAMES[cid]} {seq}회 {r['시험유형']} 행이 둘 — 어느 일정인지 정할 수 없음")
        rd[f"{phase}_reg"] = [r["접수시작일"], r["접수마감일"]]
        rd[f"{phase}_exam"] = [r["시험일"], r["시험일"]]
        rd[f"{phase}_pass"] = r["합격자발표일"] or None
    out: dict[str, list[dict]] = {}
    for (cid, _), rd in sorted(rounds.items()):
        out.setdefault(cid, []).append(rd)
    return out
