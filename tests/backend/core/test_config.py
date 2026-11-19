import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize(
    "url",
    [
        "postgres://u:p@host:5432/db",
        "postgresql://u:p@host:5432/db",
        "postgresql+psycopg://u:p@host:5432/db",
    ],
)
def test_database_url_uses_psycopg_driver(url):
    settings = Settings(database_url=url)
    assert settings.database_url == "postgresql+psycopg://u:p@host:5432/db"


def test_cors_origins_are_split_and_trimmed():
    settings = Settings(cors_origins=" http://a.com , http://b.com ,")
    assert settings.cors_origin_list == ["http://a.com", "http://b.com"]


def test_invalid_moderation_timeout_names_the_setting(monkeypatch):
    monkeypatch.setenv("MODERATION_TIMEOUT_SECONDS", "abc")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    [error] = exc_info.value.errors()
    assert error["loc"] == ("moderation_timeout_seconds",)
    assert error["type"] == "float_parsing"
    assert error["input"] == "abc"
    message = str(exc_info.value)
    assert "moderation_timeout_seconds" in message and "valid number" in message
