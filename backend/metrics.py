import time
from collections import deque
from dataclasses import dataclass, field

MAX_HISTORY = 120


@dataclass
class SessionMetrics:
    indexing_throughput: deque = field(default_factory=lambda: deque(maxlen=MAX_HISTORY))
    indexing_docs_over_time: deque = field(default_factory=lambda: deque(maxlen=MAX_HISTORY))
    search_latency: deque = field(default_factory=lambda: deque(maxlen=MAX_HISTORY))
    search_counts: deque = field(default_factory=lambda: deque(maxlen=MAX_HISTORY))
    search_result_counts: deque = field(default_factory=lambda: deque(maxlen=MAX_HISTORY))
    total_searches: int = 0
    total_indexed_session: int = 0
    total_failed_session: int = 0

    def record_indexing_point(self, docs: int, dps: float, failed: int):
        ts = time.time()
        self.indexing_throughput.append({"t": ts, "dps": dps})
        self.indexing_docs_over_time.append({"t": ts, "docs": docs, "failed": failed})
        self.total_indexed_session = docs
        self.total_failed_session = failed

    def record_search(self, took_ms: int, hits: int):
        ts = time.time()
        self.total_searches += 1
        self.search_latency.append({"t": ts, "ms": took_ms})
        self.search_counts.append({"t": ts, "count": self.total_searches})
        self.search_result_counts.append({"t": ts, "hits": hits})

    def indexing_stats(self) -> dict:
        return {
            "throughput": list(self.indexing_throughput),
            "docs_over_time": list(self.indexing_docs_over_time),
            "total_indexed": self.total_indexed_session,
            "total_failed": self.total_failed_session,
        }

    def search_stats(self) -> dict:
        latencies = [p["ms"] for p in self.search_latency]
        avg = sum(latencies) / len(latencies) if latencies else 0
        return {
            "latency": list(self.search_latency),
            "counts": list(self.search_counts),
            "result_counts": list(self.search_result_counts),
            "total_searches": self.total_searches,
            "avg_latency_ms": round(avg, 2),
        }


session_metrics = SessionMetrics()