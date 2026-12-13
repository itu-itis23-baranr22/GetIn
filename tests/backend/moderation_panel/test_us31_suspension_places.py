"""FR-50 ile katılım: etkinlik başladığında hâlâ askıda olacak kullanıcının yeri bekleme
listesine açılır; askısı önce bitecek kullanıcı yerini ve sırasını korur."""

import uuid
from datetime import timedelta

import pytest

from app.core import clock as app_clock
from app.models.participation import JoinRequest
from app.models.user import User
from app.schemas.common import ISTANBUL
from app.services import participation_service

from ..participation.conftest import requests_of, starts_in
from .conftest import API, LISTINGS, act, joined, login, new_listing, notification_types

DAYS_TO_START = 5


class Scene:
    """Ece'nin 5 gün sonraki, organizatör dışında tek yeri olan etkinliği."""

    def __init__(self, client, people, clock, session_factory):
        self.client, self.people = client, people
        self.clock, self.session_factory = clock, session_factory
        self.ece = people.add("Ece")
        self.ids: dict[str, str] = {}
        self.requests: dict[str, str] = {}
        self.item = new_listing(
            client,
            self.ece,
            joinMode="open",
            capacity=2,
            startTime=starts_in(clock, days=DAYS_TO_START),
        )

    def join(self, *names):
        for name in names:
            headers = self.people.add(name)
            self.ids[name] = self.client.get(f"{API}/users/me", headers=headers).json()["id"]
            self.requests[name] = joined(self.client, headers, self.item["id"])["id"]

    def suspend(self, name, days=None, **until):
        body = {"type": "permanent", "reason": "Kural ihlali."}
        if days is not None or until:
            end = self.clock.current + timedelta(days=days or 0, **until)
            body |= {"type": "temporary", "until": end.astimezone(ISTANBUL).isoformat()}
        response = self.client.put(
            f"{API}/moderation/users/{self.ids[name]}/suspension",
            json=body,
            headers=self.people.h("Moderatör"),
        )
        assert response.status_code == 200, response.text

    def job(self):
        with self.session_factory() as db:
            return participation_service.refresh_due_listings(db, app_clock.now())

    def status(self, name) -> str:
        items = requests_of(self.client, self.people.h("Ece"), self.item["id"])
        return next(i["status"] for i in items if i["id"] == self.requests[name])


@pytest.fixture
def scene(client, people, moderator, clock, session_factory) -> Scene:
    return Scene(client, people, clock, session_factory)


def test_ban_offers_the_place_to_the_waitlist(scene, client, people):
    scene.join("Kaan", "Ali")
    assert scene.status("Ali") == "waitlisted"

    scene.suspend("Kaan")

    assert scene.status("Kaan") == "withdrawn"
    assert scene.status("Ali") == "offered"
    assert "waitlist_offer" in notification_types(client, people.h("Ali"))
    assert "participant_left" in notification_types(client, people.h("Ece"))


def test_suspension_that_lasts_until_after_the_start_frees_the_place(scene):
    scene.join("Kaan", "Ali")

    scene.suspend("Kaan", days=DAYS_TO_START, seconds=1)

    assert scene.status("Kaan") == "withdrawn"
    assert scene.status("Ali") == "offered"


def test_suspension_that_ends_by_the_start_keeps_the_place(scene):
    scene.join("Kaan", "Ali")

    scene.suspend("Kaan", days=DAYS_TO_START)  # tam başlangıçta biter

    assert scene.status("Kaan") == "approved"
    assert scene.status("Ali") == "waitlisted"


def test_extending_the_suspension_frees_the_place(scene):
    scene.join("Kaan", "Ali")
    scene.suspend("Kaan", days=2)
    assert scene.status("Kaan") == "approved"

    scene.suspend("Kaan", days=10)

    assert scene.status("Kaan") == "withdrawn" and scene.status("Ali") == "offered"


def test_moving_the_activity_into_the_suspension_frees_the_place(scene, client, people):
    scene.join("Kaan", "Ali")
    scene.suspend("Kaan", days=3)

    response = client.patch(
        f"{LISTINGS}/{scene.item['id']}",
        json={"startTime": starts_in(scene.clock, days=2)},
        headers=people.h("Ece"),
    )

    assert response.status_code == 200, response.text
    assert scene.status("Kaan") == "withdrawn" and scene.status("Ali") == "offered"


def test_no_last_minute_cancellation_and_can_join_again(scene, client, people):
    scene.join("Kaan")
    scene.clock.advance(days=DAYS_TO_START, hours=-5)
    scene.suspend("Kaan", days=1)
    assert scene.status("Kaan") == "withdrawn"
    with scene.session_factory() as db:
        assert not db.get(JoinRequest, uuid.UUID(scene.requests["Kaan"])).last_minute_cancellation
    lifted = client.post(
        f"{API}/moderation/users/{scene.ids['Kaan']}/reinstatement",
        json={"reason": "İtiraz kabul edildi."},
        headers=people.h("Moderatör"),
    )
    assert lifted.status_code == 204, lifted.text

    assert joined(client, people.h("Kaan"), scene.item["id"])["status"] == "approved"


def test_no_offer_while_suspended_and_the_order_is_kept(scene, client, people):
    """Bekleme listesinin başındaki Kaan 2 gün askıda: teklif Ali'ye gider, Kaan sırasını korur."""
    scene.join("Can", "Kaan", "Ali")
    scene.suspend("Kaan", days=2)

    act(client, people.h("Can"), scene.requests["Can"], "withdraw")

    assert scene.status("Kaan") == "waitlisted"
    assert scene.status("Ali") == "offered"


def test_open_offer_passes_to_the_next_person(scene, client, people):
    scene.join("Can", "Kaan", "Ali")
    act(client, people.h("Can"), scene.requests["Can"], "withdraw")
    assert scene.status("Kaan") == "offered"

    scene.suspend("Kaan", days=2)

    assert scene.status("Kaan") == "waitlisted"
    assert scene.status("Ali") == "offered"


@pytest.mark.parametrize("reinstate", [False, True])
def test_offer_comes_when_the_suspension_ends(scene, client, people, reinstate):
    scene.join("Can", "Kaan")
    scene.suspend("Kaan", days=2)
    act(client, people.h("Can"), scene.requests["Can"], "withdraw")
    assert scene.job() == 0  # askıdayken her turda yeniden işlenmez
    assert scene.status("Kaan") == "waitlisted"

    if reinstate:
        client.post(
            f"{API}/moderation/users/{scene.ids['Kaan']}/reinstatement",
            json={"reason": "İtiraz kabul edildi."},
            headers=people.h("Moderatör"),
        )
    else:
        scene.clock.advance(days=2)

    assert scene.job() == 1
    assert scene.job() == 0
    assert login(client, email="kaan@example.com").status_code == 200
    assert scene.status("Kaan") == "offered"


def test_past_and_cancelled_activities_are_not_touched(scene, client, people):
    scene.join("Kaan")
    other = new_listing(
        client, people.h("Ece"), joinMode="open", startTime=starts_in(scene.clock, days=9)
    )
    cancelled = joined(client, people.h("Kaan"), other["id"])["id"]
    response = client.post(f"{LISTINGS}/{other['id']}/cancel", json={}, headers=people.h("Ece"))
    assert response.status_code == 200, response.text
    scene.clock.advance(days=DAYS_TO_START, hours=1)

    scene.suspend("Kaan")

    assert scene.status("Kaan") == "approved"
    items = requests_of(client, people.h("Ece"), other["id"])
    assert [i["status"] for i in items if i["id"] == cancelled] == ["approved"]


def test_job_frees_places_the_suspension_missed(scene):
    """Bu kuraldan önce banlanmış kullanıcı veya ban ile aynı anda gelen istek."""
    scene.join("Kaan", "Ali")
    with scene.session_factory() as db:
        db.get(User, uuid.UUID(scene.ids["Kaan"])).banned_at = app_clock.now()
        db.commit()

    assert scene.job() == 1
    assert scene.job() == 0

    assert scene.status("Kaan") == "withdrawn" and scene.status("Ali") == "offered"
