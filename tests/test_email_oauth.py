from cardinal.audit import AuditLog
from cardinal.integrations import EmailSkill
from cardinal.security import ApprovalGate


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"access_token": "temporary-access-token"}


class FakeMailbox:
    mechanism = None
    auth = None

    def authenticate(self, mechanism, callback):
        self.mechanism = mechanism
        self.auth = callback(b"")


def test_gmail_imap_uses_oauth_refresh_token(settings, monkeypatch):
    settings.EMAIL_USERNAME = "synthetic@example.test"
    settings.GMAIL_OAUTH_CLIENT_ID = "client-id"
    settings.GMAIL_OAUTH_CLIENT_SECRET = "client-secret"
    settings.GMAIL_OAUTH_REFRESH_TOKEN = "refresh-token"
    monkeypatch.setattr("cardinal.integrations.httpx.post", lambda *args, **kwargs: FakeResponse())
    skill = EmailSkill(
        settings,
        AuditLog(settings.STATE_DIR / "audit.jsonl"),
        ApprovalGate(settings.EMAIL_ALLOWED_RECIPIENTS),
    )
    mailbox = FakeMailbox()

    skill._authenticate_imap(mailbox)

    assert mailbox.mechanism == "XOAUTH2"
    assert mailbox.auth == (
        b"user=synthetic@example.test\x01auth=Bearer temporary-access-token\x01\x01"
    )
