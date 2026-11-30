import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";
import { InfoTip } from "./InfoTip";

export function AnalyticsSection() {
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [prices, setPrices] = useState([]);
  const [ratings, setRatings] = useState([]);
  const [session, setSession] = useState(null);
  const [err, setErr] = useState(null);

  const load = async () => {
    setErr(null);
    try {
      const [c, b, p, r, s] = await Promise.all([
        api.analyticsCategories(),
        api.analyticsBrands(),
        api.analyticsPrices(),
        api.analyticsRatings(),
        api.analyticsSession(),
      ]);
      if (c.ok) setCategories(c.categories);
      if (b.ok) setBrands(b.brands);
      if (p.ok) setPrices(p.avg_price_by_category);
      if (r.ok) setRatings(r.rating_distribution);
      if (s.ok) setSession(s);
    } catch (e) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const searchLatency = session?.search?.latency?.map((p, i) => ({ i, ms: p.ms })) || [];
  const indexing = session?.indexing?.throughput?.map((p, i) => ({ i, dps: p.dps })) || [];

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 p-3">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-1 text-sm font-medium">
          Analytics <InfoTip id="aggregation" />
        </h2>
        <button type="button" className="btn-outline" onClick={load}>Refresh</button>
      </div>
      {err && <p className="text-xs text-danger">{err}</p>}
      <div className="grid min-h-0 flex-1 grid-cols-12 grid-rows-2 gap-3">
        <ChartCard title="Products by category" className="col-span-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={categories.slice(0, 12)} layout="vertical" margin={{ left: 4, right: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ededed" />
              <XAxis type="number" tick={{ fontSize: 10 }} />
              <YAxis dataKey="key" type="category" width={72} tick={{ fontSize: 9 }} />
              <Tooltip contentStyle={{ fontSize: 11 }} />
              <Bar dataKey="count" fill="#3ecf8e" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
        <ChartCard title="Top brands" className="col-span-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={brands.slice(0, 10)}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ededed" />
              <XAxis dataKey="key" tick={{ fontSize: 9 }} interval={0} angle={-20} textAnchor="end" height={50} />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ fontSize: 11 }} />
              <Bar dataKey="count" fill="#171717" opacity={0.75} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
        <ChartCard title="Avg price by category" className="col-span-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={prices}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ededed" />
              <XAxis dataKey="category" tick={{ fontSize: 9 }} interval={0} angle={-15} textAnchor="end" height={48} />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ fontSize: 11 }} />
              <Bar dataKey="avg_price" fill="#054cff" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
        <ChartCard title="Rating distribution" className="col-span-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={ratings}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ededed" />
              <XAxis dataKey="rating" tick={{ fontSize: 10 }} />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ fontSize: 11 }} />
              <Bar dataKey="count" fill="#24b47e" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
        <ChartCard title="Search latency (session)" className="col-span-6">
          <p className="mb-1 text-[10px] text-ink-faint">Session-only — not stored in Elasticsearch</p>
          <ResponsiveContainer width="100%" height="85%">
            <LineChart data={searchLatency}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ededed" />
              <XAxis dataKey="i" hide />
              <YAxis tick={{ fontSize: 10 }} unit="ms" />
              <Tooltip contentStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="ms" stroke="#054cff" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
        <ChartCard title="Indexing throughput (session)" className="col-span-6">
          <p className="mb-1 text-[10px] text-ink-faint">Session-only</p>
          <ResponsiveContainer width="100%" height="85%">
            <LineChart data={indexing}>
              <CartesianGrid strokeDasharray="3 3" stroke="#ededed" />
              <XAxis dataKey="i" hide />
              <YAxis tick={{ fontSize: 10 }} />
              <Tooltip contentStyle={{ fontSize: 11 }} />
              <Line type="monotone" dataKey="dps" stroke="#3ecf8e" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>
    </div>
  );
}

function ChartCard({ title, className, children }) {
  return (
    <div className={`card flex min-h-0 flex-col p-3 ${className || ""}`}>
      <h3 className="mb-1 text-xs font-medium text-ink">{title}</h3>
      <div className="min-h-0 flex-1">{children}</div>
    </div>
  );
}