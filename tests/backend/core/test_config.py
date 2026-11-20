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


@pytest.mark.parametrize(
    "name,error_type,words",
    [
        ("moderation_timeout_seconds", "float_parsing", "valid number"),
        ("embedding_timeout_seconds", "float_parsing", "valid number"),
        ("embedding_dimensions", "int_parsing", "valid integer"),
    ],
)
def test_invalid_number_names_the_setting(monkeypatch, name, error_type, words):
    monkeypatch.setenv(name.upper(), "abc")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    [error] = exc_info.value.errors()
    assert error["loc"] == (name,)
    assert error["type"] == error_type
    assert error["input"] == "abc"
    message = str(exc_info.value)
    assert name in message and words in message
