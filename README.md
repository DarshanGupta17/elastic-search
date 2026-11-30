# Elasticsearch Visualizer

An educational, local-only dashboard for learning how Elasticsearch indexes, searches, shards, and aggregates data. Upload a large `products.json`, bulk-index into a real single-node cluster, watch live throughput over WebSockets, experiment with analyzers and inverted indexes, run queries with a query inspector, and explore cluster APIs—without mock data.

## What it demonstrates

- Bulk indexing with configurable batch sizes and refresh tuning
- Real inverted-index tokenization via Elasticsearch `_analyze`
- Full-text, fuzzy, prefix, filter, and sort queries against the `products` index
- Shard allocation (`_cat/shards`) and estimated document routing
- Aggregations for categories, brands, prices, and ratings
- Session-only charts for indexing throughput and search latency

## Architecture

```
React (Vite) - REST + WebSocket - FastAPI - Elasticsearch (Docker)
```

Elasticsearch is the only datastore. No Redis, Postgres, or queues.

## Prerequisites

- Docker Desktop (or Docker Engine + Compose v2)
- **Linux / macOS / WSL:** ensure `vm.max_map_count` ≥ 262144 for Elasticsearch  
  `sudo sysctl -w vm.max_map_count=262144`
- **Windows:** Docker Desktop usually handles this; if Elasticsearch exits on boot, increase map count in WSL2.

## Dataset

The backend expects:

```
data/products.json
```

The file must be a JSON **array** of product objects with at least `id` and `name`. The backend streams the file with `ijson`—it does not load the full million rows into RAM. Duplicate IDs are skipped; invalid rows are counted and sampled in validation output.

### Generate 1 million sample products

A generator script is included for local testing. It writes `data/products.json` next to the script (requires Python 3.8+; no extra packages).

From the project root:

```bash
python data/generate_products.py
```

Or from `data/`:

```bash
cd data
python generate_products.py
```

Generation can take several minutes and produces a large file (~hundreds of MB to GB depending on disk). Progress prints every 100,000 records.

After the file exists, start Docker Compose (if not already running), open the **Index** tab, and click **Start** to bulk-index into Elasticsearch. Use batch sizes **5,000** or **10,000** for faster throughput on large files.

You can also upload a different `products.json` from the **Index** tab instead of using the generated file.

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

| Service        | URL                          |
|----------------|------------------------------|
| Frontend       | http://localhost:5173        |
| FastAPI        | http://localhost:8000        |
| Elasticsearch  | http://127.0.0.1:9200        |

API docs: http://localhost:8000/docs

### Stop

```bash
docker compose down
```

`docker compose down -v` **also deletes** the `es_data` volume (all indexed Elasticsearch data).

## Typical workflow

1. Generate or place `data/products.json` (see [Generate 1 million sample products](#generate-1-million-sample-products)).
2. Run `docker compose up --build` and open the frontend; confirm the header shows **green** / connected cluster health.
3. If you already have `products.json`, skip generation and go straight to indexing (or upload via **Upload JSON**).
4. Set batch size, primary shards (fixed after index creation), replicas, and refresh interval.
5. Click **Start** and watch the progress bar and throughput chart (WebSocket).
6. Use **Pause** / **Resume** to stop between batches (state is in-memory on the API container).
7. Open **Search**, try sample chips, filters, pagination, query inspector, and per-document shard estimates.
8. On **Index**, use the inverted-index panel (`_analyze` + educational sample map).
9. **Analytics**, aggregation charts plus session-only latency/throughput.
10. **Cluster**, health, JVM heap, `_cat/shards`, mappings/settings.
11. **Reset index**, confirmation dialog; deletes the `products` index only.

## Example API calls

Health:

```bash
curl http://localhost:8000/api/health
```

Start indexing:

```bash
curl -X POST http://localhost:8000/api/index/start \
  -H "Content-Type: application/json" \
  -d '{"batch_size":1000,"shards":3,"replicas":0,"refresh_interval":"1s","fresh":true}'
```

Search:

```bash
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{"q":"Samsung","mode":"multi_match","page":1,"size":10}'
```

Analyze:

```bash
curl -X POST http://localhost:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{"text":"prestige pan","field":"name","educational":true}'
```

## Troubleshooting

| Issue | What to try |
|-------|-------------|
| Elasticsearch **red** / unhealthy | `docker compose logs elasticsearch`; check memory and `vm.max_map_count`. |
| Backend **Disconnected** | Wait for ES healthcheck; verify `ELASTICSEARCH_URL` in compose. |
| Indexing **0 valid records** | Validate JSON array; check `/api/dataset/info` error samples. |
| Slow indexing | Increase batch size (e.g. 2000–5000); replicas stay 0 on single node. |
| Primary shards cannot change | Reset index and start again with new shard count. |

## Local development (without Docker)

```bash
docker compose up elasticsearch -d
cd backend && pip install -r requirements.txt && uvicorn main:app --reload
cd frontend && npm install && npm run dev
```

Set `VITE_API_URL=http://localhost:8000`.

## Disclaimer

This project disables Elasticsearch security and binds ES to localhost for teaching purposes. **Do not** expose this stack to the public internet or use it as a production pattern.