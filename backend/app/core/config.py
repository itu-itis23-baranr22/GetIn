"""Uygulama ayarları: ortam değişkenlerinden ve .env dosyasından okunur."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env yolları çalışma klasörüne göre değil, bu dosyanın konumuna göre çözülür (#60).
BACKEND_DIR = Path(__file__).resolve().parents[2]  # backend/
REPO_ROOT = BACKEND_DIR.parent  # repo kökü


class Settings(BaseSettings):
    app_name: str = "GetIn API"
    app_version: str = "0.1.0"
    environment: str = "development"

    # docker-compose `postgresql://...@db:5432/...` verir; yerelde localhost varsayılır.
    database_url: str = "postgresql+psycopg://getin:getin@localhost:5432/getin"
    jwt_secret: str = "change-me"

    # Virgülle ayrılmış liste: web (Vite) ve Expo geliştirme sunucuları.
    cors_origins: str = "http://localhost:5173,http://localhost:8081,http://localhost:19006"

    # Önce repo kökündeki .env, sonra backend/.env (sonraki dosya öncekini ezer).
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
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
