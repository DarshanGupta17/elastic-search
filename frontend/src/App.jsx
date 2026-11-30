import { useCallback, useEffect, useState } from "react";
import { api } from "./services/api";
import { Header } from "./components/Header";
import { IndexSection } from "./components/IndexSection";
import { SearchSection } from "./components/SearchSection";
import { AnalyticsSection } from "./components/AnalyticsSection";
import { ClusterSection } from "./components/ClusterSection";

const TABS = [
  { id: "index", label: "Index" },
  { id: "search", label: "Search" },
  { id: "analytics", label: "Analytics" },
  { id: "cluster", label: "Cluster" },
];

const DEFAULT_CONFIG = {
  batch_size: 1000,
  shards: 3,
  replicas: 0,
  refresh_interval: "1s",
};

export default function App() {
  const [tab, setTab] = useState("index");
  const [health, setHealth] = useState(null);
  const [indexStats, setIndexStats] = useState(null);
  const [dataset, setDataset] = useState(null);
  const [progress, setProgress] = useState(null);
  const [config, setConfig] = useState(DEFAULT_CONFIG);
  const [error, setError] = useState(null);
  const [facets, setFacets] = useState({ categories: [], brands: [] });

  const loadFacets = useCallback(async (fromProgress) => {
    let categories = fromProgress?.categories || [];
    let brands = fromProgress?.brands || [];
    try {
      const f = await api.datasetFacets();
      categories = [...new Set([...categories, ...(f.categories || [])])];
      brands = [...new Set([...brands, ...(f.brands || [])])];
    } catch {}
    try {
      const a = await api.analyticsCategories();
      if (a.ok && a.categories) {
        categories = [...new Set([...categories, ...a.categories.map((c) => c.key)])];
      }
    } catch {}
    const sort = (arr) => [...arr].sort((x, y) => x.localeCompare(y, undefined, { sensitivity: "base" }));
    setFacets({ categories: sort(categories), brands: sort(brands) });
  }, []);

  const refreshMeta = useCallback(async () => {
    const [h, d, i] = await Promise.allSettled([
      api.health(),
      api.datasetInfo(),
      api.indexStats(),
    ]);
    if (h.status === "fulfilled") setHealth(h.value);
    if (d.status === "fulfilled") setDataset(d.value);
    if (i.status === "fulfilled") setIndexStats(i.value);
  }, []);

  useEffect(() => {
    const boot = async () => {
      for (let n = 0; n < 5; n++) {
        const [h] = await Promise.allSettled([api.health()]);
        if (h.status === "fulfilled" && h.value?.elasticsearch?.connected) {
          setHealth(h.value);
          break;
        }
        if (h.status === "fulfilled") setHealth(h.value);
        await new Promise((r) => setTimeout(r, 800));
      }
      await Promise.allSettled([refreshMeta(), loadFacets()]);
      api.datasetWarm().then((w) => w?.ok && loadFacets()).catch(() => {});
    };
    boot();
    const id = setInterval(refreshMeta, 15000);
    return () => clearInterval(id);
  }, [refreshMeta, loadFacets]);

  useEffect(() => {
    let ws;
    let timer;
    const connect = () => {
      ws = new WebSocket(api.wsUrl());
      ws.onmessage = (ev) => {
        try {
          const payload = JSON.parse(ev.data);
          setProgress(payload);
          if (payload?.categories?.length) {
            loadFacets(payload);
          }
          if (payload?.status === "completed") {
            refreshMeta();
          }
        } catch {}
      };
      ws.onclose = () => {
        timer = setTimeout(connect, 2000);
      };
      ws.onopen = () => {
        ws.send("ping");
      };
    };
    connect();
    api.indexProgress().then(setProgress).catch(() => {});
    return () => {
      clearTimeout(timer);
      ws?.close();
    };
  }, [refreshMeta, loadFacets]);

  return (
    <div className="flex h-full flex-col bg-canvas">
      <Header
        health={health}
        indexStats={indexStats}
        onRefresh={refreshMeta}
        activeTab={tab}
        onTab={setTab}
        tabs={TABS}
      />
      <main className="min-h-0 flex-1 bg-canvas-soft">
        {tab === "index" && (
          <IndexSection
            config={config}
            setConfig={setConfig}
            progress={progress}
            setProgress={setProgress}
            dataset={dataset}
            onDataset={refreshMeta}
            onRefreshMetrics={refreshMeta}
            error={error}
            setError={setError}
          />
        )}
        {tab === "search" && (
          <SearchSection
            error={error}
            setError={setError}
            categories={facets.categories}
            brandSuggestions={facets.brands}
          />
        )}
        {tab === "analytics" && <AnalyticsSection />}
        {tab === "cluster" && <ClusterSection />}
      </main>
    </div>
  );
}