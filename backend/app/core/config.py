"""Uygulama ayarları: ortam değişkenlerinden ve .env dosyasından okunur."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import (
    EmailStr,
    Field,
    SecretStr,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

# .env yolları çalışma klasörüne göre değil, bu dosyanın konumuna göre çözülür (#60).
BACKEND_DIR = Path(__file__).resolve().parents[2]  # backend/
REPO_ROOT = BACKEND_DIR.parent  # repo kökü

DEFAULT_JWT_SECRET = "change-me"
DEFAULT_EMAIL_HASH_KEY = "change-me-email-hash-key"


class Settings(BaseSettings):
    app_name: str = "GetIn API"
    app_version: str = "0.1.0"
    environment: str = "development"

    # docker-compose `postgresql://...@db:5432/...` verir; yerelde localhost varsayılır.
    database_url: str = "postgresql+psycopg://getin:getin@localhost:5432/getin"
    jwt_secret: str = DEFAULT_JWT_SECRET
    # Oturum süresi (NFR-03) ve bcrypt maliyeti (NFR-01; testlerde 4'e düşürülür). 12, Render'ın
    # ücretsiz CPU'sunda yanlış şifre yanıtını 2-7 saniyeye çıkarıyordu (#163); 10 OWASP'ın alt
    # sınırıdır. Eski maliyetle saklanan hash'ler ilk başarılı girişte yenilenir.
    access_token_ttl_hours: int = 24
    bcrypt_rounds: int = Field(default=10, ge=4, le=31)

    # API'nin dışarıdan görünen adresi (#167): yüklenen profil fotoğraflarının photoUrl'si bununla
    # kurulur. Sondaki "/" atılır.
    public_api_url: str = "http://localhost:8000"

    # E-postadaki doğrulama ve şifre sıfırlama linklerinin açılacağı istemci adresi (#29).
    frontend_url: str = "http://localhost:5173"
    # Okul e-postası ve yasaklı adreslerin HMAC anahtarı (FR-56). Değişirse eski kayıtlar
    # eşleşmez; production'da bir kez belirlenip sabit kalmalı.
    email_hash_key: str = DEFAULT_EMAIL_HASH_KEY

    # E-posta gönderimi (#37): anahtar varsa Brevo, yoksa ConsoleEmailSender. `email_from` Brevo'da
    # doğrulanmış gönderen adresidir; anahtarla birlikte zorunludur.
    brevo_api_key: SecretStr | None = None
    email_from: EmailStr | None = None
    email_from_name: str = "GetIn"
    email_timeout_seconds: float = Field(default=10.0, gt=0, allow_inf_nan=False)

    # Arka plan görevi (#42): zaman aşımları, hatırlatmalar ve push gönderimi. Testler kapatır.
    background_jobs_enabled: bool = True
    background_jobs_interval_seconds: float = 30.0
    push_sender: Literal["logging", "expo"] = "logging"
    expo_push_timeout_seconds: float = Field(default=5.0, gt=0, allow_inf_nan=False)
    expo_push_access_token: SecretStr | None = None

    # Pano mesajı silme süresi (FR-32, US-37, #164). Yazar mesajını gönderdikten sonra bu kadar
    # saat silebilir. Organizatör `board_organizer_deletes_anytime` açıkken her mesajı süresiz
    # siler; kapalıyken kendi mesajları dahil aynı süre ona da uygulanır. PO kararı kesinleşene
    # kadar ikisi de ayardan okunur.
    board_delete_window_hours: int = Field(default=3, gt=0)
    board_organizer_deletes_anytime: bool = True

    # Virgülle ayrılmış liste: web (Vite) ve Expo geliştirme sunucuları.
    cors_origins: str = "http://localhost:5173,http://localhost:8081,http://localhost:19006"

    # Gemini API anahtarı moderasyon (issue #36), öneriler (issue #35) ve açıklamadan ilan formu
    # (issue #48) için ortaktır. Anahtar yoksa moderasyon yalnızca anahtar kelime listesini,
    # öneriler kategori yedeğini kullanır; form doldurma 503 döner ve form elle doldurulur.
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

    # Açıklamadan ilan formu doldurma (#48). Varsayılanlar app/listing_ai/extractor.py'deki
    # DEFAULT_MODEL ve DEFAULT_TIMEOUT_SECONDS ile aynıdır; zaman aşımı API'nin alt sınırıdır.
    gemini_extraction_model: str = "gemini-3.5-flash-lite"
    extraction_timeout_seconds: float = 10.0

    # Önce repo kökündeki .env, sonra backend/.env (sonraki dosya öncekini ezer).
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        # Ayar hatalarının metnine değerler (anahtarlar, veritabanı adresi) yazılmasın.
        hide_input_in_errors=True,
    )

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """postgres:// ve postgresql:// adreslerini psycopg 3 sürücüsüne yönlendirir."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @field_validator("public_api_url")
    @classmethod
    def strip_trailing_slash(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @field_validator(
        "public_api_url",
        "expo_push_access_token",
        "brevo_api_key",
        "email_from",
        "email_from_name",
        "email_timeout_seconds",
        "gemini_api_key",
        "gemini_moderation_model",
        "moderation_timeout_seconds",
        "gemini_embedding_model",
        "embedding_dimensions",
        "embedding_timeout_seconds",
        "gemini_extraction_model",
        "extraction_timeout_seconds",
        "board_delete_window_hours",
        "board_organizer_deletes_anytime",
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

    @model_validator(mode="after")
    def require_real_jwt_secret_in_production(self) -> "Settings":
        """NFR-04: production'da varsayılan JWT_SECRET veya EMAIL_HASH_KEY ile uygulama açılmaz."""
        if self.environment.strip().lower() == "production":
            if self.jwt_secret == DEFAULT_JWT_SECRET:
                raise ValueError(
                    "JWT_SECRET must be set to a real secret when ENVIRONMENT=production"
                )
            if self.email_hash_key == DEFAULT_EMAIL_HASH_KEY:
                raise ValueError(
                    "EMAIL_HASH_KEY must be set to a real secret when ENVIRONMENT=production"
                )
        return self

    @model_validator(mode="after")
    def require_sender_with_brevo_key(self) -> "Settings":
        """Anahtar olup gönderen adresi olmazsa hiçbir e-posta gitmez; açılışta fark edilsin."""
        if self.brevo_api_key is not None and self.email_from is None:
            raise ValueError("EMAIL_FROM must be set when BREVO_API_KEY is set")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
