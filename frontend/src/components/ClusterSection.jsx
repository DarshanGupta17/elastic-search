import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { api } from "../services/api";
import { InfoTip } from "./InfoTip";

function formatBytes(n) {
  if (!n) return "0 B";
  const u = ["B", "KB", "MB", "GB"];
  let i = 0;
  let v = n;
  while (v >= 1024 && i < u.length - 1) {
    v /= 1024;
    i++;
  }
  return `${v.toFixed(1)} ${u[i]}`;
}

export function ClusterSection() {
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState(null);
  const [indexStats, setIndexStats] = useState(null);
  const [shards, setShards] = useState([]);
  const [settings, setSettings] = useState(null);
  const [mapping, setMapping] = useState(null);

  const load = async () => {
    const [h, s, i, sh, set, map] = await Promise.all([
      api.clusterHealth(),
      api.clusterStats(),
      api.indexStats(),
      api.shards(),
      api.indexSettingsGet(),
      api.indexMapping(),
    ]);
    setHealth(h);
    setStats(s);
    setIndexStats(i);
    setShards(sh.shards || []);
    setSettings(set);
    setMapping(map);
  };

  useEffect(() => {
    load();
  }, []);

  const status = health?.status || "unknown";

  return (
    <div className="grid h-full min-h-0 grid-cols-12 gap-3 p-3">
      <div className="card col-span-4 p-4">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-1 text-sm font-medium">
            Cluster <InfoTip id="health" />
          </h2>
          <button type="button" className="btn-outline !px-2 !py-1" onClick={load}>
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
        <dl className="grid grid-cols-2 gap-2 text-xs">
          <Stat label="Name" value={health?.cluster_name} />
          <Stat label="Health" value={status} highlight={status === "green"} />
          <Stat label="Nodes" value={health?.number_of_nodes} />
          <Stat label="Active shards" value={health?.active_shards} />
          <Stat label="Primary shards" value={health?.active_primary_shards} />
          <Stat label="Unassigned" value={health?.unassigned_shards} />
          <Stat label="Documents" value={indexStats?.doc_count?.toLocaleString()} />
          <Stat label="Store size" value={formatBytes(indexStats?.store_size_bytes)} />
          <Stat label="JVM heap %" value={stats?.jvm_heap?.heap_used_percent != null ? `${stats.jvm_heap.heap_used_percent}%` : "—"} />
          <Stat label="Replicas setting" value={settings?.number_of_replicas ?? "—"} />
        </dl>
      </div>

      <div className="card col-span-4 flex min-h-0 flex-col p-4">
        <h2 className="mb-3 text-sm font-medium">Shard explorer</h2>
        <ShardTree shards={shards} />
        <p className="mt-2 text-[10px] text-ink-faint">From _cat/shards — document counts per shard when index exists.</p>
      </div>

      <div className="card col-span-4 flex min-h-0 flex-col overflow-hidden p-4">
        <h2 className="mb-2 text-sm font-medium">Mapping & settings</h2>
        <div className="section-scroll space-y-2">
          <pre className="rounded-btn bg-canvas-night p-2 font-mono text-[10px] text-white">
            {JSON.stringify(settings, null, 2)}
          </pre>
          <pre className="rounded-btn border border-hairline bg-canvas-soft p-2 font-mono text-[10px]">
            {JSON.stringify(mapping?.mapping || {}, null, 2)}
          </pre>
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value, highlight }) {
  return (
    <div className="rounded-btn border border-hairline-cool bg-canvas-soft px-2 py-1.5">
      <dt className="label">{label}</dt>
      <dd className={`font-medium capitalize ${highlight ? "text-success" : "text-ink"}`}>{value ?? "—"}</dd>
    </div>
  );
}

function ShardTree({ shards }) {
  const primaries = shards.filter((s) => s.type === "p");
  const replicas = shards.filter((s) => s.type === "r");
  return (
    <div className="section-scroll font-mono text-[11px]">
      <p className="font-sans font-medium text-ink">products</p>
      <ul className="ml-3 mt-1 space-y-1 border-l border-hairline pl-3">
        {primaries.map((s) => (
          <li key={`p-${s.shard}`}>
            <span className="text-success">Primary {s.shard}</span>
            <span className="text-ink-mute"> — {s.docs} docs · {s.store} · {s.state}</span>
          </li>
        ))}
        {replicas.map((s) => (
          <li key={`r-${s.shard}`}>
            <span className="text-info">Replica {s.shard}</span>
            <span className="text-ink-mute"> — {s.state}</span>
          </li>
        ))}
        {!primaries.length && <li className="text-ink-mute">No shards — index not created yet.</li>}
      </ul>
    </div>
  );
}