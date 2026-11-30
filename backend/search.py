from config import INDEX_NAME
from es_client import get_client, ping_es
from metrics import session_metrics


def _ci_term(field: str, value: str) -> dict:
    v = (value or "").strip()
    if not v:
        return {}
    return {"term": {field: {"value": v, "case_insensitive": True}}}


def _text_clause(q: str, mode: str) -> dict:
    if mode == "exact":
        return {"term": {"name.keyword": {"value": q, "case_insensitive": True}}}
    if mode == "fuzzy":
        return {
            "bool": {
                "should": [
                    {
                        "multi_match": {
                            "query": q,
                            "fields": ["name", "description", "brand"],
                            "fuzziness": "AUTO",
                            "operator": "or",
                        }
                    },
                    {
                        "wildcard": {
                            "category": {"value": f"*{q}*", "case_insensitive": True}
                        }
                    },
                    {
                        "wildcard": {
                            "brand": {"value": f"*{q}*", "case_insensitive": True}
                        }
                    },
                ],
                "minimum_should_match": 1,
            }
        }
    if mode == "prefix":
        return {
            "bool": {
                "should": [
                    {
                        "multi_match": {
                            "query": q,
                            "fields": ["name", "description", "brand", "category"],
                            "type": "phrase_prefix",
                        }
                    },
                    {
                        "wildcard": {
                            "category": {"value": f"*{q}*", "case_insensitive": True}
                        }
                    },
                ],
                "minimum_should_match": 1,
            }
        }
    return {
        "bool": {
            "should": [
                {
                    "multi_match": {
                        "query": q,
                        "fields": ["name^3", "description", "brand^2", "category"],
                        "type": "best_fields",
                        "fuzziness": "AUTO",
                        "operator": "or",
                        "minimum_should_match": "1",
                    }
                },
                {
                    "wildcard": {
                        "category": {"value": f"*{q}*", "case_insensitive": True}
                    }
                },
                {
                    "wildcard": {
                        "brand": {"value": f"*{q}*", "case_insensitive": True}
                    }
                },
            ],
            "minimum_should_match": 1,
        }
    }


def build_query(body: dict) -> tuple[dict, dict, str]:
    q = (body.get("q") or "").strip()
    mode = body.get("mode", "multi_match")
    page = max(int(body.get("page", 1)), 1)
    size = min(max(int(body.get("size", 20)), 1), 100)
    from_ = (page - 1) * size

    filters = []
    must = []

    category = body.get("category")
    brand = body.get("brand")
    price_min = body.get("price_min")
    price_max = body.get("price_max")
    rating_min = body.get("rating_min")
    subcategory = body.get("subcategory")

    if category:
        clause = _ci_term("category", category)
        if clause:
            filters.append(clause)
    if subcategory:
        clause = _ci_term("subcategory", subcategory)
        if clause:
            filters.append(clause)
    if brand:
        clause = _ci_term("brand", brand)
        if clause:
            filters.append(clause)
    if price_min is not None or price_max is not None:
        rng = {}
        if price_min is not None:
            rng["gte"] = float(price_min)
        if price_max is not None:
            rng["lte"] = float(price_max)
        filters.append({"range": {"price": rng}})
    if rating_min is not None:
        filters.append({"range": {"rating": {"gte": float(rating_min)}}})

    if q:
        must.append(_text_clause(q, mode))

    if not must and not filters:
        query = {"match_all": {}}
    elif not must:
        query = {"bool": {"filter": filters}}
    else:
        query = {"bool": {"must": must, "filter": filters}}

    sort = body.get("sort")
    sort_clause = []
    if sort == "price_asc":
        sort_clause = [{"price": "asc"}]
    elif sort == "price_desc":
        sort_clause = [{"price": "desc"}]
    elif sort == "rating_desc":
        sort_clause = [{"rating": "desc"}]
    elif q and not sort:
        sort_clause = ["_score", {"rating": "desc"}]

    es_body = {
        "from": from_,
        "size": size,
        "query": query,
        "track_total_hits": True,
    }
    if sort_clause:
        es_body["sort"] = sort_clause

    profile = bool(body.get("profile", False))
    params = {}
    if profile:
        es_body["profile"] = True

    explanation = _explain_query(body, mode, q)
    return es_body, params, explanation


def _explain_query(body: dict, mode: str, q: str) -> str:
    parts = []
    if q:
        if mode == "fuzzy":
            parts.append(f"This query uses fuzzy multi_match on name, description, and brand for \"{q}\".")
        elif mode == "prefix":
            parts.append(f"This query uses phrase_prefix matching on name and description for \"{q}\".")
        elif mode == "exact":
            parts.append(f"This query exact-matches the keyword subfield of name for \"{q}\".")
        else:
            parts.append(
                f"This query searches \"{q}\" across name (boosted), description, brand, and category using relevance scoring."
            )
    else:
        parts.append("This query returns all documents with optional filters applied.")
    if body.get("category"):
        parts.append(f"Filtered to category \"{body['category']}\" (case-insensitive term filter).")
    if body.get("brand"):
        parts.append(f"Filtered to brand \"{body['brand']}\" (case-insensitive term filter).")
    if body.get("price_max") is not None:
        parts.append(f"Price capped at {body['price_max']}.")
    return " ".join(parts)


def execute_search(body: dict) -> dict:
    if not ping_es():
        return {"ok": False, "error": "Elasticsearch unavailable"}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return {"ok": False, "error": "Index does not exist"}

    es_body, params, explanation = build_query(body)
    endpoint = f"/{INDEX_NAME}/_search"

    try:
        response = client.search(index=INDEX_NAME, body=es_body, **params)
    except Exception as e:
        return {"ok": False, "error": str(e), "query": es_body, "endpoint": endpoint}

    hits = response.get("hits", {})
    total = hits.get("total", {})
    total_val = total.get("value", 0) if isinstance(total, dict) else total
    took = response.get("took", 0)
    shards = response.get("_shards", {})

    session_metrics.record_search(took, total_val)

    items = []
    for hit in hits.get("hits", []):
        src = hit.get("_source", {})
        items.append({
            "id": src.get("id"),
            "name": src.get("name"),
            "brand": src.get("brand"),
            "category": src.get("category"),
            "subcategory": src.get("subcategory"),
            "price": src.get("price"),
            "rating": src.get("rating"),
            "quantity": src.get("quantity"),
            "currency": src.get("currency"),
            "score": hit.get("_score"),
            "index": hit.get("_index"),
            "document_id": hit.get("_id"),
        })

    return {
        "ok": True,
        "results": items,
        "total": total_val,
        "took_ms": took,
        "page": int(body.get("page", 1)),
        "size": int(body.get("size", 20)),
        "shards": shards,
        "index": INDEX_NAME,
        "query": es_body,
        "endpoint": endpoint,
        "parameters": params,
        "explanation": explanation,
        "profile": response.get("profile"),
    }


def analyze_text(text: str, field: str = "name") -> dict:
    if not ping_es():
        return {"ok": False, "error": "Elasticsearch unavailable"}
    client = get_client()
    try:
        if client.indices.exists(index=INDEX_NAME):
            result = client.indices.analyze(index=INDEX_NAME, field=field, text=text)
        else:
            result = client.indices.analyze(body={"analyzer": "standard", "text": text})
    except Exception:
        result = client.indices.analyze(body={"analyzer": "standard", "text": text})
    tokens = [t.get("token") for t in result.get("tokens", [])]
    return {"ok": True, "text": text, "tokens": tokens, "raw": result}


SAMPLE_DOCS = [
    {"id": 1, "name": "Prestige Ceramic Pan"},
    {"id": 2, "name": "Prestige Steel Pan"},
    {"id": 3, "name": "Samsung Mobile Phone"},
]


def educational_inverted_index(phrase: str) -> dict:
    analyze = analyze_text(phrase, "name")
    tokens = analyze.get("tokens", []) if analyze.get("ok") else phrase.lower().split()
    inverted: dict[str, list[int]] = {}
    for doc in SAMPLE_DOCS:
        adoc = analyze_text(doc["name"], "name")
        doc_tokens = adoc.get("tokens", []) if adoc.get("ok") else doc["name"].lower().split()
        for t in doc_tokens:
            bucket = inverted.setdefault(t, [])
            if doc["id"] not in bucket:
                bucket.append(doc["id"])
    matching_ids: list[int] = []
    if tokens:
        acc = None
        for t in tokens:
            docs = set(inverted.get(t, []))
            acc = docs if acc is None else acc & docs
        matching_ids = sorted(acc or [])
    return {
        "label": "Educational sample visualization (3 demo documents). Uses Elasticsearch _analyze for tokens; term→doc map is illustrative.",
        "sample_documents": SAMPLE_DOCS,
        "phrase": phrase,
        "tokens": tokens,
        "inverted_index": inverted,
        "matching_document_ids": matching_ids,
        "analyze_api": True,
    }