"""Uygulama ayarları: ortam değişkenlerinden ve .env dosyasından okunur."""

from functools import lru_cache

from pydantic import ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "GetIn API"
    app_version: str = "0.1.0"
    environment: str = "development"

    # docker-compose `postgresql://...@db:5432/...` verir; yerelde localhost varsayılır.
    database_url: str = "postgresql+psycopg://getin:getin@localhost:5432/getin"
    jwt_secret: str = "change-me"

    # Virgülle ayrılmış liste: web (Vite) ve Expo geliştirme sunucuları.
    cors_origins: str = "http://localhost:5173,http://localhost:8081,http://localhost:19006"

    # Gemini API anahtarı moderasyon (issue #36) ve öneriler (issue #35) için ortaktır. Anahtar
    # yoksa moderasyon yalnızca anahtar kelime listesini, öneriler kategori yedeğini kullanır.
    gemini_api_key: str | None = None

    # İçerik moderasyonu. Varsayılanlar app/moderation/classifier.py'deki DEFAULT_MODEL ve
    # DEFAULT_TIMEOUT_SECONDS ile aynıdır.
    gemini_moderation_model: str = "gemini-3.5-flash-lite"
    moderation_timeout_seconds: float = 10.0

    # Öneriler. Varsayılanlar app/recommendations/embeddings.py'deki DEFAULT_MODEL,
    # DEFAULT_DIMENSIONS ve DEFAULT_TIMEOUT_SECONDS ile aynıdır.
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768
    embedding_timeout_seconds: float = 10.0

    # Repo kökündeki .env (backend/ içinden çalıştırınca) ya da bulunulan klasördeki .env
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """postgres:// ve postgresql:// adreslerini psycopg 3 sürücüsüne yönlendirir."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @field_validator(
        "gemini_api_key",
        "gemini_moderation_model",
        "moderation_timeout_seconds",
        "gemini_embedding_model",
        "embedding_dimensions",
        "embedding_timeout_seconds",
        mode="before",
    )
    @classmethod
    def blank_means_default(cls, value: object, info: ValidationInfo) -> object:
        """Boş ya da yalnızca boşluktan oluşan değer verilmemiş sayılır (.env.example'daki
        `GEMINI_API_KEY=` gibi); diğer değerlerin başındaki ve sonundaki boşluklar atılır."""
        if isinstance(value, str):
            value = value.strip()
            if not value:
                return cls.model_fields[info.field_name].default
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
