"""Published datasets are served from the database (no shared disk needed),
CSV uploads, and seeding of the bundled datasets."""

import json

from app.db.session import SessionLocal
from app.services.datasets.seed import seed_climate_datasets
from tests.test_admin import auth, climate_file, ready_admin, upload


def upload_csv(client, token, text: str, theme="heat-waves", **fields):
    return client.post(
        "/api/v1/admin/datasets/climate",
        data={"theme": theme, "publish": "true", **fields},
        files={"file": ("heat-waves.csv", text.encode("utf-8"), "text/csv")},
        headers=auth(token),
    )


def test_public_endpoint_serves_the_published_upload_at_once(client):
    assert client.get("/api/v1/climate/heat-waves").status_code == 404
    token = ready_admin(client)
    upload(client, token, climate_file(source="Version 1"))
    res = client.get("/api/v1/climate/heat-waves")
    assert res.status_code == 200
    assert res.json()["source"] == "Version 1"

    second = upload(client, token, climate_file(source="Version 2")).json()
    assert client.get("/api/v1/climate/heat-waves").json()["source"] == "Version 2"

    client.post(f"/api/v1/admin/datasets/{second['id']}/unpublish", headers=auth(token))
    assert client.get("/api/v1/climate/heat-waves").status_code == 404
    assert client.get("/api/v1/climate/not-a-theme").status_code == 404


def test_csv_upload_is_converted_and_published(client):
    token = ready_admin(client)
    csv_text = (
        "ramsar_site_id,site_name,state,year,hw_days (days/year),hw_events (events/year)\n"
        "2441,Lonar Lake,Maharashtra,2020,3,1\n"
        "2441,Lonar Lake,Maharashtra,2022,,0\n"
        "229,Chilika Lake,Odisha,2021,1.5,2\n"
    )
    res = upload_csv(client, token, csv_text, source="IMD gridded data", baseline="1991–2020")
    body = res.json()
    assert res.status_code == 201, res.text
    assert body["status"] == "PUBLISHED", body
    assert body["format"] == "CSV"

    data = client.get("/api/v1/climate/heat-waves").json()
    assert data["years"] == [2020, 2021, 2022]
    assert data["source"] == "IMD gridded data"
    days = next(m for m in data["metrics"] if m["key"] == "hw_days")
    assert days["unit"] == "days/year"
    assert days["values"] == {"229": [None, 1.5, None], "2441": [3, None, None]}


def test_csv_reuses_labels_and_source_of_the_published_dataset(client):
    token = ready_admin(client)
    upload(client, token, climate_file(source="Team outputs"))
    # Unit and label come from the published dataset; semicolons and decimal commas.
    res = upload_csv(client, token, "ramsar_site_id;year;hw_days\n2441;2024;2,5\n")
    body = res.json()
    assert body["status"] == "PUBLISHED", body
    data = client.get("/api/v1/climate/heat-waves").json()
    assert data["source"] == "Team outputs"
    assert data["metrics"][0]["label"] == "Heat-wave days"
    assert data["metrics"][0]["values"] == {"2441": [2.5]}


def test_csv_problems_are_listed(client):
    token = ready_admin(client)
    res = upload_csv(
        client,
        token,
        "ramsar_site_id,year,hw_days (days/year)\n9999,2020,1\n2441,20x0,1\n2441,2021,abc\n",
        source="S",
        baseline="B",
    )
    body = res.json()
    assert body["status"] == "FAILED"
    errors = " | ".join(body["validation_errors"])
    assert "not a year" in errors
    assert "not a number" in errors

    res = upload_csv(client, token, "ramsar_site_id,year,hw_days\n2441,2020,1\n")
    assert "add the unit" in res.json()["validation_errors"][0]
    assert client.get("/api/v1/climate/heat-waves").status_code == 404


def test_csv_without_source_for_a_new_theme_is_rejected(client):
    token = ready_admin(client)
    res = upload_csv(client, token, "ramsar_site_id,year,hw_days (days/year)\n2441,2020,1\n")
    errors = " | ".join(res.json()["validation_errors"])
    assert "data source" in errors and "baseline" in errors


def test_seed_publishes_bundled_files_once(client, tmp_path):
    (tmp_path / "heat-waves.json").write_bytes(climate_file(source="Bundled"))
    with SessionLocal() as db:
        assert seed_climate_datasets(db, tmp_path) == ["heat-waves"]
        assert seed_climate_datasets(db, tmp_path) == []
    assert client.get("/api/v1/climate/heat-waves").json()["source"] == "Bundled"

    # An administrator's unpublish is not undone by a restart.
    token = ready_admin(client)
    ds = client.get("/api/v1/admin/datasets", headers=auth(token)).json()[0]
    client.post(f"/api/v1/admin/datasets/{ds['id']}/unpublish", headers=auth(token))
    with SessionLocal() as db:
        assert seed_climate_datasets(db, tmp_path) == []
    assert client.get("/api/v1/climate/heat-waves").status_code == 404
    assert json.loads(climate_file())["theme"] == "heat-waves"


def test_startup_migration_brings_a_database_to_head(tmp_path, monkeypatch):
    """Deployments whose start command skips `alembic upgrade head` still get
    the current schema (content column, analysis_results)."""
    from sqlalchemy import create_engine, inspect

    from app.core.config import settings
    from app.main import _apply_migrations

    url = f"sqlite:///{(tmp_path / 'fresh.db').as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    _apply_migrations()
    _apply_migrations()  # idempotent
    db = inspect(create_engine(url))
    assert "analysis_results" in db.get_table_names()
    assert "content" in {c["name"] for c in db.get_columns("datasets")}
