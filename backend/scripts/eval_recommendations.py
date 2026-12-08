"""AI evaluation of the recommendations (#35; FR-39.1), outside pytest.

Writes the demo data of seed_demo.py into an in-memory SQLite database, computes the real Gemini
embeddings with the same step as the background job (services/listing_embeddings.refresh) and
asks services/recommendations.recommend_for for each seed user with interests, as
GET /recommendations does. Prints the first 5 recommendations of each user and the share of them
in one of the user's interest categories.

FR-39.1 target: at least 70% of the first 5 match an interest of the user (over all seed users).

Needs GEMINI_API_KEY (environment or .env, as for the app); without it the script explains this
and exits with code 2. The key is never printed. Only listing and category texts are sent.

Usage, from the repo root:
    python backend/scripts/eval_recommendations.py
"""

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR.parent))
sys.path.insert(0, str(SCRIPTS_DIR))

import seed_demo  # noqa: E402
from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401  (registers every table)
from app.core import clock  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.models.category import Category, category_id_for  # noqa: E402
from app.models.embedding import CategoryEmbedding, ListingEmbedding  # noqa: E402
from app.models.user import User  # noqa: E402
from app.recommendations import DEFAULT_CATEGORIES, build_embedder  # noqa: E402
from app.services import listing_embeddings, recommendations  # noqa: E402

TOP = 5
TARGET = 0.70


def main() -> int:
    settings = get_settings()
    embedder = build_embedder(settings=settings)
    if embedder is None:
        print(
            "GEMINI_API_KEY is not set (environment or .env), so the evaluation needs the real "
            "embedding service and cannot run. Set the key and run the script again."
        )
        return 2

    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    now = clock.now()
    with factory() as db:
        for category in DEFAULT_CATEGORIES:  # as migration 0002 does
            db.add(
                Category(
                    id=category_id_for(category.category_id),
                    key=category.category_id,
                    name=category.name,
                    description=category.description,
                )
            )
        db.commit()
        seed_demo.seed(db, now)

        while listing_embeddings.refresh(db, embedder, now):
            pass
        listings = db.scalar(select(func.count()).select_from(ListingEmbedding))
        categories = db.scalar(select(func.count()).select_from(CategoryEmbedding))
        print(
            f"Model: {settings.gemini_embedding_model} ({embedder.dimensions} dimensions); "
            f"embedded {listings}/{len(seed_demo.LISTINGS)} listings and "
            f"{categories}/{len(DEFAULT_CATEGORIES)} categories"
        )
        if listings < len(seed_demo.LISTINGS) or categories < len(DEFAULT_CATEGORIES):
            print("The embedding service did not answer for every text; see the log above.")
            return 1

        names = {c.category_id: c.name for c in DEFAULT_CATEGORIES}
        keys = {str(category_id_for(c.category_id)): c.category_id for c in DEFAULT_CATEGORIES}
        matched = shown = 0
        worst = 1.0
        for person in seed_demo.USERS:
            if not person.interests:
                continue
            user = db.scalar(select(User).where(User.email == person.email))
            result = recommendations.recommend_for(db, user, now)
            top = result.items[:TOP]
            hits = sum(keys[str(item.category.id)] in person.interests for item in top)
            matched += hits
            shown += len(top)
            share = hits / len(top) if top else 0.0
            worst = min(worst, share)
            interests = ", ".join(names[key] for key in person.interests)
            print(f"\n{person.name} ({result.basis}; interests: {interests})")
            for rank, item in enumerate(top, 1):
                mark = "+" if keys[str(item.category.id)] in person.interests else "-"
                print(f"  {rank}. {mark} [{item.category.name}] {item.title}")
            print(f"  match in the first {TOP}: {share:.0%} ({hits}/{len(top)})")

    overall = matched / shown if shown else 0.0
    verdict = "PASS" if overall >= TARGET else "FAIL"
    print(
        f"\nFR-39.1 first {TOP} matching an interest: {overall:.1%} ({matched}/{shown}), "
        f"lowest user {worst:.0%} (target >= {TARGET:.0%}) {verdict}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
