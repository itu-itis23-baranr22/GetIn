"""Demo data for recommendations (#35): users with interests and 20 upcoming listings.

Safe to run again: every row has a fixed id (uuid5 of a slug or email) and is updated in place;
the start times move with the current date. By default only a local database (localhost or the
docker compose service `db`) or SQLite is written; pass --allow-remote to seed another one.
SEED_PASSWORD is public (this repository), so a remote database needs its own password for the
seed accounts in the environment variable SEED_DEMO_PASSWORD (at least 12 characters).

Users (password SEED_PASSWORD):
- seed-deniz@example.com    hiking, camping, climbing; no joined activity (basis: interests)
- seed-mert@example.com     board games, concerts, laser tag; no joined activity
- seed-ayse@example.com     cycling, sports, city walks, trips; joined the Belgrad hike
                            (basis: interests_and_history)
- seed-zeynep@example.com   no interests (UC-16 E1: empty list)
Two organizers own the listings, so they are not the users' own listings.

Usage, from the repo root:
    python backend/scripts/seed_demo.py [--allow-remote]
"""

import argparse
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import delete, select  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core import clock  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.category import category_id_for  # noqa: E402
from app.models.listing import (  # noqa: E402
    Audience,
    CostType,
    Difficulty,
    JoinMode,
    Listing,
    ListingStatus,
    ModerationStatus,
)
from app.models.participation import JoinRequest, JoinRequestStatus  # noqa: E402
from app.models.user import ExperienceLevel, User, UserInterest  # noqa: E402
from app.schemas.common import ISTANBUL  # noqa: E402
from app.services.geo import resolve_public_area  # noqa: E402

SEED_NAMESPACE = uuid.UUID("3d0f6a52-8c1e-4b7a-9f2d-5e6c7b8a9d01")
SEED_PASSWORD = "seed-pass-123"  # local databases only
REMOTE_PASSWORD_MIN = 12
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}


@dataclass(frozen=True)
class SeedUser:
    email: str
    name: str
    interests: tuple[str, ...] = ()
    joined: tuple[str, ...] = ()  # slugs of listings with an approved participation


@dataclass(frozen=True)
class SeedListing:
    slug: str
    organizer: int  # index in ORGANIZERS
    category: str
    title: str
    description: str
    days: int  # days from today
    start: time  # Istanbul time
    lat: float
    lng: float
    address: str
    capacity: int = 8
    difficulty: Difficulty = Difficulty.BEGINNER
    cost: Decimal | None = None  # None = free
    duration_minutes: int = 180


ORGANIZERS = (
    SeedUser("seed-organizer-ece@example.com", "Ece Organizatör"),
    SeedUser("seed-organizer-can@example.com", "Can Organizer"),
)
USERS = (
    SeedUser("seed-deniz@example.com", "Deniz Yılmaz", ("hiking", "camping", "climbing")),
    SeedUser("seed-mert@example.com", "Mert Kaya", ("board_games", "concert", "laser_tag")),
    SeedUser(
        "seed-ayse@example.com",
        "Ayşe Demir",
        ("cycling", "sports", "city_walks", "trips"),
        joined=("belgrad-hike",),
    ),
    SeedUser("seed-zeynep@example.com", "Zeynep Ak"),
)
T = time
LISTINGS = (
    SeedListing(
        "belgrad-hike",
        0,
        "hiking",
        "Belgrad Ormanı sabah yürüyüşü",
        "Bentler arasında 8 km kolay tempolu yürüyüş, sonrasında çay molası.",
        3,
        T(9, 0),
        41.1795,
        28.985,
        "Neşet Suyu girişi, Bahçeköy",
    ),
    SeedListing(
        "polonezkoy-trail",
        1,
        "hiking",
        "Polonezköy nature trail hike",
        "A 12 km forest trail with a picnic stop. Bring water and good shoes.",
        5,
        T(8, 30),
        41.115,
        29.13,
        "Polonezköy village square",
        difficulty=Difficulty.INTERMEDIATE,
    ),
    SeedListing(
        "aydos-sunset",
        0,
        "hiking",
        "Aydos Ormanı gün batımı yürüyüşü",
        "Aydos tepesine çıkıp gün batımını izliyoruz; orta tempo, fener getirin.",
        9,
        T(16, 0),
        40.955,
        29.255,
        "Aydos Ormanı otoparkı",
        difficulty=Difficulty.INTERMEDIATE,
    ),
    SeedListing(
        "kilyos-camp",
        1,
        "camping",
        "Kilyos'ta hafta sonu kampı",
        "Çadırlarla bir gece, kamp ateşi ve sabah denize giriş. Malzeme listesi paylaşılacak.",
        6,
        T(14, 0),
        41.25,
        29.03,
        "Kilyos sahili",
        capacity=10,
        duration_minutes=1440,
    ),
    SeedListing(
        "sile-camp",
        0,
        "camping",
        "Overnight camping near Şile",
        "Tents, campfire and stargazing by the Black Sea coast.",
        12,
        T(15, 0),
        41.175,
        29.61,
        "Şile lighthouse",
        cost=Decimal("250"),
        duration_minutes=1440,
    ),
    SeedListing(
        "kadikoy-bouldering",
        1,
        "climbing",
        "Kadıköy bouldering akşamı",
        "Kapalı salonda başlangıç seviyesi bouldering; ayakkabı kiralanabilir.",
        2,
        T(19, 0),
        40.99,
        29.03,
        "Kadıköy bouldering salonu",
        cost=Decimal("300"),
        duration_minutes=120,
    ),
    SeedListing(
        "ballikayalar-climb",
        0,
        "climbing",
        "Outdoor rock climbing at Ballıkayalar",
        "Sport climbing day for climbers with some experience. Ropes are provided.",
        10,
        T(7, 30),
        40.83,
        29.52,
        "Ballıkayalar nature park entrance",
        difficulty=Difficulty.ADVANCED,
        capacity=6,
        duration_minutes=600,
    ),
    SeedListing(
        "bosphorus-ride",
        1,
        "cycling",
        "Boğaz kıyısında bisiklet turu",
        "Bebek'ten Sarıyer'e sahil yolunda 30 km sakin sürüş.",
        4,
        T(8, 0),
        41.077,
        29.043,
        "Bebek parkı",
    ),
    SeedListing(
        "buyukada-bike",
        0,
        "cycling",
        "Cycling around Büyükada",
        "Ferry to the island and an easy loop around it by bike.",
        8,
        T(10, 0),
        40.86,
        29.12,
        "Büyükada pier",
        cost=Decimal("150"),
        duration_minutes=300,
    ),
    SeedListing(
        "balat-walk",
        1,
        "city_walks",
        "Balat ve Fener tarihi yürüyüşü",
        "Renkli sokaklar, kiliseler ve sinagoglar; rehberli üç saatlik tur.",
        3,
        T(14, 0),
        41.03,
        28.95,
        "Balat iskelesi",
        capacity=12,
    ),
    SeedListing(
        "kadikoy-food-walk",
        0,
        "city_walks",
        "Kadıköy street food walk",
        "A relaxed walk through the market streets, tasting local food on the way.",
        7,
        T(17, 0),
        40.99,
        29.025,
        "Kadıköy ferry pier",
        cost=Decimal("400"),
    ),
    SeedListing(
        "catan-night",
        1,
        "board_games",
        "Catan ve strateji oyunları gecesi",
        "Kafede kutu oyunu gecesi; yeni başlayanlara kurallar anlatılır.",
        2,
        T(20, 0),
        40.982,
        29.025,
        "Moda'da bir kafe",
        capacity=6,
        duration_minutes=180,
    ),
    SeedListing(
        "party-games",
        0,
        "board_games",
        "Board game night: Codenames and Werewolf",
        "Party games for a big group in a café in Beşiktaş.",
        6,
        T(19, 30),
        41.043,
        29.007,
        "Beşiktaş çarşı",
        capacity=12,
    ),
    SeedListing(
        "chess-cards",
        1,
        "board_games",
        "Satranç ve kart oyunları buluşması",
        "Sakin bir kafede satranç, okey ve kart oyunları.",
        11,
        T(15, 0),
        41.026,
        29.015,
        "Üsküdar sahil",
        duration_minutes=150,
    ),
    SeedListing(
        "laser-arena",
        0,
        "laser_tag",
        "Laser tag turnuvası",
        "İki takım hâlinde kapalı arenada lazer savaşı; ekipman arenadan.",
        5,
        T(18, 0),
        40.992,
        29.12,
        "Ataşehir laser tag arenası",
        capacity=10,
        cost=Decimal("350"),
        duration_minutes=90,
    ),
    SeedListing(
        "jazz-night",
        1,
        "concert",
        "Jazz night in Galata",
        "Live jazz in a small club; we meet in front of the tower before the show.",
        4,
        T(21, 0),
        41.026,
        28.974,
        "Galata Tower square",
        capacity=5,
        cost=Decimal("600"),
    ),
    SeedListing(
        "harbiye-concert",
        0,
        "concert",
        "Harbiye'de akşam konseri",
        "Birlikte konsere gidiyoruz; biletler kişi başı, öncesinde buluşma.",
        13,
        T(20, 30),
        41.045,
        28.99,
        "Harbiye Cemil Topuzlu",
        capacity=4,
        cost=Decimal("750"),
    ),
    SeedListing(
        "bursa-trip",
        1,
        "trips",
        "Günübirlik Bursa gezisi",
        "Cumalıkızık köyü, Ulu Cami ve iskender molası; otobüsle gidiş dönüş.",
        9,
        T(7, 0),
        40.99,
        29.02,
        "Kadıköy iskelesi",
        capacity=15,
        cost=Decimal("900"),
        duration_minutes=840,
    ),
    SeedListing(
        "islands-trip",
        0,
        "trips",
        "Day trip to the Princes' Islands",
        "Ferry hopping between Heybeliada and Burgazada, with lunch by the sea.",
        12,
        T(9, 30),
        41.034,
        28.993,
        "Kabataş ferry pier",
        capacity=12,
        cost=Decimal("200"),
        duration_minutes=480,
    ),
    SeedListing(
        "halisaha",
        1,
        "sports",
        "Halı saha maçı",
        "Haftalık halı saha maçı, 14 kişi; her seviyeden oyuncu gelebilir.",
        3,
        T(20, 0),
        41.045,
        28.995,
        "Maçka halı saha",
        capacity=14,
        duration_minutes=90,
    ),
)


