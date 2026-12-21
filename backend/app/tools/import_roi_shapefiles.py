"""Import the team-supplied ROI shapefiles as their own analysis source (imported_roi).

    python -m app.tools.import_roi_shapefiles [--src "data/Ramsar Wetland Shapefiles"]

Input (--src): every wetland file supplied by the project team, one per site: zipped
shapefiles (2026-09-30) and GeoJSON files (dates in SUPPLIED_DATES). A file whose geometry
is identical to one already imported for the same site is recorded, not imported twice.
Output (IMPORTED_ROI_DIR): <ramsar id>.geojson per site and manifest.json recording,
for each file, its source, SHA-256, origin and how it was matched to a Ramsar site.

These are not GEE ROIs: nothing establishes that they were exported from the GEE
application, even where an archive is named after a GEE asset. Origins:
- rsis_feature: the layer carries RSIS attributes and matches the RSIS geometry;
- rsis_feature_repaired_by_supplier: as above, but the supplier's copy is valid where
  the published RSIS geometry is invalid (repaired before supply, not by this tool);
- supplied_shapefile: attributes Name/serial_num only; the archive is named after a
  GEE asset, and the site is identified through that asset's gee-roi-manifest mapping;
- supplied_geojson: as supplied_shapefile, for a supplied GeoJSON file.

Geometry is written as supplied (no simplification, buffering or dissolving), except
for the sites in TEAM_REPAIRS, whose self-intersections are fixed with shapely make_valid
on the project team's instruction; the manifest records the error and the area before and
after. Sites in TEAM_CONFIRMED had an uncertain mapping that the project team confirmed.
Every supplied layer is WGS84 longitude/latitude; anything else is reprojected to
EPSG:4326. Validation happens when the service reads the file, not here.
"""

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from typing import Any

import pyogrio
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.validation import explain_validity, make_valid

from app.core.config import BACKEND_DIR, settings
from app.services.wetlands import boundaries as b
from app.services.wetlands.roi import load_manifest

DEFAULT_SRC = BACKEND_DIR / "data" / "Ramsar Wetland Shapefiles"
SUPPLIED = "2026-09-30"
# Files supplied after the shapefile batch: file name -> date supplied.
SUPPLIED_DATES = {
    "Vembanad_Lake.geojson": "2026-10-13",
    "Kazhuveli_Bird_Sanctuary.geojson": "2026-10-13",
}
# Uncertain site mappings confirmed as correct by the project team.
TEAM_CONFIRMED = {230, 1207, 1208, 1209, 1210, 2078}
CONFIRMED_ON = "2026-10-14"
# Sites whose supplied geometry is invalid and which the project team asked to be used
# anyway: repaired here with make_valid (Kazhuveli: one self-intersection, ~3 m2).
TEAM_REPAIRS = {2548}

# Archive names that differ from the GEE asset name they refer to.
ARCHIVE_ALIASES = {"Pong_Dam_Lake_Wildlife_Sanctuary_(2)": "Pong_Dam_Lake_Wildlife_Sanctuary"}
# Supplied layers with neither RSIS attributes nor a GEE manifest entry.
NAME_MATCHES = {
    "chandertal": (
        1569,
        "manual_confirmed",
        "Archive and layer name 'chandertal'; Chandertal Wetland is the only Ramsar site of "
        "that name, and the polygon lies 950 m from its RSIS site point (127 ha vs RSIS 49 ha).",
    ),
}


def _plain(value: Any) -> Any:
    if hasattr(value, "item"):  # numpy scalar
        value = value.item()
    return None if value != value else value  # NaN -> null


def _read(archive: Path) -> tuple[str, list[dict[str, Any]]]:
    layers = [n for n in zipfile.ZipFile(archive).namelist() if n.lower().endswith(".shp")]
    if len(layers) != 1:
        raise ValueError(f"{archive.name}: expected one .shp, found {len(layers)}.")
    frame = pyogrio.read_dataframe(f"/vsizip/{archive.as_posix()}/{layers[0]}")
    if frame.crs is not None and frame.crs.to_epsg() != 4326:
        frame = frame.to_crs(4326)
    features = [
        {
            "type": "Feature",
            "properties": {k: _plain(v) for k, v in row.items() if k != "geometry"},
            "geometry": mapping(row.geometry),
        }
        for _, row in frame.iterrows()
    ]
    return layers[0], features


def _read_geojson(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    crs_name = ((data.get("crs") or {}).get("properties") or {}).get("name")
    if crs_name is not None and crs_name not in b._EPSG_4326_NAMES:
        raise ValueError(f"{path.name}: CRS {crs_name!r} is not EPSG:4326/CRS84.")
    return [
        {"type": "Feature", "properties": f.get("properties") or {}, "geometry": f["geometry"]}
        for f in data["features"]
    ]


def _vs_rsis(features: list[dict[str, Any]], rsis: list[dict[str, Any]]) -> dict[str, Any]:
    """Measurements only; buffer(0) is used for the overlap arithmetic, never stored."""
    supplied_parts = [shape(f["geometry"]) for f in features]
    published_parts = [shape(f["geometry"]) for f in rsis]
    supplied, published = b.assemble_parts(supplied_parts), b.assemble_parts(published_parts)
    a, p = supplied.buffer(0), published.buffer(0)
    return {
        # Per-part validity, the rule the analysis services apply (validate_parts).
        "rsis_valid": all(part.is_valid for part in published_parts),
        "supplied_valid": all(part.is_valid for part in supplied_parts),
        "area_ratio": round(b.geodesic_area_ha(a) / b.geodesic_area_ha(p), 6),
        "symmetric_difference_fraction": round(a.symmetric_difference(p).area / p.area, 6),
        "hausdorff_deg": round(a.hausdorff_distance(p), 6),
        "vertices": {
            "supplied": sum(len(s.exterior.coords) for s in _polygons(supplied)),
            "rsis": sum(len(s.exterior.coords) for s in _polygons(published)),
        },
    }


def _polygons(geometry: MultiPolygon | Polygon) -> list[Polygon]:
    return list(geometry.geoms) if isinstance(geometry, MultiPolygon) else [geometry]


def classify(
    asset: str, features: list[dict[str, Any]], rsis: b.RsisSource, kind: str = "shapefile"
) -> dict[str, Any]:
    props = features[0]["properties"]
    by_v_idris = {
        f["properties"].get("v_idris"): site_id
        for site_id, fs in rsis.features_by_site.items()
        for f in fs
    }
    site_id = props.get("ramsarid") or by_v_idris.get(props.get("v_idris"))
    if site_id is not None:
        site_id = int(site_id)
        comparison = _vs_rsis(features, rsis.features_by_site[site_id])
        repaired = not comparison["rsis_valid"] and comparison["supplied_valid"]
        ids = sorted(f["properties"].get("v_idris") for f in features)
        return {
            "ramsarSiteId": site_id,
            "origin": "rsis_feature_repaired_by_supplier" if repaired else "rsis_feature",
            "originEvidence": (
                f"Layer carries RSIS v_idris {ids}"
                + (f" and ramsarid {site_id}" if props.get("ramsarid") else "")
                + "; geometry compared with the published RSIS feature in vs_rsis."
                + (
                    " The published RSIS geometry is invalid and this copy is valid: it was "
                    "repaired before supply (not by this application)."
                    if repaired
                    else ""
                )
            ),
            "mapping": "exact",
            "mappingEvidence": "RSIS identifier on the supplied features.",
            "vsRsis": comparison,
        }
    gee = {e.gee_asset_name: e for e in load_manifest().values()}.get(asset)
    if gee is not None:
        return {
            "ramsarSiteId": gee.ramsar_site_id,
            "origin": f"supplied_{kind}",
            "originEvidence": (
                f"Attributes {sorted(props)} only (no Ramsar or RSIS identifier). The "
                f"{'archive' if kind == 'shapefile' else 'file'} is named after GEE asset "
                f"{gee.gee_asset_id}, but GEE origin of the geometry is not established."
            ),
            "mapping": gee.mapping,
            "mappingEvidence": (
                f"{'Archive' if kind == 'shapefile' else 'File'} name equals GEE asset "
                f"'{asset}'; that asset's mapping: "
                f"{gee.mapping_evidence}"
            ),
        }
    if asset in NAME_MATCHES:
        site_id, mapping_status, evidence = NAME_MATCHES[asset]
        return {
            "ramsarSiteId": site_id,
            "origin": "supplied_shapefile",
            "originEvidence": f"Attributes {sorted(props)} only; not a GEE application asset.",
            "mapping": mapping_status,
            "mappingEvidence": evidence,
        }
    raise ValueError(f"{asset}: cannot identify the Ramsar site.")


def _repair(features: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    before = [shape(f["geometry"]) for f in features]
    repaired = []
    for feature, geometry in zip(features, before, strict=True):
        valid = make_valid(geometry)
        parts = [
            g for g in getattr(valid, "geoms", [valid]) if isinstance(g, Polygon | MultiPolygon)
        ]
        repaired.append({**feature, "geometry": mapping(b.assemble_parts(parts))})
    after = [shape(f["geometry"]) for f in repaired]
    return repaired, {
        "method": "shapely.validation.make_valid (polygonal parts kept)",
        "approved": f"project team, {CONFIRMED_ON}",
        "errorsBefore": [explain_validity(g) for g in before if not g.is_valid],
        "areaHaBefore": round(b.geodesic_area_ha(b.assemble_parts(before)), 4),
        "areaHaAfter": round(b.geodesic_area_ha(b.assemble_parts(after)), 4),
    }


def _geometry_key(features: list[dict[str, Any]]) -> str:
    return b.geometry_sha256(b.assemble_parts([shape(f["geometry"]) for f in features]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    args = parser.parse_args(argv)

    raw_dir = Path(settings.BOUNDARIES_DIR) / "raw" / "rsis"
    rsis = b.load_rsis_raw(sorted(raw_dir.glob("*.geojson"))[-1])
    out_dir = Path(settings.IMPORTED_ROI_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    files = [p for p in args.src.iterdir() if p.suffix.lower() in (".zip", ".geojson")]
    entries: list[dict[str, Any]] = []
    imported: dict[int, tuple[dict[str, Any], str]] = {}
    for archive in sorted(files, key=lambda p: (p.suffix.lower() != ".zip", p.name.lower())):
        supplied = SUPPLIED_DATES.get(archive.name, SUPPLIED)
        asset = ARCHIVE_ALIASES.get(archive.stem, archive.stem)
        layer: str | None
        if archive.suffix.lower() == ".zip":
            layer, features = _read(archive)
            entry = classify(asset, features, rsis)
        else:
            layer, features = None, _read_geojson(archive)
            entry = classify(asset, features, rsis, "geojson")
        site_id = entry["ramsarSiteId"]
        key = _geometry_key(features)
        if site_id in imported:
            first, first_key = imported[site_id]
            if key != first_key:
                raise ValueError(f"{archive.name}: a different geometry for site {site_id}.")
            first.setdefault("alsoSuppliedAs", []).append(
                {"file": archive.name, "supplied": supplied, "identicalGeometry": True}
            )
            print(f"{archive.name}: same geometry as {first['sourceArchive']}, not re-imported")
            continue
        if site_id in TEAM_CONFIRMED and entry["mapping"] == "manual_uncertain":
            entry["mapping"] = "manual_confirmed"
            entry["mappingEvidence"] += (
                f" Confirmed as the correct polygon for this site by the project team "
                f"({CONFIRMED_ON})."
            )
        if site_id in TEAM_REPAIRS:
            features, entry["repair"] = _repair(features)
            entry["origin"] += "_repaired_here"
        target = out_dir / f"{entry['ramsarSiteId']}.geojson"
        body = json.dumps(
            {
                "type": "FeatureCollection",
                "name": archive.stem,
                "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
                "features": features,
            },
            ensure_ascii=False,
        )
        target.write_text(body, encoding="utf-8")
        record = {
            "ramsarSiteId": entry.pop("ramsarSiteId"),
            "file": target.name,
            "fileSha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
            "sourceArchive": archive.name,
            "sourceArchiveSha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "sourceLayer": layer,
            "supplied": supplied,
            "featureCount": len(features),
            **entry,
        }
        entries.append(record)
        imported[site_id] = (record, key)
        print(f"{archive.name} -> {target.name} ({entry['origin']}, mapping {entry['mapping']})")
    entries.sort(key=lambda e: e["ramsarSiteId"])
    manifest = {
        "description": (
            f"ROI polygons supplied by the project team in '{args.src.name}': zipped "
            f"shapefiles ({SUPPLIED}) and GeoJSON files ({', '.join(sorted(SUPPLIED_DATES))}). "
            "Source 'imported_roi': not GEE ROIs and not official Ramsar boundaries. Generated "
            "by app.tools.import_roi_shapefiles; geometry is as supplied except where an entry "
            "records a 'repair'."
        ),
        "supplied": SUPPLIED,
        "imports": entries,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
