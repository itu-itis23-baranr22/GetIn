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


def test_env_file_does_not_depend_on_working_directory(tmp_path, monkeypatch):
    """#60: .env yolları çalışma klasörüne göre değil, config.py'nin konumuna göre çözülür."""
    repo_dir = tmp_path / "repo"
    repo_dir.mkdir()
    (tmp_path / ".env").write_text("DATABASE_URL=not-a-url\n", encoding="utf-8")
    (repo_dir / ".env").write_text("DATABASE_URL=not-a-url\n", encoding="utf-8")
    monkeypatch.chdir(repo_dir)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert Settings().database_url != "not-a-url"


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


def test_production_refuses_the_default_jwt_secret():
    # NFR-04: the app must not start in production with the placeholder secret.
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None, environment="production", jwt_secret="change-me")


def test_production_accepts_a_real_jwt_secret():
    settings = Settings(
        _env_file=None, environment="production", jwt_secret="x" * 32, email_hash_key="y" * 32
    )
    assert settings.jwt_secret == "x" * 32


def test_production_refuses_the_default_email_hash_key():
    # FR-56: hashes of banned and university addresses need a real secret in production.
    with pytest.raises(ValidationError, match="EMAIL_HASH_KEY"):
        Settings(_env_file=None, environment="production", jwt_secret="x" * 32)


def test_development_allows_the_default_email_hash_key():
    settings = Settings(_env_file=None, environment="development")
    assert settings.email_hash_key == "change-me-email-hash-key"


def test_development_allows_the_default_jwt_secret():
    settings = Settings(_env_file=None, environment="development", jwt_secret="change-me")
    assert settings.jwt_secret == "change-me"
