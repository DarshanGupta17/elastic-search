import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from elasticsearch import helpers

from config import (
    BULK_REFRESH_INTERVAL,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_REPLICAS,
    DEFAULT_SHARDS,
    INDEX_MAPPING,
    INDEX_NAME,
)
from dataset import active_data_path, get_or_scan_dataset_stats, iter_products
from es_client import get_client, ping_es
from metrics import session_metrics

ProgressCallback = Callable[[dict], Any]

BROADCAST_MIN_INTERVAL = 0.35
_last_broadcast = 0.0


@dataclass
class IndexingState:
    status: str = "idle"
    total_valid: int = 0
    total_detected: int = 0
    indexed: int = 0
    failed: int = 0
    current_batch: int = 0
    total_batches: int = 0
    batch_size: int = 1000
    start_time: float | None = None
    paused: bool = False
    stop_requested: bool = False
    last_error: str | None = None
    throughput_history: list = field(default_factory=list)
    categories: list = field(default_factory=list)
    brands: list = field(default_factory=list)

    def snapshot(self) -> dict:
        elapsed = (time.time() - self.start_time) if self.start_time else 0
        remaining = max(self.total_valid - self.indexed, 0)
        pct = (self.indexed / self.total_valid * 100) if self.total_valid else 0
        dps = self.indexed / elapsed if elapsed > 0 else 0
        eta = remaining / dps if dps > 0 else None
        return {
            "status": self.status,
            "total_detected": self.total_detected,
            "total_valid": self.total_valid,
            "indexed": self.indexed,
            "failed": self.failed,
            "remaining": remaining,
            "percent": round(pct, 2),
            "docs_per_second": round(dps, 2),
            "current_batch": self.current_batch,
            "total_batches": self.total_batches,
            "batch_size": self.batch_size,
            "elapsed_seconds": round(elapsed, 2),
            "eta_seconds": round(eta, 2) if eta is not None else None,
            "paused": self.paused,
            "last_error": self.last_error,
            "throughput_history": self.throughput_history[-60:],
            "categories": self.categories,
            "brands": self.brands,
        }


state = IndexingState()
_indexing_lock = asyncio.Lock()
_indexing_task: asyncio.Task | None = None
_ws_clients: list = []


def register_ws(ws):
    if ws not in _ws_clients:
        _ws_clients.append(ws)


def unregister_ws(ws):
    if ws in _ws_clients:
        _ws_clients.remove(ws)


async def broadcast_progress(force: bool = False):
    global _last_broadcast
    now = time.time()
    if not force and now - _last_broadcast < BROADCAST_MIN_INTERVAL:
        return
    _last_broadcast = now
    payload = state.snapshot()
    dead = []
    for ws in _ws_clients:
        try:
            await ws.send_json(payload)
        except Exception:
            dead.append(ws)
    for ws in dead:
        unregister_ws(ws)


def index_exists() -> bool:
    if not ping_es():
        return False
    return get_client().indices.exists(index=INDEX_NAME)


def create_index(shards: int, replicas: int, refresh_interval: str) -> dict:
    if not ping_es():
        return {"ok": False, "error": "Elasticsearch unavailable"}
    client = get_client()
    if client.indices.exists(index=INDEX_NAME):
        return {"ok": True, "created": False, "message": "Index already exists"}
    body = {
        "settings": {
            "number_of_shards": shards,
            "number_of_replicas": replicas,
            "refresh_interval": refresh_interval,
        },
        "mappings": INDEX_MAPPING,
    }
    client.indices.create(index=INDEX_NAME, body=body)
    return {"ok": True, "created": True}


def update_replicas(replicas: int) -> dict:
    if not ping_es():
        return {"ok": False, "error": "Elasticsearch unavailable"}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return {"ok": False, "error": "Index does not exist"}
    client.indices.put_settings(
        index=INDEX_NAME,
        body={"index": {"number_of_replicas": replicas}},
    )
    return {"ok": True, "number_of_replicas": replicas}


