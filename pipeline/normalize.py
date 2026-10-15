"""이름 정규화 — 과목명·자격명 매칭에 쓰는 단 하나의 함수.

정규화 값은 매칭·검색용이다. 화면에는 항상 원문을 쓴다.
"""

import re
import unicodedata

_ROMAN_VALUE = {"I": 1, "V": 5, "X": 10}
# 끝에 붙은 로마숫자만 숫자로 바꾼다. `IT활용`처럼 앞머리 영문은 건드리지 않는다.
_TRAILING_ROMAN = re.compile(r"(?<=[^A-Za-z])([IVX](?:\s*[IVX])*)\s*$")
_DROP = re.compile(r"[\s·•ㆍ・･,\-_/]")


def _roman_to_int(s: str) -> int:
    # 글자 수로 세면 IV와 II가 같아진다 → 감산 규칙으로 계산
    total = prev = 0
    for ch in reversed(re.sub(r"\s", "", s).upper()):
        v = _ROMAN_VALUE[ch]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKC", name).strip()
    s = _TRAILING_ROMAN.sub(lambda m: str(_roman_to_int(m.group(1))), s)
    return _DROP.sub("", s).lower()


def split_aliases(name: str) -> tuple[str, list[str]]:
    """`토익(TOEIC)` → (`토익`, [`toeic`]). 닫는 괄호가 없는 원문도 처리한다."""
    m = re.match(r"^(.*?)\((.*?)\)?$", unicodedata.normalize("NFKC", name).strip())
    if not m or not m.group(1).strip():
        return norm(name), []
    inner = norm(m.group(2))
    return norm(m.group(1)), [inner] if inner else []
