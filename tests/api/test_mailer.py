"""BE-03 메일러 — SMTP 없음(개발·테스트 outbox · 운영 MailUnavailable) · 포트별 연결 방식."""

import smtplib
from email.message import EmailMessage
from email.utils import parseaddr

import pytest

from server.core import mailer
from server.core.settings import Settings

DEV = Settings(app_env="test", smtp_host="")


@pytest.fixture(autouse=True)
def _clear_outbox():
    mailer.outbox.clear()
    yield
    mailer.outbox.clear()


def test_mailer_without_smtp_uses_outbox(capsys):
    mailer.send_code("t1@mjc.ac.kr", "012345", "signup", cfg=DEV)
    assert mailer.outbox[-1]["to"] == "t1@mjc.ac.kr"
    assert mailer.outbox[-1]["code"] == "012345"
    assert mailer.outbox[-1]["purpose"] == "signup"
    assert "012345" in capsys.readouterr().out          # 개발·테스트만 콘솔에 코드


def test_message_subject_sender_body():
    cfg = Settings(app_env="test", smtp_from="noreply@example.com")
    msg = mailer.build_message("t1@mjc.ac.kr", "012345", "reset_password", cfg=cfg)
    assert msg["Subject"] == "[fde]에서 인증번호 발송하였습니다."
    assert "012345" not in msg["Subject"]
    assert parseaddr(msg["From"]) == ("fde.stdrd.store", "noreply@example.com")
    assert msg["To"] == "t1@mjc.ac.kr"
    body = msg.get_content()
    assert "012345" in body and "3분 안에 입력" in body


def test_prod_without_smtp_raises_and_prints_nothing(capsys):
    prod = Settings(app_env="prod", jwt_secret="x" * 32, cookie_secure=True, smtp_host="")
    with pytest.raises(mailer.MailUnavailable):
        mailer.send_code("t1@mjc.ac.kr", "012345", "signup", cfg=prod)
    assert mailer.outbox == []
    assert "012345" not in capsys.readouterr().out      # 결정 41 — 운영 로그에 인증번호 금지


class FakeSMTP:
    """smtplib.SMTP / SMTP_SSL 대역. 연결 방식과 호출 순서만 기록한다."""
    calls: list = []
    fail_on: str | None = None
    auth = True

    def __init__(self, host, port, timeout=None, **_):
        FakeSMTP.calls.append(("connect", type(self).__name__, host, port, timeout))

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, **_):
        FakeSMTP.calls.append(("starttls",))

    def ehlo_or_helo_if_needed(self):
        pass

    def has_extn(self, name):
        return name == "auth" and FakeSMTP.auth

    def login(self, user, pw):
        if FakeSMTP.fail_on == "login":
            raise smtplib.SMTPAuthenticationError(535, b"bad")
        FakeSMTP.calls.append(("login", user))

    def send_message(self, msg: EmailMessage):
        FakeSMTP.calls.append(("send", msg["To"]))


class FakeSSL(FakeSMTP):
    pass


@pytest.fixture
def fake_smtp(monkeypatch):
    FakeSMTP.calls, FakeSMTP.fail_on, FakeSMTP.auth = [], None, True
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", FakeSSL)
    return FakeSMTP


def _cfg(**kw):
    base = dict(app_env="test", smtp_host="smtp.example.com", smtp_user="u", smtp_password="p",
                smtp_from="noreply@example.com")
    return Settings(**(base | kw))


def test_587_uses_starttls(fake_smtp):
    mailer.send_code("t1@mjc.ac.kr", "012345", "signup", cfg=_cfg(smtp_port=587))
    assert [c[0] for c in fake_smtp.calls] == ["connect", "starttls", "login", "send"]
    assert fake_smtp.calls[0][1:4] == ("FakeSMTP", "smtp.example.com", 587)
    assert mailer.outbox == []                          # 실제 발송 경로는 outbox에 남기지 않는다


def test_465_uses_ssl(fake_smtp):
    mailer.send_code("t1@mjc.ac.kr", "012345", "signup", cfg=_cfg(smtp_port=465))
    assert fake_smtp.calls[0][1] == "FakeSSL"
    assert "starttls" not in [c[0] for c in fake_smtp.calls]


def test_mailpit_no_tls_no_login(fake_smtp):
    mailer.send_code("t1@mjc.ac.kr", "012345", "signup",
                     cfg=_cfg(smtp_host="mailpit", smtp_port=1025, smtp_use_tls=False, smtp_user="", smtp_password=""))
    assert [c[0] for c in fake_smtp.calls] == ["connect", "send"]


def test_smtp_failure_raises_mail_unavailable(fake_smtp):
    fake_smtp.fail_on = "login"
    with pytest.raises(mailer.MailUnavailable):
        mailer.send_code("t1@mjc.ac.kr", "012345", "signup", cfg=_cfg())


def test_server_without_auth_skips_login(fake_smtp):
    """로컬 .env에 SMTP_USER가 있어도 Mailpit(AUTH 없음)으로 보낼 수 있어야 한다."""
    fake_smtp.auth = False
    mailer.send_code("t1@mjc.ac.kr", "012345", "signup",
                     cfg=_cfg(smtp_host="mailpit", smtp_port=1025, smtp_use_tls=False))
    assert [c[0] for c in fake_smtp.calls] == ["connect", "send"]
