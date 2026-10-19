""".env → 환경변수 (셸에 이미 있는 값이 우선). 키는 파일에만 두고 코드·로그에 남기지 않는다."""

import os
from pathlib import Path


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():   # utf-8-sig: 윈도 편집기가 붙이는 BOM
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
