import asyncio

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import analytics
import cluster
import dataset
import indexing
import search
from config import DEFAULT_BATCH_SIZE, DEFAULT_REPLICAS, DEFAULT_REFRESH_INTERVAL, DEFAULT_SHARDS, INDEX_NAME
from es_client import es_connection_info, ping_es

app = FastAPI(title="Elasticsearch Visualizer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class IndexCreateBody(BaseModel):
    shards: int = DEFAULT_SHARDS
    replicas: int = DEFAULT_REPLICAS
    refresh_interval: str = DEFAULT_REFRESH_INTERVAL


class IndexStartBody(BaseModel):
    batch_size: int = DEFAULT_BATCH_SIZE
    shards: int = DEFAULT_SHARDS
    replicas: int = DEFAULT_REPLICAS
    refresh_interval: str = DEFAULT_REFRESH_INTERVAL
    fresh: bool = True


class IndexSettingsBody(BaseModel):
    replicas: int | None = None
    refresh_interval: str | None = None


class SearchBody(BaseModel):
    q: str | None = None
    mode: str = "multi_match"
    page: int = 1
    size: int = 20
    category: str | None = None
    subcategory: str | None = None
    brand: str | None = None
    price_min: float | None = None
    price_max: float | None = None
    rating_min: float | None = None
    sort: str | None = None
    profile: bool = False


class AnalyzeBody(BaseModel):
    text: str
    field: str = "name"
    educational: bool = True


@app.get("/api/health")
def health():
    info = es_connection_info()
    return {
        "api": "ok",
        "elasticsearch": info,
        "index_name": INDEX_NAME,
    }


@app.get("/api/dataset/info")
def dataset_info():
    return dataset.dataset_info()


@app.get("/api/dataset/facets")
def dataset_facets():
    return dataset.dataset_facets()


@app.post("/api/dataset/warm")
async def dataset_warm():
    path = dataset.active_data_path()
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, dataset.get_or_scan_dataset_stats, path)
    return {"ok": True, "facets": dataset.dataset_facets()}


@app.post("/api/dataset/upload")
async def dataset_upload(file: UploadFile = File(...)):
    content = await file.read()
    return dataset.save_upload(content)


@app.post("/api/index/create")
def index_create(body: IndexCreateBody):
    return indexing.create_index(body.shards, body.replicas, body.refresh_interval)


@app.post("/api/index/start")
async def index_start(body: IndexStartBody):
    import os
    from dataset import active_data_path

    if not os.path.isfile(active_data_path()):
        return {"ok": False, "error": "products.json not found"}
    return await indexing.start_indexing(
        body.batch_size,
        body.shards,
        body.replicas,
        body.refresh_interval,
        fresh=body.fresh,
    )


@app.post("/api/index/pause")
async def index_pause():
    return await indexing.pause_indexing()


@app.post("/api/index/resume")
async def index_resume(body: IndexStartBody):
    return await indexing.resume_indexing(
        body.batch_size,
        body.shards,
        body.replicas,
        body.refresh_interval,
    )


@app.post("/api/index/reset")
def index_reset():
    return indexing.reset_index()


@app.put("/api/index/settings")
def index_settings_update(body: IndexSettingsBody):
    results = {}
    if body.replicas is not None:
        results["replicas"] = indexing.update_replicas(body.replicas)
    if body.refresh_interval is not None:
        results["refresh_interval"] = indexing.update_refresh_interval(body.refresh_interval)
    return results


@app.get("/api/index/progress")
def index_progress():
    return indexing.get_progress()


@app.post("/api/search")
def search_products(body: SearchBody):
    return search.execute_search(body.model_dump())


@app.post("/api/analyze")
def analyze(body: AnalyzeBody):
    analyzed = search.analyze_text(body.text, body.field)
    if body.educational:
        inv = search.educational_inverted_index(body.text)
        return {"ok": True, "analyze": analyzed, "educational": inv}
    return analyzed


@app.get("/api/shards")
def shards():
    return cluster.shards_info()


@app.get("/api/search-shards")
def search_shards(id: str, routing: str | None = None):
    return cluster.search_shards_for_doc(id, routing)


@app.get("/api/analytics/categories")
def analytics_categories():
    return analytics.categories()


@app.get("/api/analytics/brands")
def analytics_brands():
    return analytics.brands()


@app.get("/api/analytics/prices")
def analytics_prices():
    return analytics.prices()


@app.get("/api/analytics/ratings")
def analytics_ratings():
    return analytics.ratings()


@app.get("/api/analytics/session")
def analytics_session():
    return analytics.session_analytics()


@app.get("/api/cluster/health")
def cluster_health():
    return cluster.cluster_health()


@app.get("/api/cluster/stats")
def cluster_stats():
    return cluster.cluster_stats()


@app.get("/api/index/stats")
def index_stats():
    return cluster.index_stats()


@app.get("/api/index/settings")
def index_settings():
    return cluster.index_settings()


@app.get("/api/index/mapping")
def index_mapping():
    return cluster.index_mapping()


@app.websocket("/ws/indexing")
async def ws_indexing(websocket: WebSocket):
    await websocket.accept()
    indexing.register_ws(websocket)
    try:
        await websocket.send_json(indexing.get_progress())
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        indexing.unregister_ws(websocket)