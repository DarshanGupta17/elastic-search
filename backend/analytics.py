from config import INDEX_NAME
from es_client import get_client, ping_es
from metrics import session_metrics


def _require_index():
    if not ping_es():
        return None, {"ok": False, "error": "Elasticsearch unavailable"}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return None, {"ok": False, "error": "Index does not exist"}
    return client, None


def categories() -> dict:
    client, err = _require_index()
    if err:
        return err
    body = {
        "size": 0,
        "aggs": {
            "categories": {"terms": {"field": "category", "size": 25}},
            "subcategories": {"terms": {"field": "subcategory", "size": 30}},
        },
    }
    r = client.search(index=INDEX_NAME, body=body)
    return {
        "ok": True,
        "categories": [
            {"key": b["key"], "count": b["doc_count"]}
            for b in r["aggregations"]["categories"]["buckets"]
        ],
        "subcategories": [
            {"key": b["key"], "count": b["doc_count"]}
            for b in r["aggregations"]["subcategories"]["buckets"]
        ],
    }


def brands() -> dict:
    client, err = _require_index()
    if err:
        return err
    body = {"size": 0, "aggs": {"brands": {"terms": {"field": "brand", "size": 25}}}}
    r = client.search(index=INDEX_NAME, body=body)
    return {
        "ok": True,
        "brands": [
            {"key": b["key"], "count": b["doc_count"]}
            for b in r["aggregations"]["brands"]["buckets"]
        ],
    }


def prices() -> dict:
    client, err = _require_index()
    if err:
        return err
    body = {
        "size": 0,
        "aggs": {
            "avg_price_by_category": {
                "terms": {"field": "category", "size": 25},
                "aggs": {"avg_price": {"avg": {"field": "price"}}},
            }
        },
    }
    r = client.search(index=INDEX_NAME, body=body)
    return {
        "ok": True,
        "avg_price_by_category": [
            {
                "category": b["key"],
                "avg_price": round(b["avg_price"]["value"] or 0, 2),
                "count": b["doc_count"],
            }
            for b in r["aggregations"]["avg_price_by_category"]["buckets"]
        ],
    }


def ratings() -> dict:
    client, err = _require_index()
    if err:
        return err
    body = {
        "size": 0,
        "aggs": {
            "rating_histogram": {
                "histogram": {"field": "rating", "interval": 1, "min_doc_count": 1}
            },
            "quantity_histogram": {
                "histogram": {"field": "quantity", "interval": 100, "min_doc_count": 1}
            },
        },
    }
    r = client.search(index=INDEX_NAME, body=body)
    return {
        "ok": True,
        "rating_distribution": [
            {"rating": b["key"], "count": b["doc_count"]}
            for b in r["aggregations"]["rating_histogram"]["buckets"]
        ],
        "quantity_distribution": [
            {"quantity": b["key"], "count": b["doc_count"]}
            for b in r["aggregations"]["quantity_histogram"]["buckets"][:30]
        ],
    }


def session_analytics() -> dict:
    return {
        "ok": True,
        "session_only": True,
        "indexing": session_metrics.indexing_stats(),
        "search": session_metrics.search_stats(),
    }