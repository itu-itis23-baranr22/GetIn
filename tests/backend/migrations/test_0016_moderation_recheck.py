"""Migration 0016 (pending moderation rechecks, flag source normalization, keyword seeding; #112)
on SQLite.

Uses the database fixture of test_0009_profiles.py (SQLite foreign keys enabled).
"""

import importlib.util
import uuid
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.script import ScriptDirectory
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.moderation import DEFAULT_KEYWORDS
from app.moderation.text import normalize

from .test_0009_profiles import database, foreign_key_problems, tables  # noqa: F401

MIGRATION_PATH = (
    Path(__file__).resolve().parents[3]
    / "backend"
    / "alembic"
    / "versions"
    / "0016_moderation_recheck.py"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location("migration_0016", MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_0016_is_single_head_and_gapless_chain(database):  # noqa: F811
    config, _ = database
    script = ScriptDirectory.from_config(config)

    # 0017 (#56) follows it; the head is checked in test_0017_more_categories.py.
    assert script.get_revision("0017_more_categories").down_revision == "0016_moderation_recheck"
    assert script.get_revision("0016_moderation_recheck").down_revision == "0015_push_deliveries"
    numbers = [revision.revision[:4] for revision in script.walk_revisions()]
    assert numbers == [f"{number:04}" for number in range(len(numbers), 0, -1)]


def test_0016_frozen_keyword_list_is_self_contained_and_matches_new_defaults():
    source_text = MIGRATION_PATH.read_text(encoding="utf-8")
    assert "default_keywords" not in source_text

    migration = _load_migration()
    new_keywords = migration.NEW_KEYWORDS
    assert len(new_keywords) == 19
    # Every frozen entry is normalized accurately and exists in DEFAULT_KEYWORDS with same category.
    defaults_by_norm = {normalize(kw.text): (kw.text, kw.category.value) for kw in DEFAULT_KEYWORDS}
    seen: set[str] = set()
    for keyword, normalized, category in new_keywords:
        assert normalized == normalize(keyword)
        assert normalized not in seen
        seen.add(normalized)
        assert defaults_by_norm[normalized] == (keyword, category)
    # None of the original 25 keywords or removed risky words are in NEW_KEYWORDS.
    assert seen.isdisjoint(
        {
            "aptal",
            "salak",
            "idiot",
            "bedava bahis",
            "kokain",
            "nudes",
            "ezik",
            "kimlik numarasi",
            "loser",
            "nude",
            "stupid",
            "pathetic",
            "free bet",
            "detox tea",
        }
    )


def test_0016_creates_pending_table_migrates_sources_and_seeds_only_new_keywords(database):  # noqa: F811
    config, engine = database
    migration = _load_migration()
    new_norms = {normalized for _, normalized, _ in migration.NEW_KEYWORDS}

    command.upgrade(config, "0015_push_deliveries")

    ai_case_id = uuid.uuid4().hex
    kw_case_id = uuid.uuid4().hex
    report_case_id = uuid.uuid4().hex
    with engine.begin() as connection:
        for case_id, kind, source in (
            (ai_case_id, "flagged_content", "ai_classification"),
            (kw_case_id, "flagged_content", "keyword_list"),
            (report_case_id, "report", "report"),
        ):
            connection.execute(
                sa.text(
                    "INSERT INTO moderation_cases "
                    "(id, kind, content_type, content_id, reason, source, status, created_at) "
                    "VALUES (:id, :kind, 'listing', :cid, 'spam', :source, "
                    "'open', CURRENT_TIMESTAMP)"
                ),
                {"id": case_id, "kind": kind, "cid": uuid.uuid4().hex, "source": source},
            )
        # Simulate an existing DB upgraded from 0015:
        # - remove all new #112 keywords except one ("beyinsiz") that a moderator already added;
        # - remove an old 0008 keyword ("aptal") that a moderator intentionally deleted;
        # - add a custom moderator keyword ("ozel reklam").
        for norm in new_norms - {"beyinsiz"}:
            connection.execute(
                sa.text("DELETE FROM moderation_keywords WHERE normalized = :n"), {"n": norm}
            )
        connection.execute(sa.text("DELETE FROM moderation_keywords WHERE normalized = 'aptal'"))
        connection.execute(
            sa.text(
                "INSERT INTO moderation_keywords (id, keyword, normalized, category, created_at) "
                "VALUES (:id, 'Özel Reklam', 'ozel reklam', 'spam', CURRENT_TIMESTAMP)"
            ),
            {"id": uuid.uuid4().hex},
        )

    command.upgrade(config, "head")

    assert "pending_moderation_checks" in tables(engine)
    assert "push_deliveries" in tables(engine)
    assert foreign_key_problems(engine) == []

    inspector = sa.inspect(engine)
    columns = {col["name"]: col for col in inspector.get_columns("pending_moderation_checks")}
    assert {"content_type", "content_id", "created_at", "claimed_until"} <= set(columns)
    assert columns["claimed_until"]["nullable"] is True

    with engine.connect() as connection:
        sources = dict(connection.execute(sa.text("SELECT id, source FROM moderation_cases")).all())
        stored_keywords = set(
            connection.execute(sa.text("SELECT normalized FROM moderation_keywords"))
            .scalars()
            .all()
        )

    assert sources == {
        ai_case_id: "gemini",
        kw_case_id: "keyword_fallback",
        report_case_id: "report",
    }
    # All 19 new keywords are present (including the pre-existing "beyinsiz" via ON CONFLICT).
    assert new_norms <= stored_keywords
    # Moderator's deletion of old keyword "aptal" was respected (not re-added!).
    assert "aptal" not in stored_keywords
    # Remaining old keywords and moderator's custom keyword stayed intact.
    assert {"salak", "bedava bahis", "ozel reklam"} <= stored_keywords


def test_0016_pending_table_constraints(database):  # noqa: F811
    config, engine = database
    command.upgrade(config, "head")
    content_id = uuid.uuid4().hex

    with engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO pending_moderation_checks (content_type, content_id, created_at) "
                "VALUES ('listing', :cid, CURRENT_TIMESTAMP)"
            ),
            {"cid": content_id},
        )

    # Duplicate (content_type, content_id) rejected by primary key.
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO pending_moderation_checks (content_type, content_id, created_at) "
                "VALUES ('listing', :cid, CURRENT_TIMESTAMP)"
            ),
            {"cid": content_id},
        )

    # Unsupported content_type rejected by CHECK constraint.
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO pending_moderation_checks (content_type, content_id, created_at) "
                "VALUES ('club', :cid, CURRENT_TIMESTAMP)"
            ),
            {"cid": uuid.uuid4().hex},
        )


