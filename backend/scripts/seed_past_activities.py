"""Past activities for the demo (#56): listings that have already ended, so that attendance
(FR-33) and rating (FR-34) can be shown without waiting.

Timeline of a listing that ended at E: attendance can be marked from E to E+24 h, then the
rating window is open from E+24 h to E+72 h (services/trust_service.py). So:
- ended 2 h ago  -> attendance is open ("P1")
- ended 48 h ago -> rating is open ("P2")

The listing is written with the normal rules of a listing (capacity, public area of the meeting
point, moderation visible) and an approved join request for every participant. Then
rating_service.process_due runs once, like the API's background job: the listing becomes
completed and the attendance / rating notifications are created. It processes every due listing
of the database, exactly as the running API would. Running it next to the API's background job is
safe: a listing is completed under its row lock (participation_service.lock_listing), and the
unique dedup_key of a notification keeps it from being created twice.

With --with-ratings (only for activities that ended more than 72 h ago, so the rating window
is closed and the ratings count in the trust score, FR-35.1) the attendance is final (everyone
attended; --no-show EMAIL marks that participant a no-show in the first activity of the run) and
every attendee, the organizer included, has rated every other attendee once with 3–5 stars
(deterministic, mostly 4–5). No-shows neither rate nor are rated (FR-34.3). These listings are
written as completed, so no attendance or rating notifications are created for them. The trust
score of every account involved is printed at the end (trust_service.trust_of).

Seed rows are marked like in seed_demo.py: fake users have `seed-...@example.com` addresses,
listings have fixed ids (uuid5 of SEED_NAMESPACE). --cleanup deletes the rows of both scripts
and leaves real users and their own rows alone. Do not run it before or during the demo: the
accounts and listings of seed_demo.py go too.

SEED_PASSWORD of seed_demo.py is public (this repository). On a database that is not local,
--create-participants and --reset-passwords therefore need the environment variable
SEED_DEMO_PASSWORD (at least 12 characters), like seed_demo.py. --reset-passwords gives the
existing seed accounts of both scripts that password and signs them out; no other account changes.

The database comes only from the DATABASE_URL environment variable (not from .env). A database
that is not local (localhost, 127.0.0.1, ::1, docker compose `db`, SQLite) is written only with
--allow-remote. The address is never printed.

Usage, from the repo root:
    python backend/scripts/seed_past_activities.py --organizer a@x --participant b@x \
        --ended-hours-ago 2,48 [--create-participants 3] [--count 1] [--dry-run]
    python backend/scripts/seed_past_activities.py --make-moderator d@x
    python backend/scripts/seed_past_activities.py --reset-passwords [--dry-run]
    python backend/scripts/seed_past_activities.py --cleanup [--dry-run]
"""

import argparse
import os
import sys
import unicodedata
import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR.parent))
sys.path.insert(0, str(SCRIPTS_DIR))

import seed_demo  # noqa: E402
from sqlalchemy import (  # noqa: E402
    Table,
    create_engine,
    delete,
    func,
    inspect,
    or_,
    select,
    tuple_,
    update,
)
from sqlalchemy.exc import InterfaceError, OperationalError  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

import app.models  # noqa: E402, F401  (all tables in the metadata, for --cleanup)
from app.core import clock  # noqa: E402
from app.core.security import email_fingerprint, hash_password  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.models.category import Category, category_id_for  # noqa: E402
from app.models.listing import (  # noqa: E402
    Audience,
    CostType,
    Difficulty,
    JoinMode,
    Listing,
    ListingStatus,
    ModerationStatus,
)
from app.models.notification import Notification  # noqa: E402
from app.models.participation import JoinRequest, JoinRequestStatus  # noqa: E402
from app.models.trust import Attendance, AttendanceStatus, Rating  # noqa: E402
from app.models.university import UniversityDomain  # noqa: E402
from app.models.user import BioStatus, ExperienceLevel, User, UserInterest, UserRole  # noqa: E402
from app.schemas.common import ISTANBUL  # noqa: E402
from app.schemas.listing import DURATION_MAX, DURATION_MIN  # noqa: E402
from app.services import rating_service, trust_service  # noqa: E402
from app.services.geo import resolve_public_area  # noqa: E402
from app.services.trust_service import (  # noqa: E402
    ATTENDANCE_WINDOW,
    RATING_WINDOW_CLOSES_AFTER_END,
    attendance_closes_at,
    ends_at,
    rating_window_closes_at,
)

SEED_EMAIL_PREFIX = "seed-"
SEED_EMAIL_DOMAIN = "@example.com"
FAKE_EMAIL_PREFIX = "seed-past-"
# Listing ids are uuid5(SEED_NAMESPACE, "past-activity/<n>"), n < MAX_PAST_ACTIVITIES, so that
# --cleanup can find them again. A new run takes the next free numbers.
PAST_KEY = "past-activity/{}"
MAX_PAST_ACTIVITIES = 200
ITU_AYAZAGA = (41.1055, 29.0254)
CHUNK = 500
# Stars of the --with-ratings ratings, picked by a hash of (listing, rater, ratee): mostly 4–5.
STAR_PATTERN = (5, 4, 5, 5, 4, 3, 5, 4, 4, 5)
# After the end: when the organizer marked attendance and when the ratings were given.
ATTENDANCE_MARKED_AFTER_END = timedelta(hours=1)
RATED_AFTER_END = timedelta(hours=30)

BEG, MID, ADV = ExperienceLevel.BEGINNER, ExperienceLevel.INTERMEDIATE, ExperienceLevel.ADVANCED
# Domain of the university that verified personas are students of. Migration 0003 adds İTÜ to
# every database; personas of other universities stay unverified.
VERIFIED_DOMAIN = "itu.edu.tr"


@dataclass(frozen=True)
class Persona:
    """A fake participant: email seed-past-<name>@example.com, profile like a real student's."""

    name: str
    origin: str  # country and university, for the docs and the summary only
    bio: str
    interests: tuple[tuple[str, ExperienceLevel], ...]
    verified: bool  # verified student of VERIFIED_DOMAIN's university


# The first four are the demo accounts: keep their names (emails) and order. --create-participants
# N takes the first N.
FAKE_PEOPLE: tuple[Persona, ...] = (
    Persona(
        "Elif Yıldırım",
        "Türkiye · İTÜ, Architecture",
        "Architecture student at ITU. I sketch old buildings on city walks and try to get out "
        "of the city for a hike most weekends.",
        (("hiking", MID), ("city_walks", ADV), ("trips", BEG)),
        verified=True,
    ),
    Persona(
        "Burak Şahin",
        "Türkiye · İTÜ, Mechanical Engineering",
        "Mechanical engineering student at ITU. I play five-a-side twice a week and want to "
        "find people to cycle along the Bosphorus with.",
        (("sports", ADV), ("cycling", MID)),
        verified=True,
    ),
    Persona(
        "Selin Aydın",
        "Türkiye · Boğaziçi University, Psychology",
        "Psychology student at Boğaziçi. I host board game nights with friends and rarely say "
        "no to a live concert.",
        (("board_games", ADV), ("concert", MID), ("city_walks", BEG)),
        verified=False,
    ),
    Persona(
        "Emre Koç",
        "Türkiye · Yıldız Technical University, Computer Engineering",
        "Computer engineering student at Yıldız Technical University. I have been bouldering "
        "for three years and would like to try more outdoor climbing and camping.",
        (("climbing", ADV), ("camping", MID), ("hiking", MID)),
        verified=False,
    ),
    Persona(
        "Lukas Schneider",
        "Germany · Erasmus at İTÜ, Civil Engineering",
        "Erasmus student from Germany, studying civil engineering at ITU this year. Looking for "
        "weekend hiking buddies; English is easiest for me, but I am learning Turkish.",
        (("hiking", ADV), ("cycling", MID), ("trips", BEG)),
        verified=True,
    ),
    Persona(
        "Lucía Fernández",
        "Spain · exchange student at Boğaziçi University, History",
        "Exchange student from Spain at Boğaziçi, studying history. I want to explore Istanbul's "
        "neighbourhoods on foot and practise my Turkish along the way.",
        (("city_walks", MID), ("concert", BEG), ("board_games", BEG)),
        verified=False,
    ),
    Persona(
        "Chiamaka Eze",
        "Nigeria · master's student at İTÜ, Computer Science",
        "Master's student in computer science at ITU, from Nigeria. I play volleyball and like "
        "discovering live music venues; English works best for me, my Turkish is still basic.",
        (("sports", MID), ("concert", MID), ("laser_tag", BEG)),
        verified=True,
    ),
    Persona(
        "Haruka Tanaka",
        "Japan · exchange student at Sabancı University, Economics",
        "Exchange student from Japan at Sabancı University, studying economics. I enjoy strategy "
        "board games and short day trips. I prefer English for now.",
        (("board_games", MID), ("trips", MID), ("city_walks", BEG), ("laser_tag", BEG)),
        verified=False,
    ),
    Persona(
        "Merve Çetin",
        "Türkiye · Marmara University, Business Administration",
        "Business administration student at Marmara University. I try to visit a new town "
        "around Istanbul every month and would love some company.",
        (("trips", MID), ("city_walks", BEG), ("camping", BEG)),
        verified=False,
    ),
    Persona(
        "Ahmet Güler",
        "Türkiye · İTÜ, Electronics and Communication Engineering",
        "Electronics and communication engineering student at ITU. Laser tag on Fridays, board "
        "games when it rains.",
        (("laser_tag", ADV), ("board_games", MID), ("sports", BEG)),
        verified=True,
    ),
    Persona(
        "Büşra Aslan",
        "Türkiye · İTÜ, Molecular Biology and Genetics",
        "Molecular biology and genetics student at ITU. I have camped all over the Black Sea "
        "coast and just started climbing.",
        (("camping", ADV), ("hiking", ADV), ("climbing", BEG)),
        verified=True,
    ),
    Persona(
        "Oğuz Çelik",
        "Türkiye · Galatasaray University, Industrial Engineering",
        "Industrial engineering student at Galatasaray University. Long bike rides at the "
        "weekend, concerts during the week.",
        (("cycling", ADV), ("concert", MID), ("trips", MID)),
        verified=False,
    ),
)


@dataclass(frozen=True)
class Template:
    title: str
    category: str
    lat: float
    lng: float
    address: str
    description: str


# Different title, category and district for each activity of a run (the first four districts
# differ); the first is at İTÜ Ayazağa.
TEMPLATES = (
    Template(
        "Ayazağa kampüs koşusu",
        "sports",
        *ITU_AYAZAGA,
        "İTÜ Ayazağa Kampüsü, stadyum girişi",
        "Kampüs içinde 5 km hafif tempolu koşu, sonrasında esneme.",
    ),
    Template(
        "Moda'da kutu oyunu akşamı",
        "board_games",
        40.99,
        29.03,
        "Moda'da bir kafe, Kadıköy",
        "Codenames ve Catan; kurallar başta anlatıldı.",
    ),
    Template(
        "Beşiktaş sahil yürüyüşü",
        "city_walks",
        41.043,
        29.007,
        "Beşiktaş iskelesi",
        "Beşiktaş'tan Ortaköy'e sahil boyunca sakin bir yürüyüş.",
    ),
    Template(
        "Ataşehir laser tag maçı",
        "laser_tag",
        40.992,
        29.12,
        "Ataşehir laser tag arenası",
        "İki takım hâlinde kapalı arenada bir maç.",
    ),
    Template(
        "Bebek'te bisiklet turu",
        "cycling",
        41.077,
        29.043,
        "Bebek parkı",
        "Sahil yolunda kısa ve sakin bir sürüş.",
    ),
    Template(
        "Belgrad Ormanı kısa yürüyüş",
        "hiking",
        41.1795,
        28.985,
        "Neşet Suyu girişi, Bahçeköy",
        "Bentler arasında kolay tempolu kısa bir tur.",
    ),
    Template(
        "Galata'da caz dinletisi",
        "concert",
        41.026,
        28.974,
        "Galata Kulesi meydanı",
        "Küçük bir kulüpte canlı caz; kulenin önünde buluşuldu.",
    ),
    Template(
        "Balat fotoğraf yürüyüşü",
        "city_walks",
        41.03,
        28.95,
        "Balat iskelesi",
        "Renkli sokaklarda fotoğraf çekerek yürüyüş.",
    ),
)


class ScriptError(Exception):
    """A user error: printed without a traceback, exit code 2."""


# ───────── database ─────────


def database_url() -> str:
    """DATABASE_URL from the environment only, with the psycopg 3 driver (like core/config.py)."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise ScriptError("DATABASE_URL is not set.")
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def seed_id(name: str) -> uuid.UUID:
    return seed_demo.seed_id(name)


def is_seed_email(email: str) -> bool:
    email = email.lower()
    return email.startswith(SEED_EMAIL_PREFIX) and email.endswith(SEED_EMAIL_DOMAIN)


def _seed_email_clause():
    return func.lower(User.email).like(f"{SEED_EMAIL_PREFIX}%{SEED_EMAIL_DOMAIN}")


def past_listing_ids() -> list[uuid.UUID]:
    return [seed_id(PAST_KEY.format(n)) for n in range(MAX_PAST_ACTIVITIES)]


def seed_listing_ids() -> list[uuid.UUID]:
    """Every fixed listing id of seed_demo.py and of this script."""
    return [seed_id(item.slug) for item in seed_demo.LISTINGS] + past_listing_ids()


# ───────── creating past activities ─────────


@dataclass(frozen=True)
class Options:
    organizer: str
    participants: tuple[str, ...]
    create_participants: int
    ended_hours_ago: tuple[float, ...]
    count: int
    duration_minutes: int
    capacity: int | None
    title: str | None
    category_key: str | None
    lat: float | None
    lng: float | None
    address: str | None
    with_ratings: bool = False
    no_shows: tuple[str, ...] = ()


@dataclass(frozen=True)
class Planned:
    listing_id: uuid.UUID
    title: str
    category: str
    description: str
    lat: float
    lng: float
    address: str
    district: str
    start: datetime
    duration_minutes: int
    ended_hours_ago: float
    capacity: int
    participant_emails: tuple[str, ...]
    with_ratings: bool = False
    no_show_emails: tuple[str, ...] = ()


@dataclass(frozen=True)
class Outcome:
    planned: Planned
    status: str
    attendance_open: bool
    rating_open: bool

    @property
    def expected(self) -> str:
        return expected_window(self.planned.ended_hours_ago)

    @property
    def ok(self) -> bool:
        if self.status != ListingStatus.COMPLETED.value:
            return False
        if self.expected == "attendance":
            return self.attendance_open
        if self.expected == "rating":
            return self.rating_open
        return not (self.attendance_open or self.rating_open)


def expected_window(hours: float) -> str:
    ended = timedelta(hours=hours)
    if ended < ATTENDANCE_WINDOW:
        return "attendance"
    if ended < RATING_WINDOW_CLOSES_AFTER_END:
        return "rating"
    return "none"


def fake_person_email(name: str) -> str:
    ascii_name = (
        unicodedata.normalize("NFKD", name.replace("ı", "i").replace("İ", "I"))
        .encode("ascii", "ignore")
        .decode()
    )
    slug = "-".join(ascii_name.lower().split())
    return f"{FAKE_EMAIL_PREFIX}{slug}{SEED_EMAIL_DOMAIN}"


def _active_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def _require_users(db: Session, emails: Iterable[str], now: datetime) -> dict[str, User]:
    found: dict[str, User] = {}
    missing, unusable = [], []
    for email in emails:
        user = _active_user(db, email)
        if user is None:
            missing.append(email)
        elif user.is_deleted or user.is_suspended_at(now):
            unusable.append(email)
        else:
            found[email] = user
    if missing:
        raise ScriptError(f"No account with these emails (users are not created): {missing}")
    if unusable:
        raise ScriptError(f"These accounts are deleted or suspended: {unusable}")
    return found


def _free_past_ids(db: Session, needed: int) -> list[tuple[int, uuid.UUID]]:
    candidates = [(n, seed_id(PAST_KEY.format(n))) for n in range(MAX_PAST_ACTIVITIES)]
    taken = set(
        db.scalars(select(Listing.id).where(Listing.id.in_([i for _, i in candidates]))).all()
    )
    free = [(n, i) for n, i in candidates if i not in taken]
    if len(free) < needed:
        raise ScriptError(f"Only {len(free)} free past-activity ids left; run --cleanup first.")
    return free[:needed]


def _check_options(options: Options) -> None:
    if not options.ended_hours_ago or any(hours <= 0 for hours in options.ended_hours_ago):
        raise ScriptError("--ended-hours-ago needs positive numbers, e.g. 2 or 2,48.")
    if not DURATION_MIN <= options.duration_minutes <= DURATION_MAX:
        raise ScriptError(f"--duration-minutes must be {DURATION_MIN}–{DURATION_MAX}.")
    if options.count < 1:
        raise ScriptError("--count must be at least 1.")
    if not 0 <= options.create_participants <= len(FAKE_PEOPLE):
        raise ScriptError(f"--create-participants must be 0–{len(FAKE_PEOPLE)}.")
    if not options.participants and options.create_participants == 0:
        raise ScriptError("Give at least one --participant or --create-participants N.")
    organizer = options.organizer.strip().lower()
    if organizer in {email.strip().lower() for email in options.participants}:
        raise ScriptError("The organizer cannot also be a participant.")
    if (options.lat is None) != (options.lng is None):
        raise ScriptError("Give --lat and --lng together.")
    if options.no_shows and not options.with_ratings:
        raise ScriptError("--no-show needs --with-ratings.")
    window = RATING_WINDOW_CLOSES_AFTER_END.total_seconds() / 3600
    too_new = [hours for hours in options.ended_hours_ago if hours <= window]
    if options.with_ratings and too_new:
        raise ScriptError(
            f"--with-ratings needs activities that ended more than {window:g} h ago (the rating "
            f"window must be closed for the ratings to count); got {too_new}."
        )
    total = 1 + len(set(options.participants)) + options.create_participants
    if options.capacity is not None and options.capacity < max(2, total):
        raise ScriptError(f"--capacity must be at least {max(2, total)} (organizer included).")


def plan(db: Session, options: Options, now: datetime) -> list[Planned]:
    """Checks everything and returns what would be written; writes nothing."""
    _check_options(options)
    _require_users(db, [options.organizer, *dict.fromkeys(options.participants)], now)
    keys = {options.category_key} if options.category_key else {t.category for t in TEMPLATES}
    known = set(db.scalars(select(Category.key).where(Category.key.in_(keys))).all())
    if keys - known:
        raise ScriptError(f"Unknown category key(s): {sorted(keys - known)}")

    participant_emails = tuple(
        dict.fromkeys(
            [email.strip().lower() for email in options.participants]
            + [fake_person_email(p.name) for p in FAKE_PEOPLE[: options.create_participants]]
        )
    )
    no_shows = tuple(dict.fromkeys(email.strip().lower() for email in options.no_shows))
    strangers = [email for email in no_shows if email not in participant_emails]
    if strangers:
        raise ScriptError(f"--no-show must name participants (not the organizer): {strangers}")
    capacity = options.capacity or max(2, 1 + len(participant_emails))
    jobs = [hours for hours in options.ended_hours_ago for _ in range(options.count)]
    ids = _free_past_ids(db, len(jobs))
    planned = []
    for position, (hours, (_, listing_id)) in enumerate(zip(jobs, ids, strict=True)):
        template = TEMPLATES[position % len(TEMPLATES)]
        if options.title:
            title = options.title if len(jobs) == 1 else f"{options.title} ({position + 1})"
        else:
            title = template.title
        lat = options.lat if options.lat is not None else template.lat
        lng = options.lng if options.lng is not None else template.lng
        start = now - timedelta(hours=hours, minutes=options.duration_minutes)
        planned.append(
            Planned(
                listing_id=listing_id,
                title=title[:100],
                category=options.category_key or template.category,
                description=template.description,
                lat=lat,
                lng=lng,
                address=(options.address or template.address)[:200],
                district=resolve_public_area(lat, lng).district,
                start=start,
                duration_minutes=options.duration_minutes,
                ended_hours_ago=hours,
                capacity=capacity,
                participant_emails=participant_emails,
                with_ratings=options.with_ratings,
                # Only in the first activity: one no-show penalty, no "Often cancels" badge.
                no_show_emails=no_shows if position == 0 else (),
            )
        )
    return planned


def _verified_university(db: Session) -> uuid.UUID | None:
    return db.scalar(
        select(UniversityDomain.university_id).where(UniversityDomain.domain == VERIFIED_DOMAIN)
    )


def _ensure_fake_people(db: Session, count: int, now: datetime, password: str) -> None:
    """Like seed_demo.py: fixed id from the email, `password`; the profile (bio, interests,
    student status) is rewritten on every run. A verified persona gets the fields that
    verification_service.confirm_verification writes, with the fingerprint of the persona's own
    example.com address, so that no real school address is taken (FR-56.2). No link token."""
    password_hash = hash_password(password)
    university = _verified_university(db)
    if university is None and any(p.verified for p in FAKE_PEOPLE[:count]):
        print(f"Warning: no university with the domain {VERIFIED_DOMAIN}; nobody is verified.")
    for persona in FAKE_PEOPLE[:count]:
        email = fake_person_email(persona.name)
        user_id = db.scalar(select(User.id).where(User.email == email)) or seed_id(email)
        verified = persona.verified and university is not None
        db.execute(delete(UserInterest).where(UserInterest.user_id == user_id))
        db.merge(
            User(
                id=user_id,
                email=email,
                password_hash=password_hash,
                display_name=persona.name,
                bio=persona.bio,
                bio_status=BioStatus.VISIBLE,
                verified_university_id=university if verified else None,
                student_email_hash=email_fingerprint(email) if verified else None,
                verified_at=now - timedelta(days=20) if verified else None,
                created_at=now - timedelta(days=30),
            )
        )
        db.flush()
        for key, level in persona.interests:
            db.add(
                UserInterest(
                    user_id=user_id, category_id=category_id_for(key), experience_level=level
                )
            )
    db.flush()


def seed_account_emails() -> list[str]:
    """The exact addresses of the accounts that this script and seed_demo.py create."""
    demo = [person.email for person in (*seed_demo.ORGANIZERS, *seed_demo.USERS)]
    return demo + [fake_person_email(persona.name) for persona in FAKE_PEOPLE]


def reset_passwords(db: Session, password: str, now: datetime, dry_run: bool) -> list[str]:
    """Gives the existing seed accounts `password` and ends their sessions; returns their
    emails. Commits, unless `dry_run`."""
    accounts = db.scalars(
        select(User).where(User.email.in_(seed_account_emails())).order_by(User.email)
    ).all()
    emails = [account.email for account in accounts]
    if dry_run:
        return emails
    password_hash = hash_password(password)
    for account in accounts:
        account.password_hash = password_hash
        account.sessions_valid_from = now.replace(microsecond=0)  # like a password reset
    db.commit()
    return emails


def write(
    db: Session, options: Options, planned: Sequence[Planned], now: datetime, password: str
) -> None:
    """Writes the planned listings and approved join requests and commits. `password` is for the
    fake participants."""
    _ensure_fake_people(db, options.create_participants, now, password)
    organizer = _active_user(db, options.organizer)
    assert organizer is not None  # checked in plan()
    for item in planned:
        area = resolve_public_area(item.lat, item.lng)
        created = item.start - timedelta(days=2)  # not counted in today's listing limit
        listing = Listing(
            id=item.listing_id,
            organizer_id=organizer.id,
            category_id=category_id_for(item.category),
            title=item.title,
            description=item.description,
            requirements=None,
            start_time=item.start,
            duration_minutes=item.duration_minutes,
            capacity=item.capacity,
            difficulty=Difficulty.BEGINNER,
            location_lat=item.lat,
            location_lng=item.lng,
            location_address=item.address,
            area_district=area.district,
            area_city=area.city,
            area_center_lat=area.center_lat,
            area_center_lng=area.center_lng,
            cost_type=CostType.FREE,
            cost_amount=None,
            join_mode=JoinMode.APPROVAL_REQUIRED,
            audience=Audience.EVERYONE,
            # Completed long ago when rated; otherwise full when every place is taken, as
            # participation_service would store it, and process_due completes it.
            status=(
                ListingStatus.COMPLETED
                if item.with_ratings
                else ListingStatus.FULL
                if 1 + len(item.participant_emails) >= item.capacity
                else ListingStatus.OPEN
            ),
            moderation_status=ModerationStatus.VISIBLE,
            created_at=created,
            updated_at=created,
        )
        db.add(listing)
        db.flush()
        for email in item.participant_emails:
            user = _active_user(db, email)
            assert user is not None
            requested = item.start - timedelta(days=1, hours=1)
            approved = item.start - timedelta(days=1)
            db.add(
                JoinRequest(
                    id=seed_id(f"{item.listing_id}/{email}"),
                    listing_id=item.listing_id,
                    applicant_id=user.id,
                    status=JoinRequestStatus.APPROVED,
                    requested_at=requested,
                    approved_at=approved,
                    decided_at=approved,
                    created_at=requested,
                    updated_at=approved,
                )
            )
        if item.with_ratings:
            _write_attendance_and_ratings(db, item, organizer)
    db.commit()


def stars_for(listing_id: uuid.UUID, rater_id: uuid.UUID, ratee_id: uuid.UUID) -> int:
    return STAR_PATTERN[seed_id(f"{listing_id}/{rater_id}/{ratee_id}").int % len(STAR_PATTERN)]


def _write_attendance_and_ratings(db: Session, item: Planned, organizer: User) -> None:
    """Final attendance and the ratings of the attendees, as rating_service would allow them:
    every attendee rates every other attendee once; no-shows neither rate nor are rated."""
    end = item.start + timedelta(minutes=item.duration_minutes)
    attendees = [organizer.id]
    for email in item.participant_emails:
        user = _active_user(db, email)
        assert user is not None
        no_show = email in item.no_show_emails
        db.add(
            Attendance(
                listing_id=item.listing_id,
                user_id=user.id,
                status=(AttendanceStatus.NO_SHOW if no_show else AttendanceStatus.ATTENDED).value,
                marked_at=end + ATTENDANCE_MARKED_AFTER_END,
            )
        )
        if not no_show:
            attendees.append(user.id)
    for rater in attendees:
        for ratee in attendees:
            if rater == ratee:
                continue
            db.add(
                Rating(
                    id=seed_id(f"{item.listing_id}/rating/{rater}/{ratee}"),
                    listing_id=item.listing_id,
                    rater_id=rater,
                    ratee_id=ratee,
                    stars=stars_for(item.listing_id, rater, ratee),
                    created_at=end + RATED_AFTER_END,
                )
            )
    db.flush()


def check(db: Session, planned: Sequence[Planned], now: datetime) -> list[Outcome]:
    db.expire_all()
    outcomes = []
    for item in planned:
        listing = db.get(Listing, item.listing_id)
        assert listing is not None
        attendance_open = rating_service.has_ended(
            listing, now
        ) and not rating_service.attendance_final(listing, now)
        outcomes.append(
            Outcome(
                planned=item,
                status=listing.status.value,
                attendance_open=attendance_open,
                rating_open=rating_service.rating_window_open(listing, now),
            )
        )
    return outcomes


def _local(moment: datetime) -> str:
    return moment.astimezone(ISTANBUL).strftime("%d %b %Y %H:%M")


def describe(item: Planned) -> str:
    listing = Listing(start_time=item.start, duration_minutes=item.duration_minutes)
    return (
        f"  {item.listing_id}  {item.title!r} ({item.category}, {item.district})\n"
        f"    ended {_local(ends_at(listing))} ({item.ended_hours_ago:g} h ago), "
        f"{len(item.participant_emails)} participant(s), capacity {item.capacity}\n"
        f"    attendance until {_local(attendance_closes_at(listing))}, "
        f"rating until {_local(rating_window_closes_at(listing))} (Istanbul time)\n"
        f"    expected: {expected_window(item.ended_hours_ago)} open; "
        f"web: /listings/{item.listing_id}"
        + (
            f"\n    with ratings: {rating_count(item)}"
            + (f", no-show: {', '.join(item.no_show_emails)}" if item.no_show_emails else "")
            if item.with_ratings
            else ""
        )
    )


def rating_count(item: Planned) -> int:
    attendees = 1 + len(item.participant_emails) - len(item.no_show_emails)
    return attendees * (attendees - 1)


# ───────── trust summary ─────────


def trust_summary(db: Session, emails: Sequence[str], now: datetime) -> list[str]:
    """Trust score and counted ratings of each account, as the API shows them."""
    db.expire_all()
    lines = []
    for email in emails:
        user = _active_user(db, email)
        if user is None:
            continue
        trust = trust_service.trust_of(db, user, now)
        no_shows = db.scalar(
            select(func.count())
            .select_from(Attendance)
            .where(Attendance.user_id == user.id, Attendance.status == AttendanceStatus.NO_SHOW)
        )
        score = "New member" if trust.score is None else f"{trust.score:.1f}"
        extra = f", {no_shows} no-show(s)" if no_shows else ""
        badge = ", Often cancels" if trust.often_cancels else ""
        counts = f"{trust.rating_count} rating(s){extra}{badge}"
        lines.append(f"  {user.display_name} <{email}>: {score} ({counts})")
    return lines


# ───────── moderator ─────────


def make_moderator(db: Session, email: str, dry_run: bool) -> str:
    user = _active_user(db, email)
    if user is None or user.is_deleted:
        raise ScriptError(f"No account with this email: {email!r}")
    if user.role is UserRole.MODERATOR:
        return f"{email} is already a moderator."
    if dry_run:
        return f"Would make {email} a moderator."
    db.execute(update(User).where(User.id == user.id).values(role=UserRole.MODERATOR))
    db.commit()
    return f"{email} is now a moderator (sign out and in again, or reload)."


# ───────── cleanup ─────────


@dataclass
class CleanupPlan:
    deletes: dict[str, set[tuple]]
    nulls: dict[tuple[str, str], set[tuple]]

    def counts(self) -> dict[str, int]:
        return {name: len(rows) for name, rows in sorted(self.deletes.items()) if rows}

    def null_counts(self) -> dict[str, int]:
        return {
            f"{table}.{column}": len(rows - self.deletes.get(table, set()))
            for (table, column), rows in sorted(self.nulls.items())
            if rows - self.deletes.get(table, set())
        }


def _pk_cols(table: Table):
    return list(table.primary_key.columns)


def _chunks(values: Sequence, size: int = CHUNK):
    for index in range(0, len(values), size):
        yield values[index : index + size]


def _rows(db: Session, table: Table, column, values: Sequence) -> set[tuple]:
    found: set[tuple] = set()
    for part in _chunks(list(values)):
        found.update(
            tuple(row) for row in db.execute(select(*_pk_cols(table)).where(column.in_(part)))
        )
    return found


def plan_cleanup(db: Session) -> CleanupPlan:
    """Rows to delete (seed users, seed listings and everything that depends on them) and
    references to them in other rows that become NULL, as the foreign keys define."""
    # Only tables that exist (e.g. the embedding tables need the pgvector extension).
    existing = set(inspect(db.connection()).get_table_names())
    tables = {name: table for name, table in Base.metadata.tables.items() if name in existing}
    result = CleanupPlan(deletes=defaultdict(set), nulls=defaultdict(set))

    def visit(table: Table, rows: set[tuple]) -> None:
        new = rows - result.deletes[table.name]
        if not new:
            return
        result.deletes[table.name] |= new
        (pk,) = _pk_cols(table) if len(_pk_cols(table)) == 1 else (None,)
        for child in tables.values():
            for fk in child.foreign_keys:
                if fk.column.table is not table:
                    continue
                if pk is None or fk.column is not pk:
                    raise ScriptError(f"Unexpected foreign key {child.name}.{fk.parent.name}")
                children = _rows(db, child, fk.parent, [row[0] for row in new])
                if not children:
                    continue
                if fk.ondelete == "CASCADE":
                    visit(child, children)
                elif fk.ondelete == "SET NULL":
                    result.nulls[(child.name, fk.parent.name)] |= children
                else:
                    raise ScriptError(
                        f"{len(children)} row(s) of {child.name} refer to seed rows of "
                        f"{table.name}; nothing was deleted."
                    )

    users = tables["users"]
    listings = tables["listings"]
    seed_users = [row[0] for row in db.execute(select(User.id).where(_seed_email_clause()))]
    seed_listings = {
        row[0]
        for row in db.execute(
            select(Listing.id).where(
                or_(Listing.id.in_(seed_listing_ids()), Listing.organizer_id.in_(seed_users))
            )
        )
    }
    visit(listings, {(i,) for i in seed_listings})
    visit(users, {(i,) for i in seed_users})
    # Notifications about seed listings and their join requests go too (they only SET NULL).
    notifications = tables["notifications"]
    about = _rows(db, notifications, Notification.listing_id, list(seed_listings))
    requests = [row[0] for row in result.deletes.get("join_requests", set())]
    about |= _rows(db, notifications, Notification.join_request_id, requests)
    visit(notifications, about)
    return result


def run_cleanup(db: Session, cleanup: CleanupPlan) -> None:
    tables = Base.metadata.tables
    for (table_name, column_name), rows in cleanup.nulls.items():
        table = tables[table_name]
        rows = sorted(rows - cleanup.deletes.get(table_name, set()), key=str)
        cols = _pk_cols(table)
        for part in _chunks(rows):
            db.execute(
                update(table).where(tuple_(*cols).in_(part)).values({column_name: None})
                if len(cols) > 1
                else update(table)
                .where(cols[0].in_([r[0] for r in part]))
                .values({column_name: None})
            )
    for table in reversed(Base.metadata.sorted_tables):
        if table.name not in cleanup.deletes:
            continue
        rows = sorted(cleanup.deletes.get(table.name, set()), key=str)
        cols = _pk_cols(table)
        for part in _chunks(rows):
            if len(cols) == 1:
                db.execute(delete(table).where(cols[0].in_([r[0] for r in part])))
            else:
                db.execute(delete(table).where(tuple_(*cols).in_(part)))
    db.commit()


# ───────── command line ─────────


def _hours(value: str) -> tuple[float, ...]:
    try:
        return tuple(float(part) for part in value.split(",") if part.strip())
    except ValueError as error:
        raise argparse.ArgumentTypeError("use numbers, e.g. 2 or 2,48") from error


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--organizer", metavar="EMAIL", help="existing account that organised it")
    p.add_argument(
        "--participant",
        metavar="EMAIL",
        action="append",
        default=[],
        help="existing account, approved participant (repeat for more)",
    )
    p.add_argument(
        "--create-participants",
        type=int,
        default=0,
        metavar="N",
        help=f"also add N fake seed participants (max {len(FAKE_PEOPLE)})",
    )
    p.add_argument("--ended-hours-ago", type=_hours, metavar="H[,H...]", help="e.g. 2,48")
    p.add_argument("--count", type=int, default=1, help="activities per --ended-hours-ago value")
    p.add_argument("--duration-minutes", type=int, default=30)
    p.add_argument("--capacity", type=int, help="default: organizer + participants")
    p.add_argument("--title")
    p.add_argument("--category-key", help="e.g. hiking, sports, board_games")
    p.add_argument("--lat", type=float, help=f"meeting point; default İTÜ Ayazağa {ITU_AYAZAGA}")
    p.add_argument("--lng", type=float)
    p.add_argument("--address", help="meeting point description")
    p.add_argument(
        "--with-ratings",
        action="store_true",
        help="final attendance and ratings (activities that ended more than 72 h ago)",
    )
    p.add_argument(
        "--no-show",
        metavar="EMAIL",
        action="append",
        default=[],
        help="with --with-ratings: this participant was a no-show in the first activity",
    )
    p.add_argument("--make-moderator", metavar="EMAIL", help="only sets the moderator role")
    p.add_argument(
        "--reset-passwords",
        action="store_true",
        help="give the existing seed accounts of both scripts a new password (SEED_DEMO_PASSWORD "
        "if the database is not local) and sign them out",
    )
    p.add_argument(
        "--cleanup", action="store_true", help="delete the rows of this script and seed_demo.py"
    )
    p.add_argument("--dry-run", action="store_true", help="show what would happen; write nothing")
    p.add_argument("--allow-remote", action="store_true", help="allow a database that is not local")
    return p


def _options(args: argparse.Namespace) -> Options:
    return Options(
        organizer=args.organizer,
        participants=tuple(args.participant),
        create_participants=args.create_participants,
        ended_hours_ago=args.ended_hours_ago or (),
        count=args.count,
        duration_minutes=args.duration_minutes,
        capacity=args.capacity,
        title=args.title,
        category_key=args.category_key,
        lat=args.lat,
        lng=args.lng,
        address=args.address,
        with_ratings=args.with_ratings,
        no_shows=tuple(args.no_show),
    )


def _run(db: Session, args: argparse.Namespace, password: str, local: bool) -> int:
    now = clock.now()
    shown = seed_demo.SEED_PASSWORD if local else "the value of SEED_DEMO_PASSWORD"
    prefix = "[dry run] " if args.dry_run else ""
    if args.cleanup:
        cleanup = plan_cleanup(db)
        counts, nulls = cleanup.counts(), cleanup.null_counts()
        print(f"{prefix}Rows to delete: {counts or 'none'}")
        if nulls:
            print(f"{prefix}References to set to NULL in kept rows: {nulls}")
        if args.dry_run or not counts:
            db.rollback()
            return 0
        run_cleanup(db, cleanup)
        print("Deleted.")
        return 0

    if args.reset_passwords:
        emails = reset_passwords(db, password, now, args.dry_run)
        print(f"{prefix}{len(emails)} seed account(s) get a new password and are signed out:")
        for email in emails:
            print(f"  {email}")
        if not args.dry_run:
            print(f"New password: {shown}")
        return 0

    if args.make_moderator:
        print(prefix + make_moderator(db, args.make_moderator, args.dry_run))
    if not args.organizer:
        return 0

    options = _options(args)
    planned = plan(db, options, now)
    print(f"{prefix}{len(planned)} past activit{'y' if len(planned) == 1 else 'ies'}:")
    for item in planned:
        print(describe(item))
    if args.dry_run:
        db.rollback()
        return 0
    write(db, options, planned, now, password)
    rating_service.process_due(db, now)
    outcomes = check(db, planned, now)
    failed = [o for o in outcomes if not o.ok]
    for outcome in outcomes:
        state = (
            "attendance open"
            if outcome.attendance_open
            else "rating open"
            if outcome.rating_open
            else "no window open"
        )
        mark = "OK" if outcome.ok else "UNEXPECTED"
        print(f"  {mark}: {outcome.planned.listing_id} {outcome.status}, {state}")
    print("Trust scores (counted ratings only, as the API shows them):")
    for line in trust_summary(db, [options.organizer, *planned[0].participant_emails], now):
        print(line)
    if options.create_participants:
        print(f"Fake participants' password: {shown}")
    return 1 if failed else 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.cleanup and (args.organizer or args.make_moderator):
        print("--cleanup cannot be combined with --organizer or --make-moderator.")
        return 2
    if args.reset_passwords and (args.cleanup or args.organizer or args.make_moderator):
        print("--reset-passwords cannot be combined with another action.")
        return 2
    if not (args.cleanup or args.organizer or args.make_moderator or args.reset_passwords):
        print("Nothing to do: give --organizer, --make-moderator, --reset-passwords or --cleanup.")
        return 2
    try:
        url = database_url()
        local = seed_demo._is_local(url)
        if not local and not args.allow_remote:
            print("Refusing: DATABASE_URL is not a local database. Pass --allow-remote.")
            return 2
        password = seed_demo.seed_password(url)
        if password is None and (args.create_participants or args.reset_passwords):
            print(
                "Refusing: set SEED_DEMO_PASSWORD to a password of at least "
                f"{seed_demo.REMOTE_PASSWORD_MIN} characters for the seed accounts."
            )
            return 2
        print(f"Database: {'local' if local else 'remote (--allow-remote)'}")
        engine = create_engine(url, hide_parameters=True)
        try:
            with sessionmaker(bind=engine, expire_on_commit=False)() as db:
                return _run(db, args, password or "", local)
        finally:
            engine.dispose()
    except ScriptError as error:
        print(f"Error: {error}")
        return 2
    except (OperationalError, InterfaceError) as error:
        # The driver's message can name the server; print only the kind of error.
        print(f"Database error ({type(error.orig).__name__}); nothing more is printed.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
