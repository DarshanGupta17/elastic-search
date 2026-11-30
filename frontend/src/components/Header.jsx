import { Database, RefreshCw } from "lucide-react";

function healthClass(status, connected) {
  if (!connected) return "text-danger border-danger/30 bg-red-50";
  if (status === "green") return "text-success border-success/30 bg-emerald-50";
  if (status === "yellow") return "text-amber-600 border-amber-200 bg-amber-50";
  if (status === "red") return "text-danger border-danger/30 bg-red-50";
  return "text-ink-mute border-hairline bg-canvas-soft";
}

export function Header({ health, indexStats, onRefresh, activeTab, onTab, tabs }) {
  const es = health?.elasticsearch || {};
  const connected = es.connected;
  const status = es.health || (connected ? "unknown" : "disconnected");
  const label = connected ? status : "Disconnected";

  return (
    <header className="flex shrink-0 items-center gap-4 border-b border-hairline-cool bg-canvas px-5 py-3">
      <div className="flex min-w-0 items-center gap-2">
        <div className="flex h-8 w-8 items-center justify-center rounded-btn border border-hairline bg-canvas-soft">
          <Database className="h-4 w-4 text-primary-deep" />
        </div>
        <div>
          <h1 className="text-sm font-medium tracking-tight text-ink">Elasticsearch Visualizer</h1>
          <p className="text-[11px] text-ink-mute">Educational cluster dashboard</p>
        </div>
      </div>

      <nav className="flex flex-1 items-center justify-center gap-1">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => onTab(t.id)}
            className={`rounded-btn px-3 py-1.5 text-sm font-medium transition-colors ${
              activeTab === t.id ? "bg-canvas-soft text-ink" : "text-ink-mute hover:text-ink"
            }`}
          >
            {t.label}
          </button>
        ))}
      </nav>

      <div className="flex shrink-0 items-center gap-2 text-[11px]">
        <span className={`rounded-full border px-2 py-0.5 font-medium capitalize ${healthClass(status, connected)}`}>
          {label}
        </span>
        <span className="text-ink-mute">
          {connected ? `${es.number_of_nodes ?? 0} node(s)` : "ES offline"}
        </span>
        <span className="text-ink-mute">·</span>
        <span className="font-medium text-ink">products</span>
        {indexStats?.exists && (
          <span className="text-ink-mute">({indexStats.doc_count?.toLocaleString()} docs)</span>
        )}
        <button type="button" className="btn-outline !px-2 !py-1" onClick={onRefresh} title="Refresh">
          <RefreshCw className="h-3.5 w-3.5" />
        </button>
      </div>
    </header>
  );
}