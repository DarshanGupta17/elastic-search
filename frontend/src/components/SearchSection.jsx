import { useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Search } from "lucide-react";
import { api } from "../services/api";
import { InfoTip } from "./InfoTip";

const MODES = [
  { id: "multi_match", label: "Full-text" },
  { id: "fuzzy", label: "Fuzzy" },
  { id: "prefix", label: "Prefix" },
  { id: "exact", label: "Exact name" },
];

const SAMPLES = ["Samsung mobile", "Prestige frying pan", "Samsng", "Face wash", "Electronics"];

export function SearchSection({ error, setError, categories = [], brandSuggestions = [] }) {
  const [q, setQ] = useState("");
  const [mode, setMode] = useState("multi_match");
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ category: "", brand: "", price_max: "", rating_min: "", sort: "" });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [shardMap, setShardMap] = useState({});

  const run = useCallback(
    async (p = 1, override = {}) => {
      setLoading(true);
      setError(null);
      const f = { ...filters, ...override };
      try {
        const body = {
          q: (override.q !== undefined ? override.q : q) || undefined,
          mode,
          page: p,
          size: 15,
          category: f.category || undefined,
          brand: f.brand || undefined,
          price_max: f.price_max ? Number(f.price_max) : undefined,
          rating_min: f.rating_min ? Number(f.rating_min) : undefined,
          sort: f.sort || undefined,
        };
        const res = await api.search(body);
        if (!res.ok) throw new Error(res.error);
        setResult(res);
        setPage(p);
        const origins = {};
        for (const item of res.results.slice(0, 8)) {
          try {
            origins[item.document_id] = await api.searchShards(item.document_id);
          } catch {
            origins[item.document_id] = null;
          }
        }
        setShardMap(origins);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [filters, mode, q, setError]
  );

  const shards = result?.shards || {};
  const totalPages = result ? Math.ceil(result.total / 15) : 0;

  return (
    <div className="grid h-full min-h-0 grid-cols-12 gap-3 p-3">
      <div className="card col-span-4 flex flex-col p-4">
        <h2 className="mb-3 flex items-center gap-1 text-sm font-medium">
          Search playground <InfoTip id="score" />
        </h2>
        <div className="mb-2 flex gap-2">
          <input
            className="input flex-1"
            placeholder="Search products…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && run(1)}
          />
          <button type="button" className="btn-primary" onClick={() => run(1)} disabled={loading}>
            <Search className="h-3.5 w-3.5" />
          </button>
        </div>
        <div className="mb-2 flex flex-wrap gap-1">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`rounded-full px-2 py-0.5 text-[11px] ${
                mode === m.id ? "bg-primary text-ink" : "bg-canvas-soft text-ink-mute"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
        <div className="mb-2 flex flex-wrap gap-1">
          {SAMPLES.map((s) => (
            <button
              key={s}
              type="button"
              className="rounded-btn border border-hairline px-2 py-0.5 text-[10px] text-ink-mute hover:border-primary"
              onClick={() => {
                const next = { ...filters, category: "", price_max: "" };
                if (s === "Electronics") {
                  next.category = categories.find((c) => c.toLowerCase() === "electronics") || "Electronics";
                  next.price_max = "10000";
                }
                setQ(s);
                setFilters(next);
                run(1, { q: s, ...next });
              }}
            >
              {s}
            </button>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2 text-xs">
          <label className="col-span-2 flex flex-col gap-1">
            <span className="label">Category</span>
            <select
              className="input"
              value={filters.category}
              onChange={(e) => setFilters({ ...filters, category: e.target.value })}
            >
              <option value="">All categories</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
          <label className="col-span-2 flex flex-col gap-1">
            <span className="label">Brand (case-insensitive)</span>
            <input
              className="input"
              list="brand-suggestions"
              placeholder="e.g. ikea or IKEA"
              value={filters.brand}
              onChange={(e) => setFilters({ ...filters, brand: e.target.value })}
            />
            <datalist id="brand-suggestions">
              {brandSuggestions.slice(0, 200).map((b) => (
                <option key={b} value={b} />
              ))}
            </datalist>
          </label>
          <input className="input" placeholder="Max price" value={filters.price_max} onChange={(e) => setFilters({ ...filters, price_max: e.target.value })} />
          <input className="input" placeholder="Min rating" value={filters.rating_min} onChange={(e) => setFilters({ ...filters, rating_min: e.target.value })} />
          <select className="input col-span-2" value={filters.sort} onChange={(e) => setFilters({ ...filters, sort: e.target.value })}>
            <option value="">Sort: relevance</option>
            <option value="price_asc">Price ↑</option>
            <option value="price_desc">Price ↓</option>
            <option value="rating_desc">Rating ↓</option>
          </select>
        </div>
        {!categories.length && (
          <p className="mt-2 text-[10px] text-ink-mute">Category list loads from products.json when indexing starts or on page load.</p>
        )}

        {result && (
          <div className="mt-3 rounded-btn border border-hairline-cool bg-canvas-soft p-2 text-[11px]">
            <p>
              <span className="text-ink-mute">took</span> {result.took_ms}ms ·{" "}
              <span className="text-ink-mute">hits</span> {result.total.toLocaleString()} ·{" "}
              <span className="text-ink-mute">shards</span> {shards.successful}/{shards.total}{" "}
              {shards.failed ? `(failed ${shards.failed})` : ""}
            </p>
          </div>
        )}

        <ShardExecutionPanel shards={shards} index={result?.index} />
      </div>

      <div className="card col-span-5 flex min-h-0 flex-col overflow-hidden p-4">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-medium">Results</h2>
          {result && (
            <div className="flex items-center gap-2 text-[11px]">
              <button type="button" className="btn-outline !py-0.5" disabled={page <= 1} onClick={() => run(page - 1)}>Prev</button>
              <span className="text-ink-mute">{page}/{totalPages || 1}</span>
              <button type="button" className="btn-outline !py-0.5" disabled={page >= totalPages} onClick={() => run(page + 1)}>Next</button>
            </div>
          )}
        </div>
        <div className="section-scroll space-y-2">
          {!result?.results?.length && <p className="text-xs text-ink-mute">Run a search against the products index.</p>}
          {result?.results?.map((row) => {
            const origin = shardMap[row.document_id];
            return (
              <div key={row.document_id} className="rounded-btn border border-hairline p-2 text-xs">
                <div className="flex justify-between gap-2">
                  <p className="font-medium text-ink">{row.name}</p>
                  <span className="shrink-0 font-mono text-[10px] text-ink-mute">#{row.document_id}</span>
                </div>
                <p className="text-ink-mute">
                  {row.brand} · {row.category} · {row.currency} {row.price?.toLocaleString()} · ★ {row.rating}
                </p>
                <p className="text-[10px] text-ink-mute">
                  score {row.score?.toFixed(3)} · qty {row.quantity} · index {row.index}
                </p>
                {origin && (
                  <p className="text-[10px] text-info">
                    est. primary shard {origin.estimated_primary_shard} · {origin.estimation_note?.slice(0, 80)}…
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="card col-span-3 flex min-h-0 flex-col overflow-hidden p-4">
        <button
          type="button"
          className="mb-2 flex w-full items-center justify-between text-sm font-medium"
          onClick={() => setInspectorOpen(!inspectorOpen)}
        >
          Query inspector
          {inspectorOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
        {inspectorOpen && result && (
          <div className="section-scroll space-y-2 text-[11px]">
            <p className="text-ink-mute">{result.explanation}</p>
            <p className="font-mono text-ink-mute">{result.endpoint}</p>
            <pre className="rounded-btn bg-canvas-night p-2 font-mono text-[10px] leading-relaxed text-white">
              {JSON.stringify(result.query, null, 2)}
            </pre>
            <pre className="rounded-btn border border-hairline bg-canvas-soft p-2 font-mono text-[10px] text-ink">
              {JSON.stringify({ took: result.took_ms, shards: result.shards, total: result.total }, null, 2)}
            </pre>
          </div>
        )}
        {inspectorOpen && !result && <p className="text-xs text-ink-mute">Execute a search to inspect the JSON query.</p>}
      </div>
    </div>
  );
}

function ShardExecutionPanel({ shards, index }) {
  const total = shards?.total ?? 3;
  const ok = shards?.successful ?? 0;
  return (
    <div className="mt-auto pt-3">
      <p className="label mb-2 flex items-center gap-1">
        Search execution <InfoTip id="shard" />
      </p>
      <p className="mb-2 text-[11px] text-ink-mute">Index {index || "products"} — {ok}/{total} shards responded</p>
      <div className="space-y-1">
        {Array.from({ length: total || 3 }).map((_, i) => (
          <div
            key={i}
            className={`flex items-center gap-2 rounded-btn border px-2 py-1 text-[11px] ${
              i < ok ? "border-primary/40 bg-emerald-50" : "border-hairline bg-canvas-soft"
            }`}
          >
            <span className="font-mono">Primary shard {i}</span>
            <span className="text-ink-mute">{i < ok ? "participated" : "n/a"}</span>
          </div>
        ))}
      </div>
      <p className="mt-1 text-[10px] text-ink-faint">Participation inferred from _shards metadata, not per-shard hit counts.</p>
    </div>
  );
}