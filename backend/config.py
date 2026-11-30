import os

INDEX_NAME = "products"
ELASTICSEARCH_URL = os.getenv("ELASTICSEARCH_URL", "http://localhost:9200")
DATA_PATH = os.getenv("DATA_PATH", "/data/products.json")
UPLOAD_PATH = os.getenv("UPLOAD_PATH", "/data/products.json")
DEFAULT_BATCH_SIZE = int(os.getenv("DEFAULT_BATCH_SIZE", "1000"))
DEFAULT_SHARDS = int(os.getenv("DEFAULT_SHARDS", "3"))
DEFAULT_REPLICAS = int(os.getenv("DEFAULT_REPLICAS", "0"))
DEFAULT_REFRESH_INTERVAL = os.getenv("DEFAULT_REFRESH_INTERVAL", "1s")
BULK_REFRESH_INTERVAL = "-1"

INDEX_MAPPING = {
    "properties": {
        "id": {"type": "long"},
        "name": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
        "description": {"type": "text"},
        "category": {"type": "keyword"},
        "subcategory": {"type": "keyword"},
        "brand": {"type": "keyword"},
        "price": {"type": "double"},
        "rating": {"type": "float"},
        "quantity": {"type": "integer"},
        "product_url": {"type": "keyword"},
        "currency": {"type": "keyword"},
    }
}