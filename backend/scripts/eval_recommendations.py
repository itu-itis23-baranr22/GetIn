"""AI evaluation of the recommendations (#35, #53; FR-39.1), outside pytest.

Writes the demo data of seed_demo.py into an in-memory SQLite database, computes the real Gemini
embeddings with the same step as the background job (services/listing_embeddings.refresh) and
asks services/recommendations.recommend_for for each user with interests, as
GET /recommendations does. Prints the first 5 recommendations of each user and:

- FR-39.1 (seed users, as in #90): share of the first 5 in one of the user's interest categories
  (precision@5 over all seed users; target at least 70%);
- for the seed users and for one evaluation user per category (interest in that category only,
  no history; not in seed_demo, so no extra embeddings): precision@5, precision@1, R-precision@5
  (hits divided by min(5, joinable listings in the user's interests), the best a ranking can
  reach) and interest coverage (interest categories present in the first 5).

With --runs N the embeddings are computed N times. Needs GEMINI_API_KEY (environment or .env, as
for the app; or --env-file PATH); without it the script explains this and exits with code 2. The
key is never printed. Only listing and category texts are sent. --mock uses a stand-in embedder
(one dimension per category name in the text), which checks the script itself.

Usage, from the repo root:
    python backend/scripts/eval_recommendations.py [--runs 2] [--output FILE] [--mock]
        [--max-requests N]
"""

import argparse
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR.parent))
sys.path.insert(0, str(SCRIPTS_DIR))

import ai_eval_common as common  # noqa: E402
import seed_demo  # noqa: E402
from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401  (registers every table)
from app.core import clock  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.models.category import Category, category_id_for  # noqa: E402
from app.models.embedding import EMBEDDING_DIMENSIONS, CategoryEmbedding, ListingEmbedding  # noqa: E402
from app.models.listing import Listing  # noqa: E402
from app.models.user import ExperienceLevel, User, UserInterest  # noqa: E402
from app.recommendations import DEFAULT_CATEGORIES  # noqa: E402
from app.recommendations.embeddings import GeminiEmbedder  # noqa: E402
from app.recommendations.vectors import normalize  # noqa: E402
from app.services import listing_embeddings, participation_service, recommendations  # noqa: E402

TOP = 5
TARGET = 0.70


class KeywordEmbedder:
    """--mock: one dimension per category whose name is in the text (no network, no key)."""

    model = "mock-embedder"
    dimensions = EMBEDDING_DIMENSIONS

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * self.dimensions
            vector[-1] = 0.1  # never a zero vector
            for index, category in enumerate(DEFAULT_CATEGORIES):
                if category.name.lower() in text.lower():
                    vector[index] = 1.0
            vectors.append(normalize(vector))
        return vectors


def evaluation_users() -> list[seed_demo.SeedUser]:
    """One user per category that has demo listings, interested in that category only, with no
    joined activity. Categories without a demo listing (those of migration 0017, #56) have
    nothing to recommend, so a user for them would measure nothing."""
    with_listings = {item.category for item in seed_demo.LISTINGS}
    return [
        seed_demo.SeedUser(
            email=f"eval-{c.category_id}@example.com",
            name=f"Eval {c.name}",
            interests=(c.category_id,),
        )
        for c in DEFAULT_CATEGORIES
        if c.category_id in with_listings
    ]


def add_users(db: Session, people: Sequence[seed_demo.SeedUser], now: datetime) -> None:
    for person in people:
        user_id = seed_demo.seed_id(person.email)
        db.add(
            User(
                id=user_id,
                email=person.email,
                password_hash="not-used",
                display_name=person.name,
                created_at=now,
            )
        )
        db.flush()
        for key in person.interests:
            db.add(
                UserInterest(
                    user_id=user_id,
                    category_id=category_id_for(key),
                    experience_level=ExperienceLevel.BEGINNER,
                )
            )
    db.commit()


def joinable_in_interests(db: Session, user: User, interests: Sequence[str], now: datetime) -> int:
    """Listings the user could be recommended in one of their interest categories."""
    conditions = participation_service.joinable_conditions(
        user, now, participation_service.member_club_ids(db, user.id)
    )
    return db.scalar(
        select(func.count())
        .select_from(Listing)
        .where(*conditions, Listing.category_id.in_([category_id_for(k) for k in interests]))
    )


def score_user(db: Session, person: seed_demo.SeedUser, model: str, now: datetime) -> dict:
    keys = {str(category_id_for(c.category_id)): c.category_id for c in DEFAULT_CATEGORIES}
    user = db.scalar(select(User).where(User.email == person.email))
    result = recommendations.recommend_for(db, user, now, model=model)
    top = result.items[:TOP]
    top_keys = [keys[str(item.category.id)] for item in top]
    hits = sum(key in person.interests for key in top_keys)
    ceiling = min(TOP, joinable_in_interests(db, user, person.interests, now))
    return {
        "user": person.email,
        "basis": result.basis,
        "interests": list(person.interests),
        "top": [
            {"title": item.title, "category": key} for item, key in zip(top, top_keys, strict=True)
        ],
        "hits": hits,
        "shown": len(top),
        "precision_at_5": common.ratio(hits, len(top)),
        "precision_at_1": float(bool(top_keys) and top_keys[0] in person.interests),
        "ceiling": ceiling,
        "r_precision_at_5": common.ratio(hits, ceiling),
        "coverage": common.ratio(len(set(top_keys) & set(person.interests)), len(person.interests)),
    }


def summarize(users: list[dict]) -> dict:
    hits = sum(u["hits"] for u in users)
    shown = sum(u["shown"] for u in users)

    def mean(name: str) -> float | None:
        values = [u[name] for u in users if u[name] is not None]
        return sum(values) / len(values) if values else None

    return {
        "users": len(users),
        "precision_at_5": common.ratio(hits, shown),
        "hits": hits,
        "shown": shown,
        "precision_at_1": mean("precision_at_1"),
        "r_precision_at_5": mean("r_precision_at_5"),
        "coverage": mean("coverage"),
        "lowest_precision_at_5": min((u["precision_at_5"] or 0.0) for u in users)
        if users
        else None,
    }


def run_once(embedder, now: datetime) -> dict:
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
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
        add_users(db, evaluation_users(), now)

        while listing_embeddings.refresh(db, embedder, now):
            pass
        listings = db.scalar(select(func.count()).select_from(ListingEmbedding))
        categories = db.scalar(select(func.count()).select_from(CategoryEmbedding))
        complete = listings == len(seed_demo.LISTINGS) and categories == len(DEFAULT_CATEGORIES)
        seed_users = [
            score_user(db, person, embedder.model, now)
            for person in seed_demo.USERS
            if person.interests
        ]
        eval_users = [score_user(db, person, embedder.model, now) for person in evaluation_users()]
    engine.dispose()
    return {
        "embedded_listings": listings,
        "embedded_categories": categories,
        "complete": complete,
        "seed_users": seed_users,
        "evaluation_users": eval_users,
        "seed_summary": summarize(seed_users),
        "evaluation_summary": summarize(eval_users),
    }


def print_run(title: str, run: dict) -> None:
    print(f"\n== {title}")
    print(
        f"Embedded {run['embedded_listings']}/{len(seed_demo.LISTINGS)} listings and "
        f"{run['embedded_categories']}/{len(DEFAULT_CATEGORIES)} categories"
    )
    names = {c.category_id: c.name for c in DEFAULT_CATEGORIES}
    for user in run["seed_users"]:
        interests = ", ".join(names[key] for key in user["interests"])
        print(f"\n{user['user']} ({user['basis']}; interests: {interests})")
        for rank, item in enumerate(user["top"], 1):
            mark = "+" if item["category"] in user["interests"] else "-"
            print(f"  {rank}. {mark} [{names[item['category']]}] {item['title']}")
        print(
            f"  match in the first {TOP}: {common.percent(user['precision_at_5'])} "
            f"({user['hits']}/{user['shown']})"
        )
    seed = run["seed_summary"]
    verdict = "PASS" if (seed["precision_at_5"] or 0) >= TARGET else "FAIL"
    print(
        f"\nFR-39.1 first {TOP} matching an interest (seed users): "
        f"{common.percent(seed['precision_at_5'])} ({seed['hits']}/{seed['shown']}), lowest user "
        f"{common.percent(seed['lowest_precision_at_5'])} (target >= {TARGET:.0%}) {verdict}"
    )
    for label, summary in (("seed users", seed), ("evaluation users", run["evaluation_summary"])):
        print(
            f"  {label} ({summary['users']}): precision@5 "
            f"{common.percent(summary['precision_at_5'])}, "
            f"precision@1 {common.percent(summary['precision_at_1'])}, R-precision@5 "
            f"{common.percent(summary['r_precision_at_5'])}, interest coverage "
            f"{common.percent(summary['coverage'])}"
        )
    print("  evaluation users (hits / reachable):")
    for user in run["evaluation_users"]:
        print(
            f"    {names[user['interests'][0]]:<22} {user['hits']}/{user['ceiling']}"
            f"  top-1 {'+' if user['precision_at_1'] else '-'}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--runs", type=int, default=1, help="times the embeddings are computed")
    parser.add_argument("--output", type=Path, help="write the results as JSON")
    parser.add_argument("--env-file", type=Path, help="read the settings from this .env")
    parser.add_argument("--mock", action="store_true", help="no AI service: keyword embedder")
    common.add_max_requests_argument(parser)
    args = parser.parse_args(argv)

    usage = common.Usage()
    if args.mock:
        embedder = KeywordEmbedder()
    else:
        settings = common.load_settings(args.env_file)
        if not settings.gemini_api_key:
            print(
                "GEMINI_API_KEY is not set (environment or .env), so the evaluation needs the real "
                "embedding service and cannot run. Set the key (or use --env-file) and run again."
            )
            return 2
        embedder = GeminiEmbedder(
            model=settings.gemini_embedding_model,
            dimensions=settings.embedding_dimensions,
            timeout_seconds=settings.embedding_timeout_seconds,
            client=common.CountingClient(
                common.gemini_client(settings.gemini_api_key, settings.embedding_timeout_seconds),
                usage,
                max_requests=args.max_requests,
            ),
        )
    print(f"Model: {embedder.model} ({embedder.dimensions} dimensions)")

    now = clock.now()
    runs = []
    for number in range(1, args.runs + 1):
        run = run_once(embedder, now)
        runs.append(run)
        print_run(f"Run {number}/{args.runs}", run)
        if not run["complete"]:
            print("The embedding service did not answer for every text; see the log above.")
            return 1

    summary = {}
    for group in ("seed_summary", "evaluation_summary"):
        for name in ("precision_at_5", "precision_at_1", "r_precision_at_5", "coverage"):
            mean, sd = common.mean_and_sd([run[group][name] for run in runs])
            summary[f"{group}.{name}"] = {"mean": mean, "sd": sd}
    if args.runs > 1:
        print(f"\n== Over {args.runs} runs (mean ± sample standard deviation)")
        for name, values in summary.items():
            print(f"  {name}: {common.percent(values['mean'])} ± {100 * values['sd']:.1f} points")
    print(
        f"\nGemini requests: {usage.requests} ({usage.failed_requests} failed), "
        f"{usage.embedded_texts} texts, {usage.embedded_characters} characters"
    )

    if args.output:
        common.write_json(
            args.output,
            {
                "evaluated_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "model": embedder.model,
                "dimensions": embedder.dimensions,
                "usage": usage.as_dict(),
                "runs": runs,
                "summary": summary,
            },
        )
        print(f"Results written to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
