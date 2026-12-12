"""Hesap silme testleri (US-06). Auth ve ilan testlerinin fixture'larını kullanır."""

from ..listings import conftest as listing_fixtures

# Uygulama, veritabanı, saat, kategoriler ve moderasyon (autouse olanlar dahil).
client = listing_fixtures.client
clock = listing_fixtures.clock
session_factory = listing_fixtures.session_factory
seed_categories = listing_fixtures.seed_categories
keyword_moderation = listing_fixtures.keyword_moderation
organizer = listing_fixtures.organizer
other_user = listing_fixtures.other_user
