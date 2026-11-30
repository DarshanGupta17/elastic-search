import { useEffect, useMemo, useRef, useState } from "react";
import { Area, AreaChart, ResponsiveContainer, Tooltip as RTooltip, XAxis, YAxis } from "recharts";
import { AlertCircle, Loader2, Pause, Play, RotateCcw, Upload } from "lucide-react";
import { api } from "../services/api";
import { InfoTip } from "./InfoTip";

const BATCH_OPTS = [500, 1000, 2000, 5000, 10000];

function Metric({ label, value, tip }) {
  return (
    <div className="rounded-btn border border-hairline-cool bg-canvas-soft px-3 py-2">
      <div className="label flex items-center gap-1">
        {label} {tip && <InfoTip id={tip} />}
      </div>
      <div className="text-sm font-medium text-ink">{value}</div>
    </div>
  );
}

export function IndexSection({ config, setConfig, progress, setProgress, dataset, onDataset, onRefreshMetrics, error, setError }) {
  const [confirmReset, setConfirmReset] = useState(false);
  const fileRef = useRef(null);
  const [shardWarn, setShardWarn] = useState(false);
  useEffect(() => {
    api.indexSettingsGet().then((s) => {
      if (s?.exists) setShardWarn(true);
    }).catch(() => {});
  }, []);

  const chartData = useMemo(
    () => (progress?.throughput_history || []).map((p, i) => ({ i, dps: p.dps })),
    [progress]
  );

  const start = async (fresh = true) => {
    setError(null);
    setProgress((p) => ({ ...(p || {}), status: "preparing", batch_size: config.batch_size }));
    try {
      const res = await api.indexStart({ ...config, fresh });
      if (res.progress) setProgress(res.progress);
      if (!res.ok) setError(res.error);
    } catch (e) {
      setError(e.message);
    }
  };

  const pause = async () => {
    setProgress((p) => (p ? { ...p, status: "pausing", paused: true } : p));
    try {
      const res = await api.indexPause();
      if (res.progress) setProgress(res.progress);
    } catch (e) {
      setError(e.message);
    }
  };

  const resume = async () => {
    setProgress((p) => (p ? { ...p, status: "preparing", paused: false } : p));
    try {
      const res = await api.indexResume({ ...config, fresh: false });
      if (res.progress) setProgress(res.progress);
      if (!res.ok) setError(res.error);
    } catch (e) {
      setError(e.message);
    }
  };

  const reset = async () => {
    try {
      await api.indexReset();
      setProgress(null);
      setConfirmReset(false);
      onDataset();
    } catch (e) {
      setError(e.message);
    }
  };

  const upload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    const res = await api.uploadDataset(file);
    if (!res.ok) setError(res.error);
    else onDataset();
  };

  const pct = progress?.percent ?? 0;
  const status = progress?.status ?? "idle";
  const isActive = ["preparing", "running", "pausing"].includes(status);
  const startLoading = status === "preparing" || (status === "running" && (progress?.indexed ?? 0) === 0 && (progress?.current_batch ?? 0) === 0);
  const pauseLoading = status === "pausing";

  return (
    <div className="grid h-full min-h-0 grid-cols-12 gap-3 p-3">
      <div className="card col-span-5 flex min-h-0 flex-col p-4">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-medium text-ink">
            Indexing control <InfoTip id="document" />
          </h2>
          <span className="text-[11px] text-ink-mute capitalize">{status}</span>
        </div>

        <div className="mb-3 grid grid-cols-2 gap-2">
          <Metric
            label="Detected"
            value={(dataset?.total_records || progress?.total_detected || 0).toLocaleString()}
          />
          <Metric
            label="Valid unique"
            value={(dataset?.valid_unique_records || progress?.total_valid || 0).toLocaleString()}
          />
          <Metric label="Indexed" value={(progress?.indexed ?? 0).toLocaleString()} tip="document" />
          <Metric label="Failed" value={(progress?.failed ?? 0).toLocaleString()} />
          <Metric label="Docs/sec" value={progress?.docs_per_second ?? "—"} />
          <Metric label="ETA" value={progress?.eta_seconds != null ? `${progress.eta_seconds}s` : "—"} />
        </div>

        <div className="mb-2 h-2 overflow-hidden rounded-full bg-hairline-cool">
          <div className="h-full bg-primary transition-all duration-300" style={{ width: `${Math.min(pct, 100)}%` }} />
        </div>
        <p className="mb-3 text-[11px] text-ink-mute">
          Batch {progress?.current_batch ?? 0}/{progress?.total_batches ?? 0} · {pct.toFixed(1)}% · elapsed{" "}
          {progress?.elapsed_seconds ?? 0}s
        </p>

        <div className="mb-3 grid grid-cols-2 gap-2 text-xs">
          <label className="flex flex-col gap-1">
            <span className="label">Batch size</span>
            <select
              className="input"
              value={config.batch_size}
              onChange={(e) => setConfig({ ...config, batch_size: Number(e.target.value) })}
            >
              {BATCH_OPTS.map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1">
            <span className="label flex items-center gap-1">
              Primary shards <InfoTip id="shard" />
            </span>
            <input
              type="number"
              min={1}
              max={9}
              className="input"
              value={config.shards}
              onChange={(e) => setConfig({ ...config, shards: Number(e.target.value) })}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="label flex items-center gap-1">
              Replicas <InfoTip id="replica" />
            </span>
            <input
              type="number"
              min={0}
              max={5}
              className="input"
              value={config.replicas}
              onChange={(e) => setConfig({ ...config, replicas: Number(e.target.value) })}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="label">Refresh interval</span>
            <input
              className="input"
              value={config.refresh_interval}
              onChange={(e) => setConfig({ ...config, refresh_interval: e.target.value })}
            />
          </label>
        </div>
        {shardWarn && (
          <p className="mb-2 flex items-start gap-1 text-[11px] text-amber-700">
            <AlertCircle className="mt-0.5 h-3 w-3 shrink-0" />
            Primary shard count is fixed at index creation. Reset the index to change shards.
          </p>
        )}

        <div className="flex flex-wrap gap-2">
          <input ref={fileRef} type="file" accept=".json" className="hidden" onChange={upload} />
          <button type="button" className="btn-outline" onClick={() => fileRef.current?.click()}>
            <Upload className="h-3.5 w-3.5" /> Upload JSON
          </button>
          <button
            type="button"
            className="btn-primary min-w-[108px]"
            onClick={() => start(true)}
            disabled={!dataset?.exists || isActive}
          >
            {startLoading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> Starting…
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5" /> Start
              </>
            )}
          </button>
          <button type="button" className="btn-outline" onClick={pause} disabled={!isActive || pauseLoading}>
            {pauseLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Pause className="h-3.5 w-3.5" />}
            {pauseLoading ? "Pausing…" : "Pause"}
          </button>
          <button type="button" className="btn-outline" onClick={resume} disabled={isActive || status !== "paused"}>
            {status === "preparing" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            Resume
          </button>
          <button type="button" className="btn-danger" onClick={() => setConfirmReset(true)}>
            <RotateCcw className="h-3.5 w-3.5" /> Reset index
          </button>
          <button type="button" className="btn-outline" onClick={onRefreshMetrics}>Refresh metrics</button>
        </div>
        {error && (
          <p className="mt-2 text-xs text-danger">{error}</p>
        )}
        <p className="mt-auto pt-2 text-[10px] text-ink-faint">
          Progress is kept in memory on the API — restarting the backend clears pause/resume state.
        </p>
      </div>

      <div className="card col-span-4 flex min-h-0 flex-col p-4">
        <h2 className="mb-2 text-sm font-medium">Throughput (live)</h2>
        <div className="min-h-[140px] flex-1">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <XAxis dataKey="i" hide />
              <YAxis width={28} tick={{ fontSize: 10 }} />
              <RTooltip contentStyle={{ fontSize: 11, borderRadius: 6 }} />
              <Area type="monotone" dataKey="dps" stroke="#3ecf8e" fill="#3ecf8e33" strokeWidth={2} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <InvertedPanel />
      {confirmReset && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/20 p-4">
          <div className="card max-w-sm p-5 shadow-float">
            <h3 className="text-sm font-medium">Delete products index?</h3>
            <p className="mt-2 text-xs text-ink-mute">This removes all indexed documents. The JSON file is not deleted.</p>
            <div className="mt-4 flex justify-end gap-2">
              <button type="button" className="btn-outline" onClick={() => setConfirmReset(false)}>Cancel</button>
              <button type="button" className="btn-danger" onClick={reset}>Confirm reset</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function InvertedPanel() {
  const [text, setText] = useState("prestige pan");
  const [data, setData] = useState(null);

  const run = async () => {
    const res = await api.analyze({ text, field: "name", educational: true });
    setData(res);
  };

  useEffect(() => {
    run();
  }, []);

  const edu = data?.educational;
  const tokens = edu?.tokens || [];

  return (
    <div className="card col-span-3 flex min-h-0 flex-col overflow-hidden p-4">
      <h2 className="mb-1 flex items-center gap-1 text-sm font-medium">
        Inverted index <InfoTip id="inverted" />
      </h2>
      <p className="mb-2 text-[10px] text-ink-mute">{edu?.label}</p>
      <input className="input mb-2" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && run()} />
      <button type="button" className="btn-primary mb-2 w-full" onClick={run}>Analyze phrase</button>
      <div className="section-scroll space-y-2 text-[11px]">
        <div>
          <span className="label">Tokens (via _analyze)</span>
          <div className="mt-1 flex flex-wrap gap-1">
            {tokens.map((t) => (
              <span key={t} className="rounded-full bg-primary/20 px-2 py-0.5 font-mono text-ink">{t}</span>
            ))}
          </div>
        </div>
        {edu?.inverted_index && (
          <div>
            <span className="label">Sample inverted map</span>
            <pre className="mt-1 max-h-32 overflow-auto rounded-btn bg-canvas-night p-2 font-mono text-[10px] text-white">
              {Object.entries(edu.inverted_index)
                .map(([term, ids]) => `${term} → [${ids.join(", ")}]`)
                .join("\n")}
            </pre>
          </div>
        )}
        <div>
          <span className="label">Matching doc IDs (sample)</span>
          <p className="font-mono text-ink">[{edu?.matching_document_ids?.join(", ") || ""}]</p>
        </div>
      </div>
    </div>
  );
}