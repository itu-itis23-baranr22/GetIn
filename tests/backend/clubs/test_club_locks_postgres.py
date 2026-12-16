"""Kulüp kilitleri PostgreSQL'de (#40; FR-15.5, FR-16.2, FR-06.1).

SQLite'ta satır kilidi olmadığı için bu testler yalnızca TEST_DATABASE_URL bir PostgreSQL adresiyse
çalışır. Altyapı (`postgres`, `Worker`, `run`) test_user_row_lock_postgres.py'den gelir:
işlemlerden biri kilitlerini tutarken belirli bir noktada diğerini bekler, sonuç zamanlamaya bağlı
değildir.
"""

import threading
import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.core.errors import ApiError
from app.models.club import Club, ClubMember, ClubRole, ClubStatus, MembershipRequest
from app.models.listing import Audience, Listing
from app.models.participation import JoinRequest, JoinRequestStatus
from app.models.university import University
from app.models.user import User
from app.services import club_service, participation_service

from ..account import test_user_row_lock_postgres as lock_tests
from ..account.test_user_row_lock_postgres import Worker, claims_of, deleting, run, wait_until
from .conftest import new_listing, user_id

pytestmark = lock_tests.pytestmark
postgres = lock_tests.postgres
session_factory = lock_tests.session_factory


@pytest.fixture
def club(client, people, session_factory, clock):
    """İki yöneticili (Ece, Mert) ve bir üyeli (Deniz) aktif kulüp; kayıtlar doğrudan yazılır.
    Üçü de kulübün üniversitesinde doğrulanmış öğrenci."""
    headers = {name: people.add(name) for name in ("Ece", "Mert", "Deniz")}
    ids = {name: uuid.UUID(user_id(client, h)) for name, h in headers.items()}
    club_id, university_id = uuid.uuid4(), uuid.uuid4()
    with session_factory() as db:
        db.add(University(id=university_id, name="İstanbul Teknik Üniversitesi"))
        db.flush()
        db.add(
            Club(
                id=club_id,
                name="Dağcılık",
                name_key="dagcilik",
                university_id=university_id,
                description="Yürüyüş ve kamp.",
                status=ClubStatus.ACTIVE.value,
                created_at=clock.now(),
                updated_at=clock.now(),
            )
        )
        db.flush()
        for name, id_ in ids.items():
            role = ClubRole.MEMBER if name == "Deniz" else ClubRole.ADMIN
            db.add(
                ClubMember(club_id=club_id, user_id=id_, role=role.value, created_at=clock.now())
            )
        db.commit()
    # Yöneticiler ve yönetici olabilecek üye kulübün üniversitesinde doğrulanmış (#110).
    for name in headers:
        people.verify_student(name, university_id)
    return club_id, headers, ids


def as_user(id_, action):
    def call(db):
        action(db, db.get(User, id_))

    return call


def roles(session_factory, club_id) -> dict:
    with session_factory() as db:
        rows = db.scalars(select(ClubMember).where(ClubMember.club_id == club_id)).all()
        return {row.user_id: row.role for row in rows}


def make_members_only(session_factory, listing_id: str, club_id) -> None:
    with session_factory() as db:
        listing = db.get(Listing, uuid.UUID(listing_id))
        listing.club_id, listing.audience = club_id, Audience.CLUB_MEMBERS
        db.commit()


class HoldFirst:
    """`module.name`e ilk çağrı, `until()` doğru olana kadar bekler; işlem kilitlerini tutar.
    Sonraki çağrılar (diğer işlem) beklemez. `after`: bekleme çağrıdan sonra yapılır."""

    def __init__(self, monkeypatch, module, name, until, *, after=False) -> None:
        self.reached = threading.Event()
        self.condition_met = False
        original = getattr(module, name)

        def hold() -> None:
            if not self.reached.is_set():
                self.reached.set()
                self.condition_met = wait_until(until)

        def held(*args, **kwargs):
            if not after:
                hold()
            result = original(*args, **kwargs)
            if after:
                hold()
            return result

        monkeypatch.setattr(module, name, held)


def waits(worker, engine):
    return lambda: worker.waits_for_a_lock(engine)


def done_or_waits(worker, engine):
    return lambda: worker.done.is_set() or worker.waits_for_a_lock(engine)


@pytest.mark.parametrize("action", ["demote", "leave"])
def test_two_administrators_cannot_go_at_the_same_time(
    postgres, session_factory, monkeypatch, club, action
):
    """FR-15.5: ikisi de "diğeri kalıyor" deyip çıkamaz."""
    club_id, _, ids = club

    def go(name):
        if action == "leave":
            return as_user(ids[name], lambda db, u: club_service.leave(db, club_id, u))
        return as_user(
            ids[name],
            lambda db, u: club_service.set_role(db, club_id, u, u.id, ClubRole.MEMBER),
        )

    first, second = Worker(session_factory, go("Ece")), Worker(session_factory, go("Mert"))
    hold = HoldFirst(monkeypatch, club_service, "_check_not_last_admin", waits(second, postgres))

    run(first, hold, second)

    assert hold.condition_met, "the second administrator did not wait for the club row"
    assert first.error is None, repr(first.error)
    assert isinstance(second.error, ApiError), repr(second.error)
    assert second.error.code == "LAST_ADMIN"
    assert list(roles(session_factory, club_id).values()).count("admin") == 1


def test_deletion_and_removal_of_the_same_member_do_not_deadlock(
    client, postgres, session_factory, monkeypatch, club
):
    """Hesap silme ve üye çıkarma aynı ilanı ve aynı üye satırını kilitler."""
    club_id, headers, ids = club
    listing_id = new_listing(client, headers["Ece"])["id"]
    make_members_only(session_factory, listing_id, club_id)
    response = client.post(f"/api/v1/listings/{listing_id}/join-requests", headers=headers["Deniz"])
    assert response.status_code == 201, response.text

    deletion = Worker(session_factory, deleting(headers["Deniz"]))
    removal = Worker(
        session_factory,
        as_user(ids["Ece"], lambda db, u: club_service.remove_member(db, club_id, u, ids["Deniz"])),
    )
    hold = HoldFirst(
        monkeypatch, club_service, "remove_user", done_or_waits(removal, postgres)
    )  # hesap silme ilanları kilitledi, üye satırını silmek üzere

    run(deletion, hold, removal)

    assert deletion.error is None, repr(deletion.error)
    # Çıkarma, silme bitince üyenin artık olmadığını görür.
    assert isinstance(removal.error, ApiError), repr(removal.error)
    assert removal.error.status == 404
    assert ids["Deniz"] not in roles(session_factory, club_id)


def test_removal_first_then_deletion(client, postgres, session_factory, monkeypatch, club):
    club_id, headers, ids = club
    listing_id = new_listing(client, headers["Ece"])["id"]
    make_members_only(session_factory, listing_id, club_id)
    assert (
        client.post(
            f"/api/v1/listings/{listing_id}/join-requests", headers=headers["Deniz"]
        ).status_code
        == 201
    )
    removal = Worker(
        session_factory,
        as_user(ids["Ece"], lambda db, u: club_service.remove_member(db, club_id, u, ids["Deniz"])),
    )
    deletion = Worker(session_factory, deleting(headers["Deniz"]))
    hold = HoldFirst(
        monkeypatch,
        participation_service,
        "withdraw_from_club_events",
        done_or_waits(deletion, postgres),
    )

    run(removal, hold, deletion)

    assert removal.error is None, repr(removal.error)
    assert deletion.error is None, repr(deletion.error)
    assert ids["Deniz"] not in roles(session_factory, club_id)


def test_both_administrators_delete_their_accounts_at_the_same_time(
    postgres, session_factory, monkeypatch, club
):
    """Kulüp kilidi olmasa ikisi de diğerini yönetici sanır ve kulüp yöneticisiz kalırdı."""
    club_id, headers, ids = club
    first = Worker(session_factory, deleting(headers["Ece"]))
    second = Worker(session_factory, deleting(headers["Mert"]))
    hold = HoldFirst(monkeypatch, club_service, "_keep_an_admin", waits(second, postgres))

    run(first, hold, second)

    assert hold.condition_met, "the second deletion did not wait for the club row"
    assert (first.error, second.error) == (None, None)
    assert roles(session_factory, club_id) == {ids["Deniz"]: "admin"}


def test_request_for_a_deleted_account_leaves_no_row(
    postgres, session_factory, people, monkeypatch, club
):
    """FR-06.1: istek, o sırada silinen hesabı görür ve hiçbir şey yazmaz."""
    club_id, _, _ = club
    headers = people.add("Veli")
    veli = claims_of(headers).user_id
    deletion = Worker(session_factory, deleting(headers))
    request = Worker(
        session_factory,
        as_user(veli, lambda db, u: club_service.request_membership(db, club_id, u, "Merhaba")),
    )
    hold = HoldFirst(
        monkeypatch, participation_service, "withdraw_all_for_user", waits(request, postgres)
    )

    run(deletion, hold, request)

    assert hold.condition_met, "the request did not wait for the user row"
    assert deletion.error is None, repr(deletion.error)
    assert isinstance(request.error, ApiError), repr(request.error)
    assert request.error.status == 401
    with session_factory() as db:
        assert db.scalars(select(MembershipRequest)).all() == []


def test_join_request_during_a_removal_is_refused(
    client, postgres, session_factory, monkeypatch, club
):
    """US-14-S3: çıkarma ilanı kilitlediği için istek bekler ve üyeliğin silindiğini görür."""
    club_id, headers, ids = club
    listing_id = new_listing(client, headers["Ece"])["id"]
    make_members_only(session_factory, listing_id, club_id)
    removal = Worker(
        session_factory,
        as_user(ids["Ece"], lambda db, u: club_service.remove_member(db, club_id, u, ids["Deniz"])),
    )
    join = Worker(
        session_factory,
        as_user(
            ids["Deniz"],
            lambda db, u: participation_service.create_request(db, uuid.UUID(listing_id), u, None),
        ),
    )
    hold = HoldFirst(
        monkeypatch,
        participation_service,
        "withdraw_from_club_events",
        waits(join, postgres),
        after=True,
    )

    run(removal, hold, join)

    assert hold.condition_met, "the join request did not wait for the listing row"
    assert removal.error is None, repr(removal.error)
    assert isinstance(join.error, ApiError), repr(join.error)
    assert join.error.code == "RESTRICTED_LISTING"
    with session_factory() as db:
        open_requests = select(JoinRequest).where(JoinRequest.status == JoinRequestStatus.PENDING)
        assert db.scalars(open_requests).all() == []


def test_role_cannot_be_taken_away_between_the_check_and_the_commit_of_an_event(
    postgres, session_factory, club
):
    """FR-16.1: check_can_publish(lock=True) üye satırını paylaşımlı kilitler."""
    club_id, _, ids = club
    with session_factory() as publishing, session_factory() as demoting:
        club_service.check_can_publish(
            publishing, club_id, publishing.get(User, ids["Mert"]), lock=True
        )
        demoting.execute(text("SET lock_timeout = '300ms'"))
        with pytest.raises(Exception, match="lock timeout"):
            club_service.set_role(
                demoting, club_id, demoting.get(User, ids["Ece"]), ids["Mert"], ClubRole.MEMBER
            )


def test_listings_refer_only_to_existing_clubs(client, postgres, session_factory, club):
    _, headers, _ = club
    listing_id = new_listing(client, headers["Ece"])["id"]

    with session_factory() as db, pytest.raises(IntegrityError):
        db.get(Listing, uuid.UUID(listing_id)).club_id = uuid.uuid4()
        db.commit()
