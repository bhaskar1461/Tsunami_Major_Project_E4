"""Fetch authentic NOAA/NCEI Tsunami, USGS ComCat Earthquake (1900-2024), and Fraxen PB2002 datasets."""

from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
import requests

from src.tpi import mechanism_from_rake

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"

USGS_QUERY_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
NOAA_TSUNAMI_URL = "https://www.ngdc.noaa.gov/hazel/hazard-service/api/v1/tsunamis/events"
PB2002_STEPS_URL = "https://raw.githubusercontent.com/fraxen/tectonicplates/master/GeoJSON/PB2002_steps.json"
PB2002_BOUNDARIES_URL = "https://raw.githubusercontent.com/fraxen/tectonicplates/master/GeoJSON/PB2002_boundaries.json"


_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "SNIST-BatchE4-TsunamiResearch/1.0"})


def _get_json(url: str, params: dict[str, Any] | None = None, timeout: int = 12, retries: int = 2) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            resp = _SESSION.get(url, params=params, timeout=timeout)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
            time.sleep(0.6 * (attempt + 1))
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def fetch_pb2002(raw_dir: Path = RAW_DIR, force: bool = False) -> tuple[Path, Path]:
    """Download Fraxen PB2002 tectonic boundary steps (with STEPCLASS=SUB) and boundaries."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    steps_path = raw_dir / "PB2002_steps.json"
    bounds_path = raw_dir / "PB2002_boundaries.json"
    if force or not steps_path.exists():
        print("Downloading PB2002_steps.json from GitHub (fraxen/tectonicplates)...")
        data = _get_json(PB2002_STEPS_URL, timeout=60)
        steps_path.write_text(json.dumps(data), encoding="utf-8")
    if force or not bounds_path.exists():
        print("Downloading PB2002_boundaries.json from GitHub (fraxen/tectonicplates)...")
        data = _get_json(PB2002_BOUNDARIES_URL, timeout=60)
        bounds_path.write_text(json.dumps(data), encoding="utf-8")
    return steps_path, bounds_path


def fetch_noaa_tsunamis(raw_dir: Path = RAW_DIR, force: bool = False) -> Path:
    """Download NOAA/NCEI Global Historical Tsunami Database records (1900-2024)."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_path = raw_dir / "noaa_tsunamis_1900_2024.json"
    if not force and out_path.exists():
        return out_path

    all_items: list[dict[str, Any]] = []
    page = 1
    items_per_page = 200
    while True:
        print(f"Fetching NOAA NCEI tsunami events page {page}...")
        payload = _get_json(
            NOAA_TSUNAMI_URL,
            params={"minYear": 1900, "maxYear": 2024, "page": page, "itemsPerPage": items_per_page},
            timeout=60,
        )
        items = payload.get("items", [])
        all_items.extend(items)
        total_pages = int(payload.get("totalPages", 1))
        if page >= total_pages or not items:
            break
        page += 1

    out_path.write_text(json.dumps({"count": len(all_items), "items": all_items}, indent=2), encoding="utf-8")
    print(f"Saved {len(all_items)} NOAA tsunami records -> {out_path}")
    return out_path


def fetch_usgs_earthquakes(raw_dir: Path = RAW_DIR, force: bool = False) -> Path:
    """Download all USGS ANSS ComCat earthquakes M >= 6.5 from 1900-01-01 to 2024-12-31."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    out_path = raw_dir / "usgs_earthquakes_1900_2024_m65.json"
    if not force and out_path.exists():
        return out_path

    windows = [
        ("1900-01-01", "1969-12-31T23:59:59"),
        ("1970-01-01", "1989-12-31T23:59:59"),
        ("1990-01-01", "2004-12-31T23:59:59"),
        ("2005-01-01", "2014-12-31T23:59:59"),
        ("2015-01-01", "2024-12-31T23:59:59"),
    ]
    seen: dict[str, dict[str, Any]] = {}
    for start, end in windows:
        print(f"Fetching USGS ComCat M>=6.5 window {start} to {end}...")
        payload = _get_json(
            USGS_QUERY_URL,
            params={
                "format": "geojson",
                "starttime": start,
                "endtime": end,
                "minmagnitude": 6.5,
                "orderby": "time-asc",
                "limit": 20000,
            },
            timeout=90,
        )
        for feat in payload.get("features", []):
            seen[feat["id"]] = feat

    features = list(seen.values())
    out_path.write_text(json.dumps({"count": len(features), "features": features}), encoding="utf-8")
    print(f"Saved {len(features)} unique USGS ComCat events -> {out_path}")
    return out_path


def _extract_rake_from_detail(detail_url: str) -> tuple[str, float | None]:
    """Fetch USGS event detail JSON and extract focal-mechanism / moment-tensor rake angle."""
    try:
        data = _get_json(detail_url, timeout=8, retries=1)
        products = data.get("properties", {}).get("products", {})
        for ptype in ("moment-tensor", "focal-mechanism"):
            plist = products.get(ptype) or []
            for prod in plist:
                props = prod.get("properties", {})
                for key in ("nodal-plane-1-rake", "nodal-plane-2-rake"):
                    val = props.get(key)
                    if val is not None and str(val).strip() != "":
                        try:
                            rake = float(val)
                            return mechanism_from_rake(rake), rake
                        except ValueError:
                            pass
        return "unknown", None
    except Exception:
        return "unknown", None


def enrich_usgs_mechanisms(
    usgs_path: Path,
    raw_dir: Path = RAW_DIR,
    max_workers: int = 8,
) -> Path:
    """
    Fetch real focal-mechanism / moment-tensor rake classifications from USGS detail products
    for all events that report focal-mechanism or moment-tensor availability in `properties.types`.
    Incremental JSON cache makes re-runs instantaneous.
    """
    cache_path = raw_dir / "usgs_mechanisms_cache.json"
    cache: dict[str, dict[str, Any]] = {}
    if cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))

    usgs_data = json.loads(usgs_path.read_text(encoding="utf-8"))
    features = usgs_data.get("features", [])

    pending: list[tuple[str, str]] = []
    for feat in features:
        eid = feat["id"]
        if eid in cache:
            continue
        props = feat.get("properties", {})
        types_str = props.get("types") or ""
        detail_url = props.get("detail")
        if detail_url and ("moment-tensor" in types_str or "focal-mechanism" in types_str):
            pending.append((eid, detail_url))
        else:
            cache[eid] = {"mechanism": "unknown", "rake": None}

    if pending:
        print(f"Enriching focal mechanisms for {len(pending)} USGS events ({len(cache)} already cached)...", flush=True)
        completed = 0
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = {pool.submit(_extract_rake_from_detail, url): eid for eid, url in pending}
            for fut in as_completed(futs):
                eid = futs[fut]
                mech, rake = fut.result()
                cache[eid] = {"mechanism": mech, "rake": rake}
                completed += 1
                if completed % 100 == 0:
                    cache_path.write_text(json.dumps(cache), encoding="utf-8")
                    print(f"  enriched {completed}/{len(pending)} events...", flush=True)

    cache_path.write_text(json.dumps(cache), encoding="utf-8")
    print(f"Mechanism cache complete ({len(cache)} total entries) -> {cache_path}", flush=True)
    return cache_path


def fetch_all(force: bool = False) -> dict[str, Path]:
    steps_path, bounds_path = fetch_pb2002(force=force)
    noaa_path = fetch_noaa_tsunamis(force=force)
    usgs_path = fetch_usgs_earthquakes(force=force)
    mech_path = enrich_usgs_mechanisms(usgs_path)
    return {
        "pb2002_steps": steps_path,
        "pb2002_boundaries": bounds_path,
        "noaa": noaa_path,
        "usgs": usgs_path,
        "mechanisms": mech_path,
    }


if __name__ == "__main__":
    paths = fetch_all(force=False)
    for k, v in paths.items():
        print(f"{k}: {v}")
