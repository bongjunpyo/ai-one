"""course_id 규칙 — 코드가 만든다(AI가 짓지 않는다). 해커톤 규칙과 같은 결과를 낸다.

- 같은 과목명 → 같은 id (교육과정 연도가 달라도 동일 → 이수 기록이 연도를 넘어 이어진다)
- 괄호 안 내용은 살린다(`보육교사(인성)론`처럼 과목을 구분하는 정보)
- 같은 교육과정 안 동명 과목은 (학년, 학기, 원래 순서)로 -2, -3
"""

import re
import unicodedata

from pipeline.normalize import _TRAILING_ROMAN, _roman_to_int


def course_slug(name: str) -> str:
    s = unicodedata.normalize("NFKC", name).strip()
    s = _TRAILING_ROMAN.sub(lambda m: str(_roman_to_int(m.group(1))), s)
    return re.sub(r"[\s·,\-_/()\[\]]", "", s).lower()


def assign_course_ids(dept_id: str, courses: list[dict]) -> list[dict]:
    order = sorted(range(len(courses)),
                   key=lambda i: (courses[i]["year"] or 0, courses[i]["semester"] or 0, i))
    seen: dict[str, int] = {}
    for i in order:
        base = f"{dept_id}-{course_slug(courses[i]['name'])}"
        seen[base] = seen.get(base, 0) + 1
        courses[i]["course_id"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
    return courses
