from elasticsearch import Elasticsearch
from elasticsearch.exceptions import ConnectionError as ESConnectionError

from config import ELASTICSEARCH_URL

_client: Elasticsearch | None = None


def get_client() -> Elasticsearch:
    global _client
    if _client is None:
        _client = Elasticsearch(
            ELASTICSEARCH_URL,
            request_timeout=120,
            max_retries=3,
            retry_on_timeout=True,
        )
    return _client


def ping_es() -> bool:
    try:
        get_client().cluster.health(request_timeout=5)
        return True
    except Exception:
        return False


def es_connection_info() -> dict:
    try:
        client = get_client()
        health = client.cluster.health(request_timeout=10)
        info = client.info(request_timeout=10)
        return {
            "connected": True,
            "cluster_name": info.get("cluster_name"),
            "version": info.get("version", {}).get("number"),
            "health": health.get("status"),
            "number_of_nodes": health.get("number_of_nodes"),
            "number_of_data_nodes": health.get("number_of_data_nodes"),
        }
    except ESConnectionError as e:
        return {"connected": False, "error": str(e)}
    except Exception as e:
        return {"connected": False, "error": str(e)}