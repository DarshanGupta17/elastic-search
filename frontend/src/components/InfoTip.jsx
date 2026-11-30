import { Info } from "lucide-react";

const TIPS = {
  index: "An index is a collection of documents in Elasticsearch, similar to a database table.",
  document: "A document is a JSON object stored in an index — here, one product.",
  inverted: "An inverted index maps each token to the document IDs that contain it — how full-text search stays fast.",
  analyzer: "Analyzers break text into tokens (often lowercased) before indexing and querying.",
  shard: "Shards split an index across Lucene segments for scale; each primary shard is a self-contained index.",
  replica: "Replicas copy primary shards for read scaling. On a single node they do not provide failover HA.",
  score: "Elasticsearch ranks hits with relevance scoring (_score) based on term statistics and boosts.",
  fuzzy: "Fuzzy search tolerates typos by matching similar terms within an edit distance.",
  aggregation: "Aggregations summarize data (counts, averages, histograms) without returning every document.",
  health: "Cluster health: green (all ok), yellow (replicas unassigned), red (primary shards missing).",
};

export function InfoTip({ id, className = "" }) {
  const text = TIPS[id];
  if (!text) return null;
  return (
    <span className={`group relative inline-flex ${className}`}>
      <Info className="h-3.5 w-3.5 text-ink-faint" />
      <span className="pointer-events-none absolute bottom-full left-1/2 z-50 mb-1 hidden w-56 -translate-x-1/2 rounded-btn border border-hairline bg-canvas p-2 text-[11px] leading-snug text-ink-mute shadow-float group-hover:block">
        {text}
      </span>
    </span>
  );
}