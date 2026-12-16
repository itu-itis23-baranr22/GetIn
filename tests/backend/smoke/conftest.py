"""Smoke betiğinin testleri (#54): ilan testlerinin uygulama, veritabanı ve kategori verisi."""

from ..listings.conftest import (  # noqa: F401
    client,
    keyword_moderation,
    seed_categories,
    session_factory,
)
