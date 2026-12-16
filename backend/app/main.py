"""GetIn API giriş noktası: `uvicorn app.main:app`."""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import reject_nul_in_parameters
from app.api.routers import (
    auth,
    board,
    categories,
    clubs,
    health,
    listings,
    moderation,
    notifications,
    participation,
    ratings,
    recommendations,
    student_verification,
    universities,
    users,
)
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.services.jobs import background_jobs

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    settings = get_settings()
    # Yol ve sorgu parametrelerinde NUL yasağı (#109): uygulamaya eklenen bağımlılık tüm
    # rotalarda, rotanın kendi bağımlılıklarından önce çalışır; gövdeler CamelModel'de (#88).
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=background_jobs,
        dependencies=[Depends(reject_nul_in_parameters)],
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)

    app.include_router(health.router)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(users.router, prefix=API_PREFIX)
    app.include_router(categories.router, prefix=API_PREFIX)
    app.include_router(listings.router, prefix=API_PREFIX)
    app.include_router(participation.router, prefix=API_PREFIX)
    app.include_router(ratings.router, prefix=API_PREFIX)
    app.include_router(recommendations.router, prefix=API_PREFIX)
    app.include_router(notifications.router, prefix=API_PREFIX)
    app.include_router(board.router, prefix=API_PREFIX)
    app.include_router(clubs.router, prefix=API_PREFIX)
    app.include_router(moderation.reports_router, prefix=API_PREFIX)
    app.include_router(moderation.router, prefix=API_PREFIX)
    app.include_router(student_verification.router, prefix=API_PREFIX)
    app.include_router(universities.router, prefix=API_PREFIX)
    app.include_router(universities.moderation_router, prefix=API_PREFIX)
    return app


app = create_app()