def test_downgrade_removes_only_0016_and_preserves_moderator_added_keywords(database):  # noqa: F811
    """PR #124 small note 3: if a moderator already added one of the new keywords before 0016
    ran, upgrade skips it via ON CONFLICT DO NOTHING and downgrade must NOT delete that row."""
    config, engine = database
    migration = _load_migration()
    new_norms = {normalized for _, normalized, _ in migration.NEW_KEYWORDS}

    command.upgrade(config, "0015_push_deliveries")
    moderator_brainless_id = uuid.uuid4().hex
    with engine.begin() as connection:
        # Simulate pre-112 DB where none of the 19 new keywords existed, EXCEPT a moderator had
        # manually added "brainless" and a custom keyword "ozel reklam".
        for norm in new_norms:
            connection.execute(
                sa.text("DELETE FROM moderation_keywords WHERE normalized = :n"), {"n": norm}
            )
        connection.execute(
            sa.text(
                "INSERT INTO moderation_keywords (id, keyword, normalized, category, created_at) "
                "VALUES (:id, 'Brainless', 'brainless', 'harassment_or_hate', CURRENT_TIMESTAMP)"
            ),
            {"id": moderator_brainless_id},
        )
        connection.execute(
            sa.text(
                "INSERT INTO moderation_keywords (id, keyword, normalized, category, created_at) "
                "VALUES (:id, 'Özel Reklam', 'ozel reklam', 'spam', CURRENT_TIMESTAMP)"
            ),
            {"id": uuid.uuid4().hex},
        )

    command.upgrade(config, "head")
    recheck_case_id = uuid.uuid4().hex
    kw_case_id = uuid.uuid4().hex
    with engine.begin() as connection:
        for case_id, source in (
            (recheck_case_id, "gemini_recheck"),
            (kw_case_id, "keyword_fallback"),
        ):
            connection.execute(
                sa.text(
                    "INSERT INTO moderation_cases "
                    "(id, kind, content_type, content_id, reason, source, status, created_at) "
                    "VALUES (:id, 'flagged_content', 'listing', :cid, 'spam', :source, "
                    "'open', CURRENT_TIMESTAMP)"
                ),
                {"id": case_id, "cid": uuid.uuid4().hex, "source": source},
            )
        rows_after_upgrade = dict(
            connection.execute(sa.text("SELECT normalized, id FROM moderation_keywords")).all()
        )
    assert new_norms <= set(rows_after_upgrade)
    assert rows_after_upgrade["brainless"] == moderator_brainless_id

    command.downgrade(config, "0015_push_deliveries")

    assert "pending_moderation_checks" not in tables(engine)
    assert "push_deliveries" in tables(engine)
    assert "no_show_disputes" in tables(engine)
    with engine.connect() as connection:
        sources = dict(connection.execute(sa.text("SELECT id, source FROM moderation_cases")).all())
        rows_after_downgrade = dict(
            connection.execute(sa.text("SELECT normalized, id FROM moderation_keywords")).all()
        )
    assert sources == {
        recheck_case_id: "ai_classification",
        kw_case_id: "keyword_list",
    }
    # Downgrade removed ONLY the 18 rows inserted by 0016; the moderator's pre-existing
    # "brainless" row, old 0008 words, and custom "ozel reklam" row all survive untouched!
    assert (new_norms - {"brainless"}).isdisjoint(set(rows_after_downgrade))
    assert rows_after_downgrade["brainless"] == moderator_brainless_id
    assert {"aptal", "salak", "bedava bahis", "ozel reklam"} <= set(rows_after_downgrade)

    command.upgrade(config, "head")
    assert "pending_moderation_checks" in tables(engine)
    with engine.connect() as connection:
        restored = dict(
            connection.execute(sa.text("SELECT normalized, id FROM moderation_keywords")).all()
        )
    assert new_norms <= set(restored)
    assert restored["brainless"] == moderator_brainless_id
    assert "ozel reklam" in restored
