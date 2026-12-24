"""#164 (FR-32, US-37): a board message can be deleted only for a limited time after it was sent.

Settings: BOARD_DELETE_WINDOW_HOURS (default 3) and BOARD_ORGANIZER_DELETES_ANYTIME (default
true). Times come from the fake clock (`app.core.clock`).
"""

from datetime import datetime, timedelta

import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import create_app

from .conftest import assert_problem, board, joined, new_listing, posted, read

WINDOW_PASSED = "You can delete a message only within 3 hours after sending it."


@pytest.fixture
def settings(monkeypatch):
    """Changes the board settings for the running app (get_settings is read on every call)."""

    def apply(**values: object) -> None:
        for name, value in values.items():
            monkeypatch.setenv(name.upper(), str(value).lower())
        get_settings.cache_clear()

    yield apply
    get_settings.cache_clear()


def board_with_members(client, people):
    """Ece organizer; Ali and Veli approved participants."""
    organizer = people.add("Ece")
    item = new_listing(client, organizer, joinMode="open")
    ali = people.add("Ali")
    joined(client, ali, item["id"])
    veli = people.add("Veli")
    joined(client, veli, item["id"])
    return organizer, ali, veli, item


def delete(client, headers, item, message):
    return client.delete(f"{board(item['id'])}/{message['id']}", headers=headers)


def at(value: str | None) -> datetime | None:
    return None if value is None else datetime.fromisoformat(value)


def rights(client, headers, item) -> list[tuple[bool, datetime | None]]:
    return [
        (m["canDelete"], at(m["deletableUntil"]))
        for m in read(client, headers, item["id"])["items"]
    ]


# ---------------------------------------------------------------- author


def test_author_deletes_one_second_before_the_window_ends(client, people, clock):
    _, ali, _, item = board_with_members(client, people)
    message = posted(client, ali, item["id"], "Yanlış yazdım")

    clock.advance(hours=3, seconds=-1)

    assert delete(client, ali, item, message).status_code == 204


@pytest.mark.parametrize("after", [timedelta(0), timedelta(seconds=1), timedelta(hours=10)])
def test_author_cannot_delete_at_or_after_the_end(client, people, clock, after):
    organizer, ali, _, item = board_with_members(client, people)
    message = posted(client, ali, item["id"], "Geç kaldım")

    clock.advance(hours=3)
    clock.current += after
    body = assert_problem(delete(client, ali, item, message), 403, "DELETE_WINDOW_PASSED")

    assert body["detail"] == WINDOW_PASSED
    assert [m["body"] for m in read(client, organizer, item["id"])["items"]] == ["Geç kaldım"]


def test_the_window_comes_from_the_setting(client, people, clock, settings):
    settings(board_delete_window_hours=1)
    _, ali, _, item = board_with_members(client, people)
    early = posted(client, ali, item["id"], "Bir")
    clock.advance(minutes=30)
    late = posted(client, ali, item["id"], "İki")

    clock.advance(minutes=30)  # "Bir" is exactly 1 h old, "İki" 30 min
    body = assert_problem(delete(client, ali, item, early), 403, "DELETE_WINDOW_PASSED")
    assert body["detail"] == "You can delete a message only within 1 hour after sending it."
    assert delete(client, ali, item, late).status_code == 204


def test_other_participant_still_gets_forbidden(client, people, clock):
    _, ali, veli, item = board_with_members(client, people)
    message = posted(client, ali, item["id"], "Benim mesajım")

    assert_problem(delete(client, veli, item, message), 403, "FORBIDDEN")
    clock.advance(hours=5)
    assert_problem(delete(client, veli, item, message), 403, "FORBIDDEN")


# ---------------------------------------------------------------- organizer


def test_organizer_deletes_anytime_by_default(client, people, clock):
    organizer, ali, _, item = board_with_members(client, people)
    theirs = posted(client, ali, item["id"], "Reklam")
    own = posted(client, organizer, item["id"], "Eski duyuru")

    clock.advance(hours=20)  # long after the window, within the session (NFR-03)

    assert delete(client, organizer, item, theirs).status_code == 204
    assert delete(client, organizer, item, own).status_code == 204


def test_organizer_has_the_same_window_when_the_setting_is_off(client, people, clock, settings):
    settings(board_organizer_deletes_anytime=False)
    organizer, ali, _, item = board_with_members(client, people)
    old_theirs = posted(client, ali, item["id"], "Reklam")
    old_own = posted(client, organizer, item["id"], "Duyuru")
    clock.advance(hours=2)
    new_theirs = posted(client, ali, item["id"], "Yeni reklam")
    new_own = posted(client, organizer, item["id"], "Yeni duyuru")

    clock.advance(hours=1, seconds=1)  # the first two are past 3 h, the others 1 h old
    assert_problem(delete(client, organizer, item, old_own), 403, "DELETE_WINDOW_PASSED")
    assert_problem(delete(client, organizer, item, old_theirs), 403, "DELETE_WINDOW_PASSED")
    # Within the window the organizer still deletes any message (US-37-S2).
    assert delete(client, organizer, item, new_own).status_code == 204
    assert delete(client, organizer, item, new_theirs).status_code == 204


# ---------------------------------------------------------------- canDelete, deletableUntil


def test_deletable_until_for_each_viewer(client, people, clock):
    organizer, ali, veli, item = board_with_members(client, people)
    sent = clock.current
    posted(client, ali, item["id"], "Bir")
    end = sent + timedelta(hours=3)

    assert rights(client, ali, item) == [(True, end)]
    assert rights(client, organizer, item) == [(True, None)]  # without a limit
    assert rights(client, veli, item) == [(False, None)]  # never

    clock.advance(hours=3)
    assert rights(client, ali, item) == [(False, None)]
    assert rights(client, organizer, item) == [(True, None)]


def test_deletable_until_for_the_organizer_when_the_setting_is_off(client, people, clock, settings):
    settings(board_organizer_deletes_anytime=False)
    organizer, ali, _, item = board_with_members(client, people)
    end = clock.current + timedelta(hours=3)
    posted(client, ali, item["id"], "Bir")

    assert rights(client, organizer, item) == [(True, end)]


def test_post_response_has_the_fields(client, people, clock):
    organizer, ali, _, item = board_with_members(client, people)

    mine = posted(client, ali, item["id"], "Selam")
    own = posted(client, organizer, item["id"], "Hoş geldiniz")

    assert mine["canDelete"] is True
    assert at(mine["deletableUntil"]) == clock.current + timedelta(hours=3)
    # Istanbul time like the other timestamps.
    assert mine["deletableUntil"].endswith("+03:00")
    assert (own["canDelete"], own["deletableUntil"]) == (True, None)


def test_changed_since_response_has_the_fields(client, people, clock):
    organizer, ali, _, item = board_with_members(client, people)
    first = posted(client, ali, item["id"], "Bir")
    clock.advance(seconds=1)
    synced = read(client, organizer, item["id"])["syncedAt"]
    clock.advance(seconds=1)
    assert delete(client, ali, item, first).status_code == 204

    [change] = read(client, ali, item["id"], changedSince=synced)["items"]

    assert change["deleted"] is True
    assert (change["canDelete"], change["deletableUntil"]) == (False, None)


# ---------------------------------------------------------------- settings


@pytest.mark.parametrize("hours", ["0", "-1"])
def test_window_must_be_positive(monkeypatch, hours):
    monkeypatch.setenv("BOARD_DELETE_WINDOW_HOURS", hours)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    [error] = exc_info.value.errors()
    assert error["loc"] == ("board_delete_window_hours",)
    assert error["type"] == "greater_than"


def test_app_does_not_start_with_a_zero_window(monkeypatch):
    monkeypatch.setenv("BOARD_DELETE_WINDOW_HOURS", "0")
    get_settings.cache_clear()
    try:
        with pytest.raises(ValidationError, match="board_delete_window_hours"):
            create_app()
    finally:
        monkeypatch.delenv("BOARD_DELETE_WINDOW_HOURS")
        get_settings.cache_clear()


def test_defaults():
    settings = Settings(_env_file=None)

    assert settings.board_delete_window_hours == 3
    assert settings.board_organizer_deletes_anytime is True
