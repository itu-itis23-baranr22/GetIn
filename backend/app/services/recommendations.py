"""Kullanıcıya önerilen ilanlar: GET /recommendations (#35; FR-39, FR-40, UC-16).

Uygunluk (FR-39.2) SQL'de süzülür: participation_service.joinable_conditions (katılım isteğinin
kuralları: görünür, başlamamış, kendi ilanı değil, aktif ya da reddedilmiş isteği yok, kitlesinde)
ve yalnızca `open` durum, çünkü dolu ilan önerilmez. Engelleme (FR-38) henüz yok, bkz. TODO.

Kullanıcı vektörü app.recommendations.RecommendationService ile hesaplanır: ilgi alanı
kategorilerinin vektörleri + HISTORY_WEIGHT × onaylı katıldığı ilanların embedding'leri.
Sıralama:
- PostgreSQL: pgvector ile tek sorgu: `ORDER BY embedding <=> :user_vector, start_time, id LIMIT`.
- Diğer veritabanları (SQLite testleri): aynı adaylar yüklenir, RecommendationService.rank sıralar.
İki yol aynı sonucu verir (tests/backend/recommendations_api/test_pgvector.py). Embedding'i
olmayan ilanlar, ilgi alanı kategorisindeyse sona eklenir, başlangıç sırasıyla (#58).

Yalnızca ayarlardaki modelin (GEMINI_EMBEDDING_MODEL) vektörleri kullanılır: iki modelin vektörleri
karşılaştırılamaz. Model değişince eski vektörler, arka plan görevi onları yeniden üretene kadar
yokmuş gibi sayılır (services/listing_embeddings.py, #90 review).
"""

import uuid
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import ColumnElement, Float, and_, bindparam, cast, select
from sqlalchemy.orm import Session

from app.api.listing_views import listing_summary
from app.core.config import get_settings
from app.models.category import Category
from app.models.club import Club
from app.models.embedding import EMBEDDING_DIMENSIONS, CategoryEmbedding, ListingEmbedding
from app.models.listing import Listing, ListingStatus
from app.models.participation import JoinRequest, JoinRequestStatus
from app.models.user import User
from app.recommendations import (
    MAX_RECOMMENDATIONS,
    HistoryItem,
    ListingCandidate,
    RecommendationService,
    UserContext,
    Vector,
)
from app.schemas.listing import ClubBadge
from app.schemas.recommendation import Recommendations
from app.services import participation_service


def recommend_for(
    db: Session,
    user: User,
    now: datetime,
    *,
    model: str | None = None,
    use_pgvector: bool | None = None,
) -> Recommendations:
    """`model`: kullanılan vektörlerin modeli, verilmezse ayarlardaki GEMINI_EMBEDDING_MODEL.
    `use_pgvector` None ise veritabanına göre seçilir; testler iki yolu da zorlayabilir."""
    if model is None:
        model = get_settings().gemini_embedding_model
    history = _history(db, user.id, model)
    basis = "interests_and_history" if history else "interests"
    interests = frozenset(interest.category.key for interest in user.interests)
    if not interests:  # UC-16 E1: istemci profilde boş ilgi alanı listesini görür
        return Recommendations(basis=basis, items=[])

    service = RecommendationService(_category_vectors(db, model), dimensions=EMBEDDING_DIMENSIONS)
    context = UserContext(
        user_id=str(user.id), interest_category_ids=interests, history=tuple(history)
    )
    conditions = [
        *participation_service.joinable_conditions(
            user, now, participation_service.member_club_ids(db, user.id)
        ),
        Listing.status == ListingStatus.OPEN,  # dolu ilan önerilmez (FR-39.2)
    ]
    if use_pgvector is None:
        use_pgvector = db.get_bind().dialect.name == "postgresql"
    rank = _rank_in_postgres if use_pgvector else _rank_in_python
    ranked = rank(db, service, context, conditions, model)

    listings = {
        listing.id: listing for listing in db.scalars(select(Listing).where(Listing.id.in_(ranked)))
    }
    clubs = _club_badges(db, (listing.club_id for listing in listings.values()))
    return Recommendations(
        basis=basis,
        items=[
            listing_summary(listings[listing_id], clubs.get(listings[listing_id].club_id))
            for listing_id in ranked
        ],
    )


def _embedding_of_listing(model: str) -> ColumnElement[bool]:
    """Join condition: the listing's embedding, only if `model` made it."""
    return and_(ListingEmbedding.listing_id == Listing.id, ListingEmbedding.model == model)


def _history(db: Session, user_id: uuid.UUID, model: str) -> list[HistoryItem]:
    """Onaylı katıldığı ilanlar (FR-39.1); embedding'i yoksa kategori vektörü kullanılır."""
    rows = db.execute(
        select(Category.key, ListingEmbedding.embedding)
        .select_from(JoinRequest)
        .join(Listing, Listing.id == JoinRequest.listing_id)
        .join(Category, Category.id == Listing.category_id)
        .outerjoin(ListingEmbedding, _embedding_of_listing(model))
        .where(
            JoinRequest.applicant_id == user_id,
            JoinRequest.status == JoinRequestStatus.APPROVED,
        )
        .order_by(Listing.start_time, Listing.id)
    ).all()
    return [HistoryItem(category_id=key, embedding=embedding) for key, embedding in rows]


def _category_vectors(db: Session, model: str) -> dict[str, Vector]:
    rows = db.execute(
        select(Category.key, CategoryEmbedding.embedding)
        .join(CategoryEmbedding, CategoryEmbedding.category_id == Category.id)
        .where(CategoryEmbedding.model == model)
    ).all()
    return dict(rows)


def _rank_in_python(
    db: Session,
    service: RecommendationService,
    context: UserContext,
    conditions: list[ColumnElement[bool]],
    model: str,
) -> list[uuid.UUID]:
    rows = db.execute(
        select(Listing.id, Category.key, Listing.start_time, ListingEmbedding.embedding)
        .join(Category, Category.id == Listing.category_id)
        .outerjoin(ListingEmbedding, _embedding_of_listing(model))
        .where(*conditions)
    ).all()
    # rank() yalnızca kimliği, kategoriyi, başlangıcı ve embedding'i kullanır; uygunluk SQL'de
    # denetlendiği için diğer alanlar boş bırakılır.
    candidates = [
        ListingCandidate(
            listing_id=str(listing_id),
            organizer_id="",
            category_id=key,
            title="",
            description="",
            start_time=start_time,
            capacity=0,
            embedding=embedding,
        )
        for listing_id, key, start_time, embedding in rows
    ]
    return [uuid.UUID(item.listing_id) for item in service.rank(context, candidates)]


def _rank_in_postgres(
    db: Session,
    service: RecommendationService,
    context: UserContext,
    conditions: list[ColumnElement[bool]],
    model: str,
) -> list[uuid.UUID]:
    from pgvector.sqlalchemy import Vector as PgVector

    user_vector = service.user_vector(context)
    ranked: list[uuid.UUID] = []
    if user_vector is not None:
        query_vector = cast(
            bindparam("user_vector", user_vector, type_=PgVector(EMBEDDING_DIMENSIONS)),
            PgVector(EMBEDDING_DIMENSIONS),
        )
        distance = ListingEmbedding.embedding.op("<=>", return_type=Float)(query_vector)
        ranked = list(
            db.scalars(
                select(Listing.id)
                .join(ListingEmbedding, _embedding_of_listing(model))
                .where(*conditions)
                .order_by(distance, Listing.start_time, Listing.id)
                .limit(MAX_RECOMMENDATIONS)
            )
        )
    if len(ranked) == MAX_RECOMMENDATIONS:
        return ranked

    # Puanlanamayanlar (#58): ilgi alanı kategorisindeki embedding'siz ilanlar; kullanıcı vektörü
    # yoksa (kategori vektörleri henüz üretilmedi) ilgi alanı kategorisindeki tüm ilanlar.
    unscored = (
        select(Listing.id)
        .join(Category, Category.id == Listing.category_id)
        .where(*conditions, Category.key.in_(context.interest_category_ids))
    )
    if user_vector is not None:
        unscored = unscored.outerjoin(ListingEmbedding, _embedding_of_listing(model)).where(
            ListingEmbedding.listing_id.is_(None)
        )
    ranked += db.scalars(
        unscored.order_by(Listing.start_time, Listing.id).limit(MAX_RECOMMENDATIONS - len(ranked))
    )
    return ranked


def _club_badges(db: Session, club_ids: Iterable[uuid.UUID | None]) -> dict[uuid.UUID, ClubBadge]:
    wanted = {club_id for club_id in club_ids if club_id is not None}
    if not wanted:
        return {}
    return {
        club.id: ClubBadge(id=club.id, name=club.name, logo_url=club.logo_url)
        for club in db.scalars(select(Club).where(Club.id.in_(wanted)))
    }
