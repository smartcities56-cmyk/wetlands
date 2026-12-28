from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.api.deps import DbSession
from app.api.routes.admin import dataset_content
from app.models.dataset import Dataset, DatasetStatus
from app.services.datasets.climate import CLIMATE_THEMES

router = APIRouter(prefix="/climate", tags=["climate"])


@router.get("/{theme}")
def get_published_climate_dataset(theme: str, db: DbSession) -> Response:
    """The published dataset for a climate theme, as the portal displays it.

    404 when the theme is unknown or has no published dataset (the theme page
    then shows its "dataset not loaded" state).
    """
    if theme not in CLIMATE_THEMES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown theme.")
    dataset = db.scalar(
        select(Dataset).where(Dataset.theme == theme, Dataset.status == DatasetStatus.PUBLISHED)
    )
    raw = dataset_content(dataset) if dataset else None
    if raw is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="No dataset is published for this theme."
        )
    return Response(content=raw, media_type="application/json")
