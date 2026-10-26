"""인증번호 메일 (계획서 BE-03 · C6 · C30) + 알림 메일 (학생 인증 BE-12).

SMTP_HOST 있음 → smtplib (465 SSL / 그 밖은 SMTP_USE_TLS면 STARTTLS, Mailpit은 TLS off).
SMTP_HOST 없음 → 개발·테스트는 콘솔 + outbox, 운영은 MailUnavailable (BE-04가 503 MAIL_UNAVAILABLE).
연결·인증·발송 실패도 MailUnavailable. 운영 로그에 인증번호를 남기지 않는다 (결정 41).
"""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from typing import Literal

from server.core.settings import Settings, settings

log = logging.getLogger("server.mailer")

SUBJECT = "[fde]에서 인증번호 발송하였습니다."
TIMEOUT = 10
_PURPOSE_TEXT = {"signup": "회원가입", "reset_password": "비밀번호 재설정"}

outbox: list[dict] = []                       # SMTP 없는 개발·테스트에서 보낸 메일 (테스트가 코드를 꺼낸다)


class MailUnavailable(Exception):
    pass


def build_message(to: str, code: str, purpose: Literal["signup", "reset_password"], *,
                  cfg: Settings = settings) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = SUBJECT
    msg["From"] = formataddr((cfg.smtp_from_name, cfg.smtp_from or cfg.smtp_user))
    msg["To"] = to
    msg.set_content(
        f"{_PURPOSE_TEXT[purpose]} 인증번호\n\n"
        f"    {code}\n\n"
        "3분 안에 입력해 주세요.\n"
        "요청하지 않았다면 이 메일을 무시해 주세요.\n\n"
        "fde.stdrd.store — 학교 공식 서비스가 아닙니다.\n"
    )
    return msg


def send_code(to: str, code: str, purpose: Literal["signup", "reset_password"], *,
              cfg: Settings = settings) -> None:
    if not cfg.smtp_host:
        if cfg.is_prod:
            raise MailUnavailable("SMTP_HOST 없음")
        outbox.append({"to": to, "code": code, "purpose": purpose})
        print(f"[mail:dev] {purpose} → {to} 인증번호 {code}")
        return

    _deliver(build_message(to, code, purpose, cfg=cfg), cfg)


def send_notice(to: str, subject: str, body: str, *, cfg: Settings = settings) -> None:
    """알림 메일(학생 인증 요청 · 결과). SMTP 없음: 개발·테스트는 outbox, 운영은 MailUnavailable."""
    if not cfg.smtp_host:
        if cfg.is_prod:
            raise MailUnavailable("SMTP_HOST 없음")
        outbox.append({"to": to, "subject": subject, "body": body})
        print(f"[mail:dev] 알림 → {subject}")
        return
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((cfg.smtp_from_name, cfg.smtp_from or cfg.smtp_user))
    msg["To"] = to
    msg.set_content(body + "\nfde.stdrd.store — 학교 공식 서비스가 아닙니다.\n")
    _deliver(msg, cfg)


def _deliver(msg: EmailMessage, cfg: Settings) -> None:
    try:
        if cfg.smtp_port == 465:
            conn = smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, timeout=TIMEOUT, context=ssl.create_default_context())
        else:
            conn = smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=TIMEOUT)
        with conn as s:
            if cfg.smtp_port != 465 and cfg.smtp_use_tls:
                s.starttls(context=ssl.create_default_context())
            s.ehlo_or_helo_if_needed()
            if cfg.smtp_user and s.has_extn("auth"):   # Mailpit처럼 AUTH가 없는 개발 서버면 로그인 생략
                s.login(cfg.smtp_user, cfg.smtp_password)
            s.send_message(msg)
    except (smtplib.SMTPException, OSError) as e:
        # 받는 주소·코드·비밀번호는 남기지 않는다
        log.warning("메일 발송 실패: %s", type(e).__name__)
        raise MailUnavailable(type(e).__name__) from e