def seed_id(name: str) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, name)


def _user_id(db: Session, person: SeedUser) -> uuid.UUID:
    existing = db.scalar(select(User.id).where(User.email == person.email))
    return existing or seed_id(person.email)


def seed(db: Session, now: datetime, password: str = SEED_PASSWORD) -> dict[str, uuid.UUID]:
    """Writes the demo rows and commits; returns the user ids by email."""
    password_hash = hash_password(password)
    ids = {person.email: _user_id(db, person) for person in (*ORGANIZERS, *USERS)}
    # Before the users are loaded into the session, so that no stale interest stays in it.
    db.execute(delete(UserInterest).where(UserInterest.user_id.in_([ids[p.email] for p in USERS])))
    for person in (*ORGANIZERS, *USERS):
        db.merge(
            User(
                id=ids[person.email],
                email=person.email,
                password_hash=password_hash,
                display_name=person.name,
                created_at=now,
            )
        )
    db.flush()
    for person in USERS:
        for key in person.interests:
            db.add(
                UserInterest(
                    user_id=ids[person.email],
                    category_id=category_id_for(key),
                    experience_level=ExperienceLevel.BEGINNER,
                )
            )

    today = now.astimezone(ISTANBUL).date()
    for item in LISTINGS:
        area = resolve_public_area(item.lat, item.lng)
        start = datetime.combine(today + timedelta(days=item.days), item.start, tzinfo=ISTANBUL)
        db.merge(
            Listing(
                id=seed_id(item.slug),
                organizer_id=ids[ORGANIZERS[item.organizer].email],
                category_id=category_id_for(item.category),
                title=item.title,
                description=item.description,
                requirements=None,
                start_time=start,
                duration_minutes=item.duration_minutes,
                capacity=item.capacity,
                difficulty=item.difficulty,
                location_lat=item.lat,
                location_lng=item.lng,
                location_address=item.address,
                area_district=area.district,
                area_city=area.city,
                area_center_lat=area.center_lat,
                area_center_lng=area.center_lng,
                cost_type=CostType.FREE if item.cost is None else CostType.ESTIMATED,
                cost_amount=item.cost,
                join_mode=JoinMode.APPROVAL_REQUIRED,
                audience=Audience.EVERYONE,
                status=ListingStatus.OPEN,
                moderation_status=ModerationStatus.VISIBLE,
                created_at=now,
                updated_at=now,
            )
        )
    db.flush()
    for person in USERS:
        for slug in person.joined:
            db.merge(
                JoinRequest(
                    id=seed_id(f"{person.email}/{slug}"),
                    listing_id=seed_id(slug),
                    applicant_id=ids[person.email],
                    status=JoinRequestStatus.APPROVED,
                    requested_at=now,
                    approved_at=now,
                    decided_at=now,
                    created_at=now,
                )
            )
    db.commit()
    return ids


def _is_local(url: str) -> bool:
    parsed = make_url(url)
    return parsed.get_backend_name() == "sqlite" or (parsed.host or "") in LOCAL_HOSTS


def seed_password(url: str) -> str | None:
    """Password for the seed accounts of the database at `url`: SEED_PASSWORD locally,
    SEED_DEMO_PASSWORD elsewhere; None if that is missing, too short or the public one.
    seed_past_activities.py uses the same rule."""
    if _is_local(url):
        return SEED_PASSWORD
    password = os.environ.get("SEED_DEMO_PASSWORD", "")
    if len(password) < REMOTE_PASSWORD_MIN or password == SEED_PASSWORD:
        return None
    return password


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--allow-remote", action="store_true", help="also seed a database that is not local"
    )
    args = parser.parse_args()
    url = get_settings().database_url
    host = make_url(url).host or "sqlite"
    if not _is_local(url) and not args.allow_remote:
        print(f"Refusing to seed the database on {host}: not local. Use --allow-remote.")
        return 2

    password = seed_password(url)
    if password is None:
        print(
            f"Refusing to seed the database on {host}: set SEED_DEMO_PASSWORD to a password "
            f"of at least {REMOTE_PASSWORD_MIN} characters for the seed accounts."
        )
        return 2

    from app.core.database import SessionLocal

    with SessionLocal() as db:
        seed(db, clock.now(), password)
    shown = SEED_PASSWORD if _is_local(url) else "the value of SEED_DEMO_PASSWORD"
    print(
        f"Seeded {len(USERS)} users, {len(ORGANIZERS)} organizers and {len(LISTINGS)} listings "
        f"on {host}. Password of the seed users: {shown}"
    )
    print("Embeddings are computed by the background job of the running API (GEMINI_API_KEY).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
