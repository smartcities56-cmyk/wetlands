"""Publishes the bundled climate datasets into an empty database."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.dataset import Dataset, DatasetFormat, DatasetKind, DatasetStatus
from app.services.datasets.climate import CLIMATE_THEMES, validate_climate_dataset

logger = logging.getLogger(__name__)


def seed_climate_datasets(db: Session, seed_dir: Path | None = None) -> list[str]:
    """For each theme with no upload history, publishes <seed_dir>/<theme>.json.

    A theme an administrator has touched (even one they unpublished) is left
    alone. Returns the themes seeded.
    """
    folder = seed_dir or settings.CLIMATE_SEED_DIR
    if folder is None or not Path(folder).is_dir():
        return []
    seeded = []
    for theme, title in CLIMATE_THEMES.items():
        if db.scalar(select(Dataset.id).where(Dataset.theme == theme).limit(1)) is not None:
            continue
        path = Path(folder) / f"{theme}.json"
        if not path.is_file():
            continue
        raw = path.read_bytes()
        result = validate_climate_dataset(raw, theme)
        if not result.ok:
            logger.warning("Bundled %s is invalid; not seeded: %s", path, result.errors[:3])
            continue
        db.add(
            Dataset(
                id=uuid.uuid4(),
                name=f"{title}: {path.name}",
                description="Dataset bundled with the portal (loaded at first start).",
                kind=DatasetKind.CLIMATE_INDICATOR,
                theme=theme,
                format=DatasetFormat.JSON,
                status=DatasetStatus.PUBLISHED,
                original_filename=path.name,
                size_bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
                summary=result.summary,
                content=raw,
                published_at=datetime.now(UTC),
            )
        )
        seeded.append(theme)
    db.commit()
    if seeded:
        logger.info("Seeded climate datasets: %s", ", ".join(seeded))
    return seeded
