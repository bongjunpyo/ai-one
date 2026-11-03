"""/me/portfolio.pdf — 포트폴리오 PDF 만들기 · 내려받기 (명세 portfolio 태그 exportPortfolioPdf, 계획서 BE-10).

PDF 파일은 보관하지 않고 스냅샷만 portfolio_exports에 남긴다(결정 40). 승인 전 사용자는 403(C40).
"""

from datetime import date
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from server.core.deps import approved_user, get_db, today_dep
from server.db.models import User
from server.services import portfolio as svc

router = APIRouter(prefix="/me", tags=["portfolio"])

Section = Literal["profile", "courses", "certs", "activities", "roadmap"]


class PortfolioIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=40)     # PDF에만 — 서버에 저장하지 않는다
    sections: list[Section] = Field(default_factory=lambda: ["profile", "courses", "certs", "activities", "roadmap"])


@router.post("/portfolio.pdf", operation_id="exportPortfolioPdf",
             response_class=Response, responses={200: {"content": {"application/pdf": {}}}})
def export_portfolio_pdf(body: PortfolioIn, user: User = Depends(approved_user), db: Session = Depends(get_db),
                         today: date = Depends(today_dep)) -> Response:
    snapshot = svc.build_snapshot(db, user, body.sections, today)
    db.commit()                                                  # 읽기 끝 — 렌더(Pi에서 수십 초) 동안 DB 연결을 풀에 돌려준다
    name = (body.display_name or "").strip() or None
    pdf = svc.render_pdf(svc.render_html(snapshot, name))        # 실패하면 500 — 기록도 남기지 않는다
    svc.record_export(db, user, snapshot)
    db.commit()
    filename = f"AION_포트폴리오_{today:%Y%m%d}.pdf"
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f"attachment; filename=\"AION_portfolio_{today:%Y%m%d}.pdf\"; "
                               f"filename*=UTF-8''{quote(filename)}",
        "Cache-Control": "no-store",
    })