def update_refresh_interval(interval: str) -> dict:
    if not ping_es():
        return {"ok": False, "error": "Elasticsearch unavailable"}
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        return {"ok": False, "error": "Index does not exist"}
    client.indices.put_settings(
        index=INDEX_NAME,
        body={"index": {"refresh_interval": interval}},
    )
    return {"ok": True, "refresh_interval": interval}


def _prepare_index(shards: int, replicas: int) -> None:
    client = get_client()
    if not client.indices.exists(index=INDEX_NAME):
        create_index(shards, replicas, BULK_REFRESH_INTERVAL)
    else:
        update_replicas(replicas)
        update_refresh_interval(BULK_REFRESH_INTERVAL)


def reset_index() -> dict:
    if not ping_es():
        return {"ok": False, "error": "Elasticsearch unavailable"}
    client = get_client()
    if client.indices.exists(index=INDEX_NAME):
        client.indices.delete(index=INDEX_NAME)
    state.status = "idle"
    state.indexed = 0
    state.failed = 0
    state.current_batch = 0
    state.total_valid = 0
    state.total_detected = 0
    state.paused = False
    state.stop_requested = False
    state.start_time = None
    state.throughput_history = []
    return {"ok": True, "deleted": True}


def _gen_actions(batch: list[dict]):
    for doc in batch:
        yield {
            "_index": INDEX_NAME,
            "_id": str(doc["id"]),
            "_source": doc,
        }


def _bulk_batch(client, batch: list[dict]) -> tuple[int, int]:
    if state.stop_requested:
        return 0, 0
    actions = list(_gen_actions(batch))
    if not actions:
        return 0, 0
    try:
        ok_count, errors = helpers.bulk(
            client,
            actions,
            chunk_size=len(actions),
            raise_on_error=False,
            request_timeout=180,
        )
        success = int(ok_count)
        failed = max(len(actions) - success, len(errors) if errors else 0)
        return success, failed
    except Exception:
        success = 0
        failed = 0
        for ok, _ in helpers.streaming_bulk(
            client,
            iter(actions),
            chunk_size=min(2000, len(actions)),
            raise_on_error=False,
            raise_on_exception=False,
            max_retries=1,
        ):
            if ok:
                success += 1
            else:
                failed += 1
        return success, failed


def _apply_stats(stats: dict) -> bool:
    if stats["valid"] == 0:
        state.status = "error"
        errs = stats.get("errors") or []
        state.last_error = errs[0] if errs else "No valid products"
        return False
    state.total_detected = stats["total"]
    state.total_valid = stats["valid"]
    state.categories = stats.get("categories", [])
    state.brands = stats.get("brands", [])
    remaining = max(state.total_valid - state.indexed, 0)
    state.total_batches = (remaining + state.batch_size - 1) // state.batch_size if remaining else 0
    return True


