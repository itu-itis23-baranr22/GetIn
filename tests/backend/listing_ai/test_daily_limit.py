"""NFR-15.2: at most 20 descriptions per user per day (Istanbul day).

Every request that reaches the AI service is counted, also when it fails (503), because the quota
is spent. A refused request (429, 422) and a 503 without an API key do not reach it.
FakeClock: 2026-11-20 09:00 UTC = 12:00 in Istanbul; the day ends at 21:00 UTC.
"""

import re

from sqlalchemy import event
from sqlalchemy.dialects import postgresql

from app.api.deps import get_listing_extractor

from ..auth.conftest import API, PASSWORD
from .conftest import assert_problem, parse, parse_request_count, sign_up

DESCRIPTION = "Cumartesi Belgrad Ormanı'nda yürüyüş"
SECONDS_TO_ISTANBUL_MIDNIGHT = 12 * 60 * 60
# The row lock clause that ends a locking SELECT on PostgreSQL.
LOCK_CLAUSE = re.compile(r"FOR (?:NO KEY UPDATE|UPDATE|KEY SHARE|SHARE)(?: OF [\w, ]+)?$")


def delete_account(client, headers):
    return client.request("DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=headers)


def use_up_the_day(client, headers, times: int = 20) -> None:
    for _ in range(times):
        response = parse(client, headers, DESCRIPTION)
        assert response.status_code in (200, 503), response.text


def test_nfr15_2_the_21st_request_is_refused(client, organizer, extractor):
    use_up_the_day(client, organizer)
    assert len(extractor.calls) == 20

    response = parse(client, organizer, DESCRIPTION)

    body = assert_problem(response, 429, "DAILY_LIMIT_REACHED")
    assert body["detail"] == (
        "You can use auto-fill at most 20 times per day. "
        "Fill in the form manually or try again tomorrow."
    )
    assert response.headers["Retry-After"] == str(SECONDS_TO_ISTANBUL_MIDNIGHT)
    # The refused request does not reach the AI service.
    assert len(extractor.calls) == 20


def test_refused_requests_are_not_counted(client, organizer, extractor, session_factory):
    use_up_the_day(client, organizer)
    for _ in range(3):
        assert parse(client, organizer, DESCRIPTION).status_code == 429

    assert parse_request_count(session_factory) == 20


def test_failed_ai_requests_are_counted(client, organizer, extractor):
    extractor.unavailable = True
    use_up_the_day(client, organizer)
    extractor.unavailable = False

    assert_problem(parse(client, organizer, DESCRIPTION), 429, "DAILY_LIMIT_REACHED")


def test_requests_without_an_api_key_are_not_counted(client, organizer, session_factory):
    client.app.dependency_overrides[get_listing_extractor] = lambda: None
    for _ in range(25):
        assert parse(client, organizer, DESCRIPTION).status_code == 503

    assert parse_request_count(session_factory) == 0


def test_invalid_requests_are_not_counted(client, organizer, session_factory):
    assert parse(client, organizer, "kısa").status_code == 422

    assert parse_request_count(session_factory) == 0


def test_the_limit_starts_again_on_the_next_istanbul_day(client, organizer, clock):
    use_up_the_day(client, organizer)
    clock.advance(hours=11, minutes=59)  # 23:59 in Istanbul
    assert parse(client, organizer, DESCRIPTION).status_code == 429

    clock.advance(minutes=1)  # 00:00 in Istanbul, still 2026-11-20 in UTC

    assert parse(client, organizer, DESCRIPTION).status_code == 200


def test_retry_after_counts_down_to_istanbul_midnight(client, organizer, clock):
    use_up_the_day(client, organizer)
    clock.advance(hours=11, minutes=30)

    response = parse(client, organizer, DESCRIPTION)

    assert response.headers["Retry-After"] == str(30 * 60)


def test_the_limit_is_per_user(client, organizer, other_user):
    use_up_the_day(client, organizer)

    assert parse(client, other_user, DESCRIPTION).status_code == 200


def test_counts_of_earlier_days_are_deleted(client, organizer, other_user, clock, session_factory):
    use_up_the_day(client, organizer, times=3)
    use_up_the_day(client, other_user, times=2)
    clock.advance(hours=13)  # 01:00 next day in Istanbul; the session (24 h) is still valid

    parse(client, organizer, DESCRIPTION)

    # Only today's request is kept; yesterday's rows of every user are gone.
    assert parse_request_count(session_factory) == 1


def test_fr06_1_account_deletion_deletes_the_counts(client, session_factory):
    headers = sign_up(client, "deniz@example.com")
    use_up_the_day(client, headers, times=3)
    other = sign_up(client, "mert@example.com", "Mert Can")
    use_up_the_day(client, other, times=2)

    response = delete_account(client, headers)

    assert response.status_code == 204, response.text
    # Only the other user's requests are left.
    assert parse_request_count(session_factory) == 2


def test_fr06_1_account_deleted_after_sign_in_gets_401_and_no_count(
    client, organizer, extractor, session_factory
):
    """On PostgreSQL the request waits for the deletion at the user row lock, then reads the row
    again. SQLite has no row locks: the deletion runs in the extractor dependency, which FastAPI
    resolves after the signed-in user and before the count."""
    deletions = []

    def delete_then_extractor():
        deletions.append(delete_account(client, organizer))
        return extractor

    client.app.dependency_overrides[get_listing_extractor] = delete_then_extractor

    response = parse(client, organizer, DESCRIPTION)

    assert [deletion.status_code for deletion in deletions] == [204]
    assert_problem(response, 401, "UNAUTHENTICATED")
    assert parse_request_count(session_factory) == 0
    assert extractor.calls == []


def test_the_count_locks_the_user_row_for_no_key_update(client, organizer, session_factory):
    """The lock of account deletion and profile edits (#83): FOR UPDATE would also make the
    foreign key checks (FOR KEY SHARE) of notifications for this user wait. SQLite leaves the
    lock out of its SQL, so each SELECT is compiled for PostgreSQL."""
    locks = []

    def record(state) -> None:
        if state.is_select:
            sql = str(state.statement.compile(dialect=postgresql.dialect()))
            if match := LOCK_CLAUSE.search(sql):
                locks.append(match.group())

    event.listen(session_factory, "do_orm_execute", record)
    try:
        assert parse(client, organizer, DESCRIPTION).status_code == 200
    finally:
        event.remove(session_factory, "do_orm_execute", record)

    assert locks == ["FOR NO KEY UPDATE OF users"]
