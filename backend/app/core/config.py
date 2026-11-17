"""Uygulama ayarları: ortam değişkenlerinden ve .env dosyasından okunur."""

from functools import lru_cache

from pydantic import field_validator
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

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
