from config import INDEX_NAME
from es_client import get_client, ping_es


def cluster_health() -> dict:
    if not ping_es():
        return {"connected": False}
    client = get_client()
    h = client.cluster.health()
    return {
        "connected": True,
        "cluster_name": h.get("cluster_name"),
        "status": h.get("status"),
        "number_of_nodes": h.get("number_of_nodes"),
        "number_of_data_nodes": h.get("number_of_data_nodes"),
        "active_primary_shards": h.get("active_primary_shards"),
        "active_shards": h.get("active_shards"),
        "relocating_shards": h.get("relocating_shards"),
        "initializing_shards": h.get("initializing_shards"),
        "unassigned_shards": h.get("unassigned_shards"),
        "delayed_unassigned_shards": h.get("delayed_unassigned_shards"),
        "index": INDEX_NAME,
    }


def cluster_stats() -> dict:
    if not ping_es():
        return {"connected": False}
    client = get_client()
    stats = client.cluster.stats()
    nodes = client.nodes.stats(metric="jvm,process,os")
    jvm_heap = None
    for node in nodes.get("nodes", {}).values():
        jvm = node.get("jvm", {}).get("mem", {})
        jvm_heap = {
            "heap_used_percent": jvm.get("heap_used_percent"),
            "heap_used_bytes": jvm.get("heap_used_in_bytes"),
            "heap_max_bytes": jvm.get("heap_max_in_bytes"),
        }
        break
    return {
        "connected": True,
        "indices_count": stats.get("indices", {}).get("count"),
        "docs_count": stats.get("indices", {}).get("docs", {}).get("count"),
        "store_size_bytes": stats.get("indices", {}).get("store", {}).get("size_in_bytes"),
        "jvm_heap": jvm_heap,
    }


def index_stats() -> dict:
    if not ping_es():
        return {"connected": False, "exists": False}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return {"connected": True, "exists": False, "index": INDEX_NAME}
    stats = client.indices.stats(index=INDEX_NAME)
    idx = stats.get("indices", {}).get(INDEX_NAME, {})
    total = idx.get("total", {})
    docs = total.get("docs", {})
    store = total.get("store", {})
    return {
        "connected": True,
        "exists": True,
        "index": INDEX_NAME,
        "doc_count": docs.get("count", 0),
        "deleted_count": docs.get("deleted", 0),
        "store_size_bytes": store.get("size_in_bytes", 0),
    }


def index_settings() -> dict:
    if not ping_es():
        return {"connected": False}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return {"connected": True, "exists": False}
    s = client.indices.get_settings(index=INDEX_NAME)
    settings = s.get(INDEX_NAME, {}).get("settings", {}).get("index", {})
    return {
        "connected": True,
        "exists": True,
        "number_of_shards": settings.get("number_of_shards"),
        "number_of_replicas": settings.get("number_of_replicas"),
        "refresh_interval": settings.get("refresh_interval"),
    }


def index_mapping() -> dict:
    if not ping_es():
        return {"connected": False}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return {"connected": True, "exists": False}
    m = client.indices.get_mapping(index=INDEX_NAME)
    return {
        "connected": True,
        "exists": True,
        "mapping": m.get(INDEX_NAME, {}).get("mappings", {}),
    }


def shards_info() -> dict:
    if not ping_es():
        return {"connected": False}
    client = get_client()
    shards = []
    try:
        if client.indices.exists(index=INDEX_NAME):
            rows = client.cat.shards(index=INDEX_NAME, format="json", h="index,shard,prirep,state,docs,store,ip,node")
            for row in rows:
                shards.append({
                    "index": row.get("index"),
                    "shard": row.get("shard"),
                    "type": row.get("prirep"),
                    "state": row.get("state"),
                    "docs": row.get("docs"),
                    "store": row.get("store"),
                    "node": row.get("node"),
                })
    except Exception as e:
        return {"connected": True, "shards": [], "error": str(e)}
    return {"connected": True, "index": INDEX_NAME, "shards": shards}


def search_shards_for_doc(doc_id: str, routing: str | None = None) -> dict:
    if not ping_es():
        return {"connected": False}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return {"connected": True, "exists": False}
    params = {}
    if routing:
        params["routing"] = routing
    try:
        result = client.transport.perform_request(
            "GET",
            f"/{INDEX_NAME}/_search_shards",
            params={**params, "preference": f"_shards:0"},
        )
    except Exception:
        try:
            result = client.search_shards(index=INDEX_NAME, routing=routing)
        except Exception as e:
            return {"connected": True, "error": str(e), "estimated": True}
    settings = client.indices.get_settings(index=INDEX_NAME)
    num_shards = int(
        settings.get(INDEX_NAME, {})
        .get("settings", {})
        .get("index", {})
        .get("number_of_shards", "1")
    )
    estimated_shard = _routing_shard(doc_id, num_shards)
    shards_meta = []
    if isinstance(result, dict):
        for shard_group in result.get("shards", []):
            for s in shard_group:
                shards_meta.append({
                    "shard": s.get("shard", {}).get("id") if isinstance(s.get("shard"), dict) else s.get("shard"),
                    "node": s.get("node_id") or s.get("node"),
                })
    return {
        "connected": True,
        "document_id": doc_id,
        "routing": routing,
        "search_shards_response": result if isinstance(result, dict) else None,
        "estimated_primary_shard": estimated_shard,
        "estimation_note": "Estimated via routing hash when exact shard is not returned in search hits.",
        "num_primary_shards": num_shards,
    }


def _routing_shard(doc_id: str, num_shards: int) -> int:
    if num_shards <= 0:
        return 0
    h = 0
    for ch in doc_id:
        h = (31 * h + ord(ch)) & 0xFFFFFFFF
    if h > 0x7FFFFFFF:
        h -= 0x100000000
    return abs(h) % num_shards