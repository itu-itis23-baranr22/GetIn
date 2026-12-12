"""Hesap silmenin puanlama verilerine etkisi (FR-06.1, FR-06.5, FR-06.6; #49)."""

from sqlalchemy import func, select

from app.models.moderation import ModerationCaseRecord
from app.models.trust import Block, NoShowDispute, Rating

from ..auth.conftest import PASSWORD
from .conftest import API, me, user_id


def _delete(client, people, name: str) -> None:
    response = client.request(
        "DELETE", f"{API}/users/me", json={"password": PASSWORD}, headers=people.h(name)
    )
    assert response.status_code == 204, response.text


def test_received_ratings_are_deleted_and_given_ones_stay_anonymous(
    client, people, activity, session_factory
):
    current = activity(organizer="Ece", participants=("Ali", "Bora"))
    current.finalize()
    current.rate("Ali", "Bora", 5)
    current.rate("Bora", "Ali", 3)

    _delete(client, people, "Bora")

    with session_factory() as db:
        ratings = db.execute(select(Rating.rater_id, Rating.ratee_id, Rating.stars)).all()
    # Bora'nın aldığı puan silindi; verdiği puan isimsiz kaldı.
    assert [(rater, str(ratee), stars) for rater, ratee, stars in ratings] == [
        (None, current.user_ids["Ali"], 3)
    ]
    # Ali artık silinmiş kullanıcıyı puanlayamaz ve listesinde görmez.
    names = [a["user"]["displayName"] for a in current.tasks("Ali").json()["attendees"]]
    assert names == ["Ece"]


def test_blocks_and_pending_disputes_are_removed(client, people, activity, session_factory):
    current = activity(organizer="Ece", participants=("Ali", "Bora"))
    client.put(f"{API}/users/{user_id(client, people, 'Ece')}/block", headers=people.h("Ali"))
    client.put(f"{API}/users/{user_id(client, people, 'Ali')}/block", headers=people.h("Bora"))
    current.finish()
    current.mark({"Ali": "no_show"})
    assert current.dispute("Ali").status_code == 201

    _delete(client, people, "Ali")

    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Block)) == 0
        dispute = db.scalar(select(NoShowDispute))
        assert dispute.status == "rejected"
        case = db.scalar(
            select(ModerationCaseRecord).where(ModerationCaseRecord.kind == "no_show_dispute")
        )
        assert case.status == "resolved"
    assert me(client, people, "Ece")["trust"]["isNewMember"] is True
