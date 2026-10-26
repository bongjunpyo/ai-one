"""관리자 명령어 — 관리자 화면(11-06 뒤) 전에 Pi에서 학생 인증을 처리한다 (C35, BE-12).

    docker compose exec api python -m server.admin grant <email>       # 관리자 지정
    docker compose exec api python -m server.admin list                # 대기 목록 (이름 · 이메일은 안 보여 줌)
    docker compose exec api python -m server.admin approve <번호>
    docker compose exec api python -m server.admin reject <번호> "<사유>"

가린 사진은 관리자로 로그인한 브라우저에서 /api/v1/admin/verifications/<번호>/image 로 본다.
"""

import argparse
from datetime import UTC, datetime

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from server.core.errors import ApiError
from server.core.settings import Settings, settings
from server.db.models import User
from server.services import verification as svc


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m server.admin", description="학생 인증 관리자 명령어")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("grant", help="관리자 지정").add_argument("email")
    sub.add_parser("list", help="인증 대기 목록")
    sub.add_parser("approve", help="승인").add_argument("verification_id", type=int)
    r = sub.add_parser("reject", help="반려")
    r.add_argument("verification_id", type=int)
    r.add_argument("reason")
    return p


def main(argv: list[str] | None = None, *, engine: Engine | None = None, cfg: Settings | None = None) -> int:
    args = _parser().parse_args(argv)
    cfg = cfg or settings
    if engine is None:
        from server.core.deps import get_engine
        engine = get_engine()
    now = datetime.now(UTC)
    with Session(engine, expire_on_commit=False) as db:
        try:
            if args.cmd == "grant":
                user = db.scalars(select(User).where(User.email == args.email.strip().lower())).first()
                if user is None:
                    print("없는 이메일이에요.")
                    return 1
                user.is_admin = True
                db.commit()
                print(f"관리자로 지정했어요: 사용자 #{user.user_id}")
            elif args.cmd == "list":
                items = svc.list_for_admin(db, "pending")
                for i in items:                     # 이름 · 이메일은 출력하지 않는다(터미널 기록에 남지 않게)
                    print(f"#{i['verification_id']}  {i['school']['name']}  {svc.DOC_LABEL[i['doc_type']]}  "
                          f"학교일치={'O' if i['school_match'] else 'X'}  이름일치={'O' if i['name_match'] else 'X'}  "
                          f"{i['created_at'][:16]}")
                print(f"대기 {len(items)}건")
            elif args.cmd == "approve":
                svc.approve(db, args.verification_id, None, now, cfg)
                print(f"#{args.verification_id} 승인했어요.")
            else:
                svc.reject(db, args.verification_id, None, args.reason.strip(), now, cfg)
                print(f"#{args.verification_id} 반려했어요.")
        except ApiError as e:
            print(e.message)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
