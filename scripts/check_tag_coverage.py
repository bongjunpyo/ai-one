"""태그 커버리지 점검 (design-3 §3.1 ②, 임시판).

학교 데이터(`--depts` 폴더의 학과 JSON)의 직무 라벨(talent_types + careers)이 태그 하나 이상에
닿는지 센다. 임시 규칙(tags_trial_match.json)을 쓰며 NCS 연결이 생기면 교체한다.
    python scripts/check_tag_coverage.py --depts <hackathon_mjc/data/depts> [--dept itc]
"""
import argparse, glob, json, re, unicodedata
from pathlib import Path

EXCLUDE = {"공통"}  # 직무가 아닌 라벨 (3.2 제외 라벨)

def norm(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depts", required=True)
    ap.add_argument("--dept")
    a = ap.parse_args()
    root = Path(__file__).resolve().parent.parent / "data" / "dict"
    match = json.loads((root / "tags_trial_match.json").read_text(encoding="utf-8"))["match"]
    unreached, total = [], 0
    for f in sorted(glob.glob(str(Path(a.depts) / "*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if not isinstance(d, dict) or "dept_id" not in d:
            continue
        if a.dept and d["dept_id"] != a.dept:
            continue
        labels = {norm(l) for k in ("talent_types", "careers") for l in d.get(k) or []} - EXCLUDE
        for lab in sorted(labels):
            total += 1
            tags = [t for t, kws in match.items() if any(norm(k) in lab for k in kws)]
            if a.dept:
                print(f"{lab:<28} -> {', '.join(tags) or '(도달 못 함)'}")
            if not tags:
                unreached.append((d["dept_name"], lab))
    print(f"\n라벨 {total}개 중 도달 {total - len(unreached)}, 미도달 {len(unreached)}")
    for dn, lab in unreached:
        print(f"  미도달: {dn} / {lab}")

if __name__ == "__main__":
    main()
