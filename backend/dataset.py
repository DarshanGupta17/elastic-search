import json
import os
from pathlib import Path

import ijson

from config import DATA_PATH, UPLOAD_PATH

REQUIRED_FIELDS = ("id", "name")
_facet_cache: dict | None = None
_stats_cache: dict | None = None
FACET_SCAN_MAX_BYTES = 50 * 1024 * 1024


def active_data_path() -> str:
    if os.path.isfile(UPLOAD_PATH):
        return UPLOAD_PATH
    return DATA_PATH


def scan_dataset_once(path: str | None = None) -> dict:
    path = path or active_data_path()
    if not os.path.isfile(path):
        return {
            "total": 0,
            "valid": 0,
            "errors": ["Dataset file not found"],
            "categories": [],
            "brands": [],
            "subcategories": [],
        }
    total = 0
    valid = 0
    errors: list[str] = []
    seen_ids: set[int] = set()
    categories: set[str] = set()
    brands: set[str] = set()
    subcategories: set[str] = set()
    try:
        with open(path, "rb") as f:
            for item in ijson.items(f, "item"):
                total += 1
                ok, err = validate_product(item)
                if not ok:
                    if len(errors) < 20:
                        errors.append(f"Record {total}: {err}")
                    continue
                pid = int(item["id"])
                if pid in seen_ids:
                    if len(errors) < 20:
                        errors.append(f"Duplicate id {pid} at record {total}")
                    continue
                seen_ids.add(pid)
                valid += 1
                if isinstance(item, dict):
                    for key, bucket in (
                        ("category", categories),
                        ("brand", brands),
                        ("subcategory", subcategories),
                    ):
                        raw = item.get(key)
                        if raw is not None:
                            text = str(raw).strip()
                            if text:
                                bucket.add(text)
    except ijson.JSONError as e:
        errors.append(f"Invalid JSON: {e}")
    except Exception as e:
        errors.append(str(e))
    sort = lambda arr: sorted(arr, key=lambda s: s.lower())
    return {
        "total": total,
        "valid": valid,
        "errors": errors,
        "categories": sort(categories),
        "brands": sort(brands),
        "subcategories": sort(subcategories),
    }


def _cache_key(path: str) -> float | None:
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def get_or_scan_dataset_stats(path: str | None = None) -> dict:
    global _stats_cache
    path = path or active_data_path()
    mtime = _cache_key(path)
    if _stats_cache and _stats_cache.get("path") == path and _stats_cache.get("mtime") == mtime:
        return _stats_cache["stats"]
    stats = scan_dataset_once(path)
    _stats_cache = {"path": path, "mtime": mtime, "stats": stats}
    facets = {
        "categories": stats["categories"],
        "brands": stats["brands"],
        "subcategories": stats["subcategories"],
    }
    cache_facets(facets)
    return stats


def count_products(path: str | None = None) -> tuple[int, int, list[str]]:
    stats = get_or_scan_dataset_stats(path)
    return stats["total"], stats["valid"], stats["errors"]


def validate_product(item: dict) -> tuple[bool, str]:
    if not isinstance(item, dict):
        return False, "Not an object"
    for field in REQUIRED_FIELDS:
        if field not in item or item[field] is None:
            return False, f"Missing {field}"
    try:
        int(item["id"])
    except (TypeError, ValueError):
        return False, "Invalid id"
    return True, ""


def normalize_product(item: dict) -> dict | None:
    ok, _ = validate_product(item)
    if not ok:
        return None
    doc = {
        "id": int(item.get("id")),
        "name": str(item.get("name", "")),
        "description": str(item.get("description", "")),
        "category": str(item.get("category", "")),
        "subcategory": str(item.get("subcategory", "")),
        "brand": str(item.get("brand", "")),
        "price": float(item.get("price") or 0),
        "rating": float(item.get("rating") or 0),
        "quantity": int(item.get("quantity") or 0),
        "product_url": str(item.get("product_url", "")),
        "currency": str(item.get("currency", "")),
    }
    return doc


def distinct_field_values(field: str) -> list[str]:
    path = active_data_path()
    if not os.path.isfile(path):
        return []
    seen: set[str] = set()
    try:
        with open(path, "rb") as f:
            for item in ijson.items(f, "item"):
                if not isinstance(item, dict):
                    continue
                raw = item.get(field)
                if raw is None:
                    continue
                text = str(raw).strip()
                if text:
                    seen.add(text)
    except Exception:
        return []
    return sorted(seen, key=lambda s: s.lower())


def cache_facets(facets: dict) -> None:
    global _facet_cache
    _facet_cache = {
        "categories": facets.get("categories", []),
        "brands": facets.get("brands", []),
        "subcategories": facets.get("subcategories", []),
        "from_indexing_scan": True,
    }


def invalidate_facet_cache() -> None:
    global _facet_cache, _stats_cache
    _facet_cache = None
    _stats_cache = None


def dataset_facets() -> dict:
    if _facet_cache:
        return dict(_facet_cache)
    path = active_data_path()
    if not os.path.isfile(path):
        return {"categories": [], "brands": [], "subcategories": []}
    size = os.path.getsize(path)
    if size > FACET_SCAN_MAX_BYTES:
        return {
            "categories": [],
            "brands": [],
            "subcategories": [],
            "pending_indexing_scan": True,
            "message": "Start indexing once to load category and brand lists from the dataset.",
        }
    facets = {
        "categories": distinct_field_values("category"),
        "brands": distinct_field_values("brand"),
        "subcategories": distinct_field_values("subcategory"),
    }
    cache_facets(facets)
    return facets


def dataset_info() -> dict:
    path = active_data_path()
    exists = os.path.isfile(path)
    size = os.path.getsize(path) if exists else 0
    total, valid, errors = (0, 0, [])
    pending_scan = False
    if exists:
        mtime = _cache_key(path)
        if _stats_cache and _stats_cache.get("path") == path and _stats_cache.get("mtime") == mtime:
            stats = _stats_cache["stats"]
            total, valid, errors = stats["total"], stats["valid"], stats.get("errors", [])
        elif size <= FACET_SCAN_MAX_BYTES:
            stats = get_or_scan_dataset_stats(path)
            total, valid, errors = stats["total"], stats["valid"], stats["errors"]
        else:
            pending_scan = True
    return {
        "path": path,
        "exists": exists,
        "size_bytes": size,
        "total_records": total,
        "valid_unique_records": valid,
        "validation_errors_sample": errors,
        "stats_from_cache": bool(total or valid),
        "pending_scan": pending_scan,
    }


def iter_products(path: str | None = None, skip: int = 0):
    path = path or active_data_path()
    seen_ids: set[int] = set()
    index = 0
    with open(path, "rb") as f:
        for item in ijson.items(f, "item"):
            index += 1
            if index <= skip:
                continue
            doc = normalize_product(item)
            if doc is None:
                yield None, index
                continue
            pid = doc["id"]
            if pid in seen_ids:
                yield None, index
                continue
            seen_ids.add(pid)
            yield doc, index


def save_upload(content: bytes) -> dict:
    Path(UPLOAD_PATH).parent.mkdir(parents=True, exist_ok=True)
    try:
        data = json.loads(content)
        if not isinstance(data, list):
            return {"ok": False, "error": "JSON root must be an array"}
    except json.JSONDecodeError as e:
        return {"ok": False, "error": f"Invalid JSON: {e}"}
    with open(UPLOAD_PATH, "wb") as f:
        f.write(content)
    invalidate_facet_cache()
    total, valid, errors = count_products(UPLOAD_PATH)
    return {
        "ok": True,
        "path": UPLOAD_PATH,
        "total_records": total,
        "valid_unique_records": valid,
        "validation_errors_sample": errors,
    }