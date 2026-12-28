import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Table, inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.api.router import api_router
from app.core.config import BACKEND_DIR, settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import AnalysisResult, Dataset, User
from app.services.datasets.seed import seed_climate_datasets
from app.services.users import seed_initial_admin

logger = logging.getLogger(__name__)


def _apply_migrations() -> None:
    """Brings the database schema up to date (alembic upgrade head)."""
    from alembic.config import Config

    from alembic import command

    # No ini file: alembic then leaves the server's logging configuration alone.
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(config, "head")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    if settings.AUTO_MIGRATE and engine.dialect.name != "sqlite":
        try:
            _apply_migrations()
        except Exception:  # noqa: BLE001 - report, then serve what still works
            logger.exception("Database migration failed (run `alembic upgrade head`).")
    if engine.dialect.name == "sqlite":
        # Local development without PostgreSQL: create the account and dataset
        # tables directly (PostGIS-backed tables are not used on SQLite).
        Base.metadata.create_all(
            engine,
            tables=[
                cast(Table, User.__table__),
                cast(Table, Dataset.__table__),
                cast(Table, AnalysisResult.__table__),
            ],
        )
        # dev.db files created before the content column existed.
        columns = {c["name"] for c in inspect(engine).get_columns("datasets")}
        if "content" not in columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE datasets ADD COLUMN content BLOB"))
    try:
        with SessionLocal() as db:
            seed_initial_admin(db)
    except SQLAlchemyError:
        logger.exception("Could not seed the initial administrator (run `alembic upgrade head`).")
    try:
        with SessionLocal() as db:
            seed_climate_datasets(db)
    except (SQLAlchemyError, OSError):
        logger.exception("Could not seed the bundled climate datasets.")
    yield


# Debug mode returns tracebacks for unhandled errors; never in production.
app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG and settings.APP_ENV != "production",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
