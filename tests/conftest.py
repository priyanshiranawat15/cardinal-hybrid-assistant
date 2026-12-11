import os
from pathlib import Path

import pytest

# Keep test collection independent from the operator's live deployment .env.
os.environ["STATE_DIR"] = "/tmp/cardinal-pytest-state"
os.environ["PERSIST_MOUNT"] = "/tmp/cardinal-pytest-persist"
os.environ["HERMES_HOME"] = "/tmp/cardinal-pytest-state/hermes"
os.environ["ASSISTANT_API_KEY"] = "cardinal-test-bearer-key-32-characters"

from cardinal.config import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    state = tmp_path / "state"
    persist = tmp_path / "persist"
    persist.mkdir()
    value = Settings(
        STATE_DIR=state,
        PERSIST_MOUNT=persist,
        HERMES_HOME=state / "hermes",
        NVIDIA_API_KEY="test-key",
        EMAIL_ALLOWED_RECIPIENTS=["allowed@example.test"],
        TELEGRAM_ALLOWED_USER_IDS=[123],
    )
    value.prepare_dirs()
    return value
