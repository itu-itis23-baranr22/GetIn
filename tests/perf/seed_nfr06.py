"""Seed and verify disposable PostgreSQL 16 fixtures for the NFR-06 benchmark."""

import argparse
import json
import os
import random
import sys
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app.core.security import hash_password  # noqa: E402
from app.models import Category, JoinRequest, Listing, User  # noqa: E402
from app.models.listing import (  # noqa: E402
    Audience,
    CostType,
    Difficulty,
    JoinMode,
    ListingStatus,
    ModerationStatus,
)
from app.models.participation import JoinRequestStatus  # noqa: E402
from app.services.geo import distance_km, resolve_public_area  # noqa: E402

DB_NAME = "qa07_nfr06"
DB_USER = "qa07"
CLUSTER_NAME = "getin-qa07-nfr06"
PARTICIPANTS = 20
HISTORY_USERS = 9
ORGANIZERS = 32
OPEN_COUNT = 850
FULL_COUNT = 150
JOINS_PER_USER = 25
PENDING_PER_USER = 8
NAMESPACE = uuid.UUID("5d38cd92-4652-4e8d-acdf-1e81ada6dfe4")

TOPICS = {
    "hiking": ("Orman yürüyüşü", "Forest trail hike"),
    "city_walks": ("Sahil yürüyüşü", "Historic city walk"),
    "cycling": ("Bisiklet turu", "Weekend cycling ride"),
    "board_games": ("Masa oyunu buluşması", "Board game afternoon"),
    "climbing": ("Tırmanış antrenmanı", "Indoor climbing practice"),
    "concert": ("Canlı müzik buluşması", "Live music evening"),
    "camping": ("Hafta sonu kampı", "Weekend camping meetup"),
    "sports": ("Parkta spor", "Park fitness session"),
}
PLACES = (
    (40.991, 29.028),
    (41.081, 29.063),
    (41.043, 29.008),
    (41.025, 29.013),
    (40.876, 29.091),
    (41.132, 29.090),
)


def database_engine():
    raw_url = os.environ.get("DATABASE_URL", "")
    try:
        url = make_url(raw_url)
        valid = (
            url.drivername == "postgresql+psycopg"
            and url.host == "127.0.0.1"
            and url.port is not None
            and 1024 <= url.port <= 65535
            and url.database == DB_NAME
            and url.username == DB_USER
            and bool(url.password)
            and not url.query
        )
    except (ArgumentError, ValueError, TypeError):
        valid = False
    if not valid:
        raise SystemExit("Set DATABASE_URL to the disposable loopback QA07 database.")
    return create_engine(
        url,
        connect_args={"hostaddr": "127.0.0.1", "connect_timeout": 5, "sslmode": "disable"},
    )


def verify_database(db: Session) -> dict:
    identity = (
        db.execute(
            text(
                "SELECT current_database() AS database, current_user AS db_user, "
                "current_setting('cluster_name') AS cluster, "
                "current_setting('server_version_num')::integer AS version_num, "
                "current_setting('server_version') AS version"
            )
        )
        .mappings()
        .one()
    )
    if (
        identity["database"] != DB_NAME
        or identity["db_user"] != DB_USER
        or identity["cluster"] != CLUSTER_NAME
        or identity["version_num"] // 10000 != 16
    ):
        raise SystemExit("Database identity does not match the disposable PostgreSQL 16 container.")
    return dict(identity)


def fixture_id(seed: int, name: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, f"{seed}/{name}")


def make_user(seed: int, group: str, index: int, password_hash: str, created_at: datetime) -> User:
    name = f"{group}-{index:02d}"
    return User(
        id=fixture_id(seed, name),
        email=f"nfr06-{name}@example.com",
        display_name=f"NFR06 {name}",
        password_hash=password_hash,
        created_at=created_at,
    )


