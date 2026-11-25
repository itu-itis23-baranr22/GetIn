"""US-08 (FR-09): ilanı doğrulanmış öğrencilere veya tek üniversiteye kısıtlama
(tests/features/t05_school_email_verification.feature).

Kısıtın katılım isteğinde uygulanması (US-08-S1, US-08-S2) katılım akışıyla (#34)
test edilecek; burada kısıtın kaydedilmesi ve doğrulanması test edilir.
"""

import uuid

from .conftest import create_listing, created, field_errors


def test_us08_restrict_to_verified_students(client, organizer):
    listing = created(client, organizer, audience="verified_students")

    assert listing["audience"] == "verified_students"
    assert listing["restrictedUniversity"] is None


def test_us08_restrict_to_one_university(client, organizer, itu):
    listing = created(client, organizer, audience="one_university", restrictedUniversityId=str(itu))

    assert listing["audience"] == "one_university"
    assert listing["restrictedUniversity"] == {
        "id": str(itu),
        "name": "İstanbul Teknik Üniversitesi",
    }


def test_us08_one_university_requires_a_university(client, organizer):
    response = create_listing(client, organizer, audience="one_university")

    assert list(field_errors(response)) == ["restrictedUniversityId"]


def test_us08_unknown_university(client, organizer):
    response = create_listing(
        client, organizer, audience="one_university", restrictedUniversityId=str(uuid.uuid4())
    )

    assert field_errors(response) == {
        "restrictedUniversityId": "This university is not recognised."
    }


def test_us08_university_without_one_university_audience(client, organizer, itu):
    response = create_listing(client, organizer, restrictedUniversityId=str(itu))

    assert list(field_errors(response)) == ["restrictedUniversityId"]


def test_club_members_audience_needs_an_official_club_event(client, organizer):
    response = create_listing(client, organizer, audience="club_members")

    assert list(field_errors(response)) == ["audience"]


def test_club_events_are_refused_until_clubs_exist(client, organizer):
    response = create_listing(client, organizer, clubId=str(uuid.uuid4()))

    assert field_errors(response) == {"clubId": "This club does not exist."}
