import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select

from app.api.deps import AdminDep, DbSession
from app.core.config import settings
from app.models.dataset import Dataset, DatasetFormat, DatasetKind, DatasetStatus
from app.models.user import User
from app.schemas.dataset import ClimateThemeStatus, DatasetRead
from app.services.datasets.climate import (
    CLIMATE_THEMES,
    csv_to_climate_json,
    merge_climate_datasets,
    publish_climate_file,
    unpublish_climate_file,
    validate_climate_dataset,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["admin"])

_CHUNK = 1024 * 1024


def _read_limited(upload: UploadFile) -> bytes:
    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    data = bytearray()
    while chunk := upload.file.read(_CHUNK):
        data.extend(chunk)
        if len(data) > limit:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"The file is larger than {settings.MAX_UPLOAD_MB} MB.",
            )
    return bytes(data)


def _storage_path(key: str) -> Path:
    return Path(settings.DATA_STORAGE_DIR) / key


def _to_read(dataset: Dataset, usernames: dict[uuid.UUID, str]) -> DatasetRead:
    out = DatasetRead.model_validate(dataset)
    out.uploaded_by_username = usernames.get(dataset.uploaded_by) if dataset.uploaded_by else None
    return out


def _usernames(db: DbSession) -> dict[uuid.UUID, str]:
    return dict(db.execute(select(User.id, User.username)).tuples().all())


def _get_dataset(db: DbSession, dataset_id: uuid.UUID) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    return dataset


def dataset_content(dataset: Dataset) -> bytes | None:
    """The served JSON: from the database, or the stored file for older rows."""
    if dataset.content is not None:
        return dataset.content
    path = _storage_path(dataset.storage_key or "")
    return path.read_bytes() if dataset.storage_key and path.is_file() else None


def _write_published_file(raw: bytes, theme: str) -> None:
    # Local / Docker deployments also get the file on disk; the portal itself
    # reads GET /climate/{theme}, so a read-only or ephemeral disk is fine.
    try:
        publish_climate_file(raw, theme)
    except OSError:
        logger.warning("Could not write the published %s file to disk.", theme, exc_info=True)


def _publish(db: DbSession, dataset: Dataset) -> None:
    raw = dataset_content(dataset)
    if raw is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The file for this version is no longer stored; upload it again.",
        )
    if dataset.content is None:
        dataset.content = raw
    _write_published_file(raw, dataset.theme or "")
    current = db.scalars(
        select(Dataset).where(
            Dataset.theme == dataset.theme,
            Dataset.status == DatasetStatus.PUBLISHED,
            Dataset.id != dataset.id,
        )
    ).all()
    for previous in current:
        previous.status = DatasetStatus.SUPERSEDED
    dataset.status = DatasetStatus.PUBLISHED
    dataset.published_at = datetime.now(UTC)


@router.get("/datasets", response_model=list[DatasetRead])
def list_datasets(db: DbSession, _: AdminDep) -> list[DatasetRead]:
    datasets = db.scalars(select(Dataset).order_by(Dataset.created_at.desc())).all()
    names = _usernames(db)
    return [_to_read(d, names) for d in datasets]


@router.get("/climate-themes", response_model=list[ClimateThemeStatus])
def climate_theme_status(db: DbSession, _: AdminDep) -> list[ClimateThemeStatus]:
    names = _usernames(db)
    out = []
    for key, title in CLIMATE_THEMES.items():
        published = db.scalar(
            select(Dataset).where(Dataset.theme == key, Dataset.status == DatasetStatus.PUBLISHED)
        )
        out.append(
            ClimateThemeStatus(
                theme=key, title=title, published=_to_read(published, names) if published else None
            )
        )
    return out


def _published_json(db: DbSession, theme: str) -> dict | None:
    current = db.scalar(
        select(Dataset).where(Dataset.theme == theme, Dataset.status == DatasetStatus.PUBLISHED)
    )
    raw = dataset_content(current) if current else None
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


@router.post("/datasets/climate", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
def upload_climate_dataset(
    db: DbSession,
    user: AdminDep,
    theme: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    publish: Annotated[bool, Form()] = True,
    description: Annotated[str | None, Form(max_length=2000)] = None,
    source: Annotated[str | None, Form(max_length=1000)] = None,
    baseline: Annotated[str | None, Form(max_length=500)] = None,
    method: Annotated[str | None, Form(max_length=4000)] = None,
    mode: Annotated[Literal["add", "replace"], Form()] = "replace",
) -> DatasetRead:
    """Validates a climate indicator file (.json or .csv), stores it, and (by
    default) publishes it. The portal shows a published file at once.

    mode "replace": the file is the whole dataset. mode "add": the file's
    values are added to the published dataset (e.g. a file with only 2026),
    new years appended and matching site-years updated; the result is stored
    as a new version, so it can be rolled back like any other.

    Invalid files are recorded with status FAILED and their validation errors,
    so the upload history is a complete audit trail.
    """
    if theme not in CLIMATE_THEMES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unknown theme."
        )
    filename = Path(file.filename or "upload.json").name
    suffix = Path(filename).suffix.lower()
    if suffix not in (".json", ".csv"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Upload a .csv or .json file.",
        )

    raw = _read_limited(file)
    previous = _published_json(db, theme)
    if suffix == ".csv":
        converted = csv_to_climate_json(
            raw,
            theme,
            previous=previous,
            source=source,
            baseline=baseline,
            method=method,
        )
        content, errors, summary = converted.content, converted.errors, None
        if content is not None:
            checked = validate_climate_dataset(content, theme)
            errors, summary = checked.errors, checked.summary
        fmt = DatasetFormat.CSV
    else:
        result = validate_climate_dataset(raw, theme)
        content, errors, summary = raw, result.errors, result.summary
        fmt = DatasetFormat.JSON
    ok = not errors

    added = mode == "add" and ok and previous is not None and content is not None
    if added and previous is not None and content is not None:
        new = json.loads(content)
        merged = merge_climate_datasets(previous, new)
        content = json.dumps(merged, ensure_ascii=False).encode("utf-8")
        checked = validate_climate_dataset(content, theme)
        errors, summary, ok = checked.errors, checked.summary, checked.ok
        if summary is not None:
            summary["mode"] = "add"
            summary["addedYears"] = sorted(set(new["years"]) - set(previous["years"]))
            summary["updatedYears"] = sorted(set(new["years"]) & set(previous["years"]))

    dataset = Dataset(
        id=uuid.uuid4(),
        name=f"{CLIMATE_THEMES[theme]}: {filename}"
        + (" (added to published data)" if added else ""),
        description=(description or "").strip() or None,
        kind=DatasetKind.CLIMATE_INDICATOR,
        theme=theme,
        format=fmt,
        status=DatasetStatus.VALIDATED if ok else DatasetStatus.FAILED,
        original_filename=filename,
        size_bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        validation_errors=None if ok else errors,
        summary=summary,
        content=content if ok else None,
        uploaded_by=user.id,
    )
    # The original upload is also kept on disk where the disk persists.
    dataset.storage_key = f"datasets/{dataset.id}{suffix}"
    try:
        path = _storage_path(dataset.storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    except OSError:
        logger.warning("Could not keep the uploaded file on disk.", exc_info=True)

    db.add(dataset)
    if ok and publish:
        _publish(db, dataset)
    db.commit()
    db.refresh(dataset)
    return _to_read(dataset, _usernames(db))


@router.post("/datasets/{dataset_id}/publish", response_model=DatasetRead)
def publish_dataset(dataset_id: uuid.UUID, db: DbSession, _: AdminDep) -> DatasetRead:
    """Publishes a valid upload; also used to roll back to an earlier version."""
    dataset = _get_dataset(db, dataset_id)
    if dataset.status == DatasetStatus.FAILED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A file that failed validation cannot be published.",
        )
    _publish(db, dataset)
    db.commit()
    db.refresh(dataset)
    return _to_read(dataset, _usernames(db))


@router.post("/datasets/{dataset_id}/unpublish", response_model=DatasetRead)
def unpublish_dataset(dataset_id: uuid.UUID, db: DbSession, _: AdminDep) -> DatasetRead:
    """Withdraws the published file; the theme page returns to "not loaded"."""
    dataset = _get_dataset(db, dataset_id)
    if dataset.status != DatasetStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This version is not published."
        )
    try:
        unpublish_climate_file(dataset.theme or "")
    except OSError:
        logger.warning("Could not remove the published file from disk.", exc_info=True)
    dataset.status = DatasetStatus.VALIDATED
    dataset.published_at = None
    db.commit()
    db.refresh(dataset)
    return _to_read(dataset, _usernames(db))
