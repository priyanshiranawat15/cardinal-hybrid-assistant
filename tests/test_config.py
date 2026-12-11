from cardinal.config import Settings


def test_comma_separated_allowlists_from_environment(monkeypatch):
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "123, 456")
    monkeypatch.setenv(
        "EMAIL_ALLOWED_RECIPIENTS",
        "Allowed@Example.test, second@example.test",
    )

    settings = Settings(_env_file=None)

    assert settings.TELEGRAM_ALLOWED_USER_IDS == [123, 456]
    assert settings.EMAIL_ALLOWED_RECIPIENTS == [
        "allowed@example.test",
        "second@example.test",
    ]