def make_listings(seed: int, anchor: datetime, organizers: list[User], category_ids: dict):
    rng = random.Random(seed)
    categories = tuple(TOPICS)
    open_modes = [JoinMode.OPEN] * 590 + [JoinMode.APPROVAL_REQUIRED] * 260
    rng.shuffle(open_modes)
    listings = []
    for index in range(OPEN_COUNT + FULL_COUNT):
        category = rng.choices(categories, weights=(9, 8, 6, 5, 4, 3, 2, 2))[0]
        topic = rng.choice(TOPICS[category])
        lat, lng = rng.choice(PLACES)
        area = resolve_public_area(lat, lng)
        estimated = rng.randrange(5) < 2
        full = index >= OPEN_COUNT
        # Distinct schedule offsets keep fixture pagination independent of UUID ordering.
        start = anchor + timedelta(days=rng.randrange(1, 32), minutes=index)
        listings.append(
            Listing(
                id=fixture_id(seed, f"listing-{index}"),
                organizer_id=organizers[index % ORGANIZERS].id,
                category_id=category_ids[category],
                title=f"{topic} | {area.district} | NFR06 {index:04d}",
                description=f"{topic}. Sentetik buluşma / synthetic meetup in {area.district}.",
                start_time=start,
                duration_minutes=rng.choice((60, 90, 120, 180)),
                capacity=rng.randrange(3, 10) if full else rng.randrange(5, 21),
                difficulty=rng.choice(tuple(Difficulty)),
                location_lat=lat,
                location_lng=lng,
                location_address=f"Synthetic meeting point {index:04d}",
                area_district=area.district,
                area_city=area.city,
                area_center_lat=area.center_lat,
                area_center_lng=area.center_lng,
                cost_type=CostType.ESTIMATED if estimated else CostType.FREE,
                cost_amount=Decimal(rng.choice((50, 100, 200, 300))) if estimated else None,
                join_mode=JoinMode.OPEN if full else open_modes[index],
                status=ListingStatus.FULL if full else ListingStatus.OPEN,
                moderation_status=ModerationStatus.VISIBLE,
                audience=Audience.EVERYONE,
                created_at=anchor - timedelta(days=14 + index // (ORGANIZERS * 5)),
                updated_at=anchor - timedelta(days=14 + index // (ORGANIZERS * 5)),
            )
        )
    return listings


def fixture_searches(listings: list[Listing], category_ids: dict) -> list[dict]:
    searches = []

    def add(params: dict, matches, page: int = 1):
        size = 20
        matching = [item for item in listings if matches(item)]
        offset = (page - 1) * size
        searches.append(
            {
                "query": urlencode({**params, "page": page, "pageSize": size}),
                "page": page,
                "pageSize": size,
                "total": len(matching),
                "ids": [str(item.id) for item in matching[offset : offset + size]],
            }
        )

    add({}, lambda _: True)
    add({}, lambda _: True, page=2)
    for key in ("hiking", "city_walks", "cycling", "board_games"):
        category = category_ids[key]
        add({"category": category}, lambda item, category=category: item.category_id == category)
    for keyword in ("yürüyüşü", "cycling", "board game"):
        add({"q": keyword}, lambda item, keyword=keyword: keyword in item.title.lower())
    lat, lng = PLACES[0]
    add(
        {"lat": lat, "lng": lng, "radiusKm": 10, "freeOnly": "true"},
        lambda item: (
            item.cost_type is CostType.FREE
            and distance_km(lat, lng, item.area_center_lat, item.area_center_lng) <= 10
        ),
    )
    add({"q": "nfr06-no-match"}, lambda _: False)
    return searches


def make_fixture(
    seed: int, anchor: datetime, users: list[User], listings: list[Listing], categories: dict
):
    ordered = sorted(listings, key=lambda item: item.start_time)
    instant = iter(
        item
        for item in listings
        if item.join_mode is JoinMode.OPEN and item.status is ListingStatus.OPEN
    )
    approval = iter(item for item in listings if item.join_mode is JoinMode.APPROVAL_REQUIRED)
    rng = random.Random(seed)
    accounts = []
    for user in users:
        joins = [
            {"id": str(next(instant).id), "state": "approved"}
            for _ in range(JOINS_PER_USER - PENDING_PER_USER)
        ]
        joins.extend(
            {"id": str(next(approval).id), "state": "pending"} for _ in range(PENDING_PER_USER)
        )
        rng.shuffle(joins)
        accounts.append({"id": str(user.id), "email": user.email, "joins": joins})
    return {
        "seed": seed,
        "anchor": anchor.isoformat(),
        "accounts": accounts,
        "searches": fixture_searches(ordered, categories),
        "details": [
            {
                "id": str(item.id),
                "title": item.title,
                "status": item.status.value,
                "district": item.area_district,
                "capacity": item.capacity,
                "location": {
                    "lat": item.location_lat,
                    "lng": item.location_lng,
                    "address": item.location_address,
                },
            }
            for item in ordered
        ],
    }


def verify_fixture(db: Session, at: datetime, participants: list[User]) -> dict:
    counts = dict(
        db.execute(
            select(Listing.status, func.count())
            .where(
                Listing.start_time > at,
                Listing.moderation_status == ModerationStatus.VISIBLE,
                Listing.audience == Audience.EVERYONE,
            )
            .group_by(Listing.status)
        ).all()
    )
    capacity_rows = db.execute(
        select(Listing.status, Listing.capacity, func.count(JoinRequest.id))
        .outerjoin(
            JoinRequest,
            (JoinRequest.listing_id == Listing.id)
            & (JoinRequest.status == JoinRequestStatus.APPROVED),
        )
        .group_by(Listing.id)
    ).all()
    invalid_capacity = sum(
        (1 + approved != capacity) if status is ListingStatus.FULL else (1 + approved >= capacity)
        for status, capacity, approved in capacity_rows
    )
    participant_ids = [user.id for user in participants]
    roles = db.execute(
        select(User.role, func.count()).where(User.id.in_(participant_ids)).group_by(User.role)
    ).all()
    requests = db.scalar(
        select(func.count())
        .select_from(JoinRequest)
        .where(JoinRequest.applicant_id.in_(participant_ids))
    )
    owners = db.scalar(
        select(func.count()).select_from(Listing).where(Listing.organizer_id.in_(participant_ids))
    )
    if (
        counts != {ListingStatus.OPEN: OPEN_COUNT, ListingStatus.FULL: FULL_COUNT}
        or len(capacity_rows) != OPEN_COUNT + FULL_COUNT
        or invalid_capacity
        or roles != [("participant", PARTICIPANTS)]
        or requests
        or owners
    ):
        raise SystemExit(
            "Seed verification failed. Recreate the disposable database before retrying."
        )
    categories = dict(
        db.execute(
            select(Category.key, func.count())
            .join(Listing, Listing.category_id == Category.id)
            .group_by(Category.key)
        ).all()
    )
    districts = dict(
        db.execute(
            select(Listing.area_district, func.count()).group_by(Listing.area_district)
        ).all()
    )
    costs = dict(
        db.execute(select(Listing.cost_type, func.count()).group_by(Listing.cost_type)).all()
    )
    return {
        "discoverable_by_status": counts,
        "category_counts": categories,
        "district_counts": districts,
        "cost_counts": costs,
        "invalid_capacity_rows": invalid_capacity,
        "historical_approved_rows": sum(approved for _, _, approved in capacity_rows),
        "benchmark_participants": PARTICIPANTS,
        "participant_existing_requests": requests,
        "participant_owned_listings": owners,
        "migration_revision": db.scalar(text("SELECT version_num FROM alembic_version")),
        "pgvector": db.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")),
    }


def seed_database(db: Session, seed: int, anchor: datetime, password: str):
    for model in (User, Listing, JoinRequest):
        if db.scalar(select(func.count()).select_from(model)):
            raise SystemExit(
                "Seed requires a fresh, migrated database without users, listings or requests."
            )
    password_hash = hash_password(password)
    organizers = [
        make_user(seed, "organizer", index, password_hash, anchor - timedelta(days=60))
        for index in range(ORGANIZERS)
    ]
    participants = [
        make_user(seed, "participant", index, password_hash, anchor - timedelta(days=60))
        for index in range(PARTICIPANTS)
    ]
    historical = [
        make_user(seed, "history", index, password_hash, anchor - timedelta(days=60))
        for index in range(HISTORY_USERS)
    ]
    db.add_all(organizers + participants + historical)
    db.flush()
    categories = dict(db.execute(select(Category.key, Category.id)).all())
    if not TOPICS.keys() <= categories.keys():
        raise SystemExit(
            "Required listing categories are missing. Run all Alembic migrations first."
        )
    listings = make_listings(seed, anchor, organizers, categories)
    db.add_all(listings)
    db.flush()
    approval_totals = Counter()
    for item in listings[OPEN_COUNT:]:
        selected = sorted(historical, key=lambda user: (approval_totals[user.id], user.id))
        for user in selected[: item.capacity - 1]:
            request_at = item.created_at + timedelta(days=1 + approval_totals[user.id] % 7)
            approval_totals[user.id] += 1
            db.add(
                JoinRequest(
                    id=fixture_id(seed, f"{item.id}/{user.id}"),
                    listing_id=item.id,
                    applicant_id=user.id,
                    status=JoinRequestStatus.APPROVED,
                    requested_at=request_at,
                    approved_at=request_at,
                    decided_at=request_at,
                    created_at=request_at,
                    updated_at=request_at,
                )
            )
    db.flush()
    verification = verify_fixture(db, datetime.now(UTC), participants)
    fixture = make_fixture(seed, anchor, participants, listings, categories)
    return fixture, verification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-target", action="store_true", help="Verify target before Alembic runs."
    )
    parser.add_argument("--seed", type=int, default=2106)
    parser.add_argument(
        "--anchor", type=datetime.fromisoformat, help="Fixed, timezone-aware UTC dataset anchor."
    )
    parser.add_argument(
        "--out", type=Path, help="Path outside the checkout for the credential-free fixture."
    )
    args = parser.parse_args()
    if not args.check_target:
        if not args.out or not args.anchor or args.anchor.utcoffset() != timedelta(0):
            parser.error("--out and a UTC --anchor are required.")
        if args.anchor + timedelta(days=1) <= datetime.now(UTC):
            parser.error("Anchor must keep the complete dataset in the future.")
        if args.out.exists() or args.out.resolve().is_relative_to(
            Path(__file__).resolve().parents[2]
        ):
            parser.error("--out must be a new file outside the checkout.")
        password = os.environ.get("QA07_FIXTURE_PASSWORD", "")
        if not 8 <= len(password.encode()) <= 72:
            parser.error("Set QA07_FIXTURE_PASSWORD to a synthetic password of 8–72 bytes.")

    engine = database_engine()
    try:
        with Session(engine) as db:
            identity = verify_database(db)
            if args.check_target:
                print(json.dumps(identity, indent=2))
                return
            fixture, verification = seed_database(db, args.seed, args.anchor, password)
            db.commit()
        with args.out.open("x", encoding="utf-8") as stream:
            json.dump(fixture, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        print(
            json.dumps(
                {**identity, **verification, "seed": args.seed, "anchor": args.anchor.isoformat()},
                indent=2,
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