async def run_indexing(
    batch_size: int,
    shards: int,
    replicas: int,
    refresh_interval: str,
    resume_valid_offset: int,
):
    path = active_data_path()
    loop = asyncio.get_event_loop()
    resume = resume_valid_offset > 0

    state.batch_size = batch_size
    if not state.start_time:
        state.start_time = time.time()
    state.status = "running"
    await broadcast_progress(force=True)

    client = get_client()
    if resume and state.total_valid > 0:
        remaining_docs = max(state.total_valid - resume_valid_offset, 0)
        state.total_batches = (remaining_docs + batch_size - 1) // batch_size if remaining_docs else 0
        await loop.run_in_executor(None, _prepare_index, shards, replicas)
    else:
        stats_future = loop.run_in_executor(None, get_or_scan_dataset_stats, path)
        prepare_future = loop.run_in_executor(None, _prepare_index, shards, replicas)
        stats, _ = await asyncio.gather(stats_future, prepare_future)
        if not _apply_stats(stats):
            await broadcast_progress(force=True)
            return

    await broadcast_progress(force=True)

    valid_seen = 0
    batch: list[dict] = []
    batch_num = resume_valid_offset // batch_size

    for doc, _ in iter_products(path):
        if state.stop_requested:
            break
        while state.paused and not state.stop_requested:
            await asyncio.sleep(0.1)
            await broadcast_progress()
        if state.stop_requested:
            break
        if doc is None:
            continue
        if valid_seen < resume_valid_offset:
            valid_seen += 1
            continue
        batch.append(doc)
        if len(batch) < batch_size:
            continue
        batch_num += 1
        state.current_batch = batch_num
        success, failed = await loop.run_in_executor(None, _bulk_batch, client, batch)
        state.indexed += success
        state.failed += failed
        elapsed = time.time() - (state.start_time or time.time())
        dps = state.indexed / elapsed if elapsed > 0 else 0
        state.throughput_history.append({"t": time.time(), "dps": round(dps, 2)})
        session_metrics.record_indexing_point(state.indexed, dps, state.failed)
        await broadcast_progress()
        batch = []

    if batch and not state.stop_requested:
        batch_num += 1
        state.current_batch = batch_num
        success, failed = await loop.run_in_executor(None, _bulk_batch, client, batch)
        state.indexed += success
        state.failed += failed
        elapsed = time.time() - (state.start_time or time.time())
        dps = state.indexed / elapsed if elapsed > 0 else 0
        state.throughput_history.append({"t": time.time(), "dps": round(dps, 2)})
        session_metrics.record_indexing_point(state.indexed, dps, state.failed)
        await broadcast_progress()

    if state.paused or (state.stop_requested and state.indexed < state.total_valid):
        state.status = "paused"
    else:
        try:
            client.indices.put_settings(
                index=INDEX_NAME,
                body={"index": {"refresh_interval": refresh_interval or DEFAULT_REFRESH_INTERVAL}},
            )
            client.indices.refresh(index=INDEX_NAME)
        except Exception as e:
            state.last_error = str(e)
        state.status = "completed"
    await broadcast_progress(force=True)


async def start_indexing(
    batch_size: int = 1000,
    shards: int = DEFAULT_SHARDS,
    replicas: int = DEFAULT_REPLICAS,
    refresh_interval: str = DEFAULT_REFRESH_INTERVAL,
    fresh: bool = False,
):
    global _indexing_task
    if not ping_es():
        return {"ok": False, "error": "Elasticsearch unavailable"}
    async with _indexing_lock:
        if _indexing_task and not _indexing_task.done():
            return {"ok": False, "error": "Indexing already running", "progress": state.snapshot()}
        if state.status == "running":
            return {"ok": False, "error": "Indexing already running", "progress": state.snapshot()}
        if fresh or state.status in ("idle", "completed", "error"):
            state.indexed = 0
            state.failed = 0
            state.current_batch = 0
            state.start_time = None
            resume_offset = 0
        else:
            resume_offset = state.indexed
        state.paused = False
        state.stop_requested = False
        state.status = "preparing"
        state.batch_size = batch_size
        await broadcast_progress(force=True)
        _indexing_task = asyncio.create_task(
            run_indexing(batch_size, shards, replicas, refresh_interval, resume_offset)
        )
    return {"ok": True, "resume_from_valid_docs": resume_offset, "progress": state.snapshot()}


async def pause_indexing():
    state.paused = True
    state.stop_requested = True
    state.status = "pausing"
    await broadcast_progress(force=True)
    return {"ok": True, "indexed_at_pause": state.indexed, "progress": state.snapshot()}


async def resume_indexing(
    batch_size: int = 1000,
    shards: int = DEFAULT_SHARDS,
    replicas: int = DEFAULT_REPLICAS,
    refresh_interval: str = DEFAULT_REFRESH_INTERVAL,
):
    if state.status not in ("paused", "stopped", "pausing") or state.indexed >= state.total_valid:
        return {"ok": False, "error": "Nothing to resume", "progress": state.snapshot()}
    state.paused = False
    state.stop_requested = False
    state.status = "preparing"
    await broadcast_progress(force=True)
    return await start_indexing(batch_size, shards, replicas, refresh_interval, fresh=False)


def get_progress() -> dict:
    return state.snapshot()