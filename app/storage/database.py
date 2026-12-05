"""
SQLite Database Repository for Request History and Observability Analytics.

Stores request metadata (and optionally prompt text for a local demo) to track
routing performance, fallbacks, latencies, and category distributions.
"""

from __future__ import annotations

import math
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median
from typing import Any

from app.config import settings
from app.schemas import (
    AnalyticsResponse,
    DailyMetrics,
    HistoryRecord,
    LatencySummary,
)


def _percentile(values: list[float], fraction: float) -> float:
    """Linear-interpolated percentile without requiring numpy."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[int(position)]
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def _latency_summary(values: list[float]) -> LatencySummary:
    if not values:
        return LatencySummary()
    return LatencySummary(
        count=len(values),
        average_ms=round(mean(values), 2),
        median_ms=round(median(values), 2),
        p90_ms=round(_percentile(values, 0.90), 2),
        p95_ms=round(_percentile(values, 0.95), 2),
    )


class DatabaseRepository:
    """Manages SQLite persistence for requests and analytics."""

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or settings.DATABASE_PATH
        self._ensure_db_dir()
        self.init_db()

    def _ensure_db_dir(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """Create the requests table and apply additive migrations."""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS requests (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    category TEXT NOT NULL,
                    classifier_version TEXT NOT NULL,
                    routing_mode TEXT NOT NULL,
                    selected_provider TEXT NOT NULL,
                    selected_model TEXT NOT NULL,
                    final_provider TEXT NOT NULL,
                    final_model TEXT NOT NULL,
                    routing_reason TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    status TEXT NOT NULL,
                    fallback_used INTEGER NOT NULL,
                    error_type TEXT,
                    input_tokens INTEGER,
                    output_tokens INTEGER,
                    classification_confidence REAL,
                    prompt TEXT
                )
            """)
            self._migrate_columns(conn)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_created_at ON requests(created_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_category ON requests(category)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_requests_final_provider ON requests(final_provider)")
            conn.commit()

    @staticmethod
    def _migrate_columns(conn: sqlite3.Connection):
        """Add columns introduced after the original schema, if needed."""
        existing = {row["name"] for row in conn.execute("PRAGMA table_info(requests)")}
        additions = {
            "input_tokens": "INTEGER",
            "output_tokens": "INTEGER",
            "classification_confidence": "REAL",
            "prompt": "TEXT",
            # Decision-engine observability + list-price cost accounting.
            "cost_usd": "REAL",
            "estimated_cost_usd": "REAL",
            "baseline_cost_usd": "REAL",
            "routing_overhead_ms": "REAL",
            "escalation_used": "INTEGER",
        }
        for column, sql_type in additions.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE requests ADD COLUMN {column} {sql_type}")

    def save_request(self, record: dict[str, Any]):
        """Persist request execution metadata."""
        prompt = record.get("prompt") if settings.STORE_PROMPTS else None
        if prompt is not None:
            prompt = str(prompt)[: settings.MAX_PROMPT_LENGTH]

        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO requests (
                    id, created_at, category, classifier_version, routing_mode,
                    selected_provider, selected_model, final_provider, final_model,
                    routing_reason, latency_ms, status, fallback_used, error_type,
                    input_tokens, output_tokens, classification_confidence, prompt,
                    cost_usd, estimated_cost_usd, baseline_cost_usd,
                    routing_overhead_ms, escalation_used
                ) VALUES (
                    :id, :created_at, :category, :classifier_version, :routing_mode,
                    :selected_provider, :selected_model, :final_provider, :final_model,
                    :routing_reason, :latency_ms, :status, :fallback_used, :error_type,
                    :input_tokens, :output_tokens, :classification_confidence, :prompt,
                    :cost_usd, :estimated_cost_usd, :baseline_cost_usd,
                    :routing_overhead_ms, :escalation_used
                )
                """,
                {
                    "id": record["id"],
                    "created_at": record["created_at"],
                    "category": str(record["category"]),
                    "classifier_version": record["classifier_version"],
                    "routing_mode": str(record["routing_mode"]),
                    "selected_provider": record["selected_provider"],
                    "selected_model": record["selected_model"],
                    "final_provider": record["final_provider"],
                    "final_model": record["final_model"],
                    "routing_reason": record["routing_reason"],
                    "latency_ms": float(record["latency_ms"]),
                    "status": str(record["status"]),
                    "fallback_used": 1 if record.get("fallback_used") else 0,
                    "error_type": record.get("error_type"),
                    "input_tokens": record.get("input_tokens"),
                    "output_tokens": record.get("output_tokens"),
                    "classification_confidence": record.get("classification_confidence"),
                    "prompt": prompt,
                    "cost_usd": record.get("cost_usd"),
                    "estimated_cost_usd": record.get("estimated_cost_usd"),
                    "baseline_cost_usd": record.get("baseline_cost_usd"),
                    "routing_overhead_ms": record.get("routing_overhead_ms"),
                    "escalation_used": 1 if record.get("escalation_used") else 0,
                },
            )
            conn.commit()

    @staticmethod
    def _build_filters(
        *,
        search: str | None = None,
        category: str | None = None,
        provider: str | None = None,
        status: str | None = None,
        mode: str | None = None,
    ) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if search and search.strip():
            needle = f"%{search.strip()}%"
            clauses.append(
                "("
                "id LIKE ? OR category LIKE ? OR selected_model LIKE ? OR "
                "final_model LIKE ? OR routing_reason LIKE ? OR prompt LIKE ?"
                ")"
            )
            params.extend([needle] * 6)
        if category:
            clauses.append("category = ?")
            params.append(category)
        if provider:
            clauses.append("final_provider = ?")
            params.append(provider)
        if status:
            clauses.append("status = ?")
            params.append(status)
        if mode:
            clauses.append("routing_mode = ?")
            params.append(mode)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return where, params

    def get_history(
        self,
        limit: int = 20,
        offset: int = 0,
        *,
        search: str | None = None,
        category: str | None = None,
        provider: str | None = None,
        status: str | None = None,
        mode: str | None = None,
    ) -> list[HistoryRecord]:
        """Fetch recent requests with optional filtering and pagination."""
        where, params = self._build_filters(
            search=search,
            category=category,
            provider=provider,
            status=status,
            mode=mode,
        )
        with self._get_connection() as conn:
            cursor = conn.execute(
                f"""
                SELECT id, created_at, category, classifier_version, routing_mode,
                       selected_provider, selected_model, final_provider, final_model,
                       routing_reason, latency_ms, status, fallback_used, error_type,
                       input_tokens, output_tokens, classification_confidence, prompt
                FROM requests
                {where}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            )
            rows = cursor.fetchall()

        return [
            HistoryRecord(
                id=row["id"],
                created_at=row["created_at"],
                category=row["category"],
                classifier_version=row["classifier_version"],
                routing_mode=row["routing_mode"],
                selected_provider=row["selected_provider"],
                selected_model=row["selected_model"],
                final_provider=row["final_provider"],
                final_model=row["final_model"],
                routing_reason=row["routing_reason"],
                latency_ms=row["latency_ms"],
                status=row["status"],
                fallback_used=bool(row["fallback_used"]),
                error_type=row["error_type"],
                input_tokens=row["input_tokens"],
                output_tokens=row["output_tokens"],
                classification_confidence=row["classification_confidence"],
                prompt=row["prompt"] if settings.STORE_PROMPTS else None,
            )
            for row in rows
        ]

    def get_total_count(
        self,
        *,
        search: str | None = None,
        category: str | None = None,
        provider: str | None = None,
        status: str | None = None,
        mode: str | None = None,
    ) -> int:
        """Total number of matching requests in the database."""
        where, params = self._build_filters(
            search=search,
            category=category,
            provider=provider,
            status=status,
            mode=mode,
        )
        with self._get_connection() as conn:
            cursor = conn.execute(f"SELECT COUNT(*) FROM requests {where}", params)
            return cursor.fetchone()[0]

    def get_analytics(self, days: int = 30) -> AnalyticsResponse:
        """Calculate aggregate performance, token, spend, and time-series metrics."""
        days = max(1, min(days, 365))
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT category, final_model, final_provider, routing_mode,
                       status, fallback_used, latency_ms, created_at, error_type,
                       input_tokens, output_tokens, cost_usd, estimated_cost_usd,
                       baseline_cost_usd, routing_overhead_ms, escalation_used
                FROM requests
            """)
            rows = cursor.fetchall()

        total = len(rows)
        today = datetime.now(timezone.utc).date()
        start_day = today - timedelta(days=days - 1)
        empty_daily = [
            DailyMetrics(date=(start_day + timedelta(days=offset)).isoformat())
            for offset in range(days)
        ]

        if total == 0:
            return AnalyticsResponse(days=days, requests_by_day=empty_daily)

        successful = sum(1 for r in rows if r["status"] == "success")
        failed = total - successful
        success_rate = round(successful / total, 4)

        successful_rows = [r for r in rows if r["status"] == "success"]
        latencies = [float(r["latency_ms"]) for r in successful_rows]
        avg_latency = round(mean(latencies), 2) if latencies else 0.0
        med_latency = round(median(latencies), 2) if latencies else 0.0
        p50 = round(_percentile(latencies, 0.50), 2) if latencies else 0.0
        p90 = round(_percentile(latencies, 0.90), 2) if latencies else 0.0
        p95 = round(_percentile(latencies, 0.95), 2) if latencies else 0.0

        by_cat: dict[str, int] = {}
        by_model: dict[str, int] = {}
        by_prov: dict[str, int] = {}
        auto_vs_man: dict[str, int] = {}
        error_breakdown: dict[str, int] = {}
        latencies_by_provider: dict[str, list[float]] = {}
        latencies_by_model: dict[str, list[float]] = {}
        fallback_cnt = 0
        total_input_tokens = 0
        total_output_tokens = 0
        last_request_at: str | None = None

        for r in rows:
            cat = r["category"]
            by_cat[cat] = by_cat.get(cat, 0) + 1

            mod = r["final_model"]
            by_model[mod] = by_model.get(mod, 0) + 1

            prov = r["final_provider"]
            by_prov[prov] = by_prov.get(prov, 0) + 1

            mode = r["routing_mode"]
            auto_vs_man[mode] = auto_vs_man.get(mode, 0) + 1

            if r["fallback_used"]:
                fallback_cnt += 1

            if r["error_type"]:
                error_breakdown[r["error_type"]] = error_breakdown.get(r["error_type"], 0) + 1

            total_input_tokens += int(r["input_tokens"] or 0)
            total_output_tokens += int(r["output_tokens"] or 0)

            if last_request_at is None or r["created_at"] > last_request_at:
                last_request_at = r["created_at"]

            if r["status"] == "success":
                value = float(r["latency_ms"])
                latencies_by_provider.setdefault(prov, []).append(value)
                latencies_by_model.setdefault(mod, []).append(value)

        # Daily series for the requested window, including empty days.
        daily: dict[str, dict[str, float | int]] = {}
        for offset in range(days):
            day = (start_day + timedelta(days=offset)).isoformat()
            daily[day] = {
                "total": 0,
                "success": 0,
                "failure": 0,
                "fallback": 0,
                "latency_total": 0.0,
                "latency_count": 0,
            }

        for r in rows:
            day = str(r["created_at"])[:10]
            if day not in daily:
                continue
            bucket = daily[day]
            bucket["total"] += 1
            if r["status"] == "success":
                bucket["success"] += 1
                bucket["latency_total"] += float(r["latency_ms"])
                bucket["latency_count"] += 1
            else:
                bucket["failure"] += 1
            if r["fallback_used"]:
                bucket["fallback"] += 1

        requests_by_day = [
            DailyMetrics(
                date=day,
                total=int(bucket["total"]),
                success=int(bucket["success"]),
                failure=int(bucket["failure"]),
                fallback=int(bucket["fallback"]),
                average_latency_ms=round(
                    float(bucket["latency_total"]) / int(bucket["latency_count"]), 2
                ) if int(bucket["latency_count"]) else 0.0,
            )
            for day, bucket in daily.items()
        ]

        fallback_rate = round(fallback_cnt / total, 4)

        # ── Expenditure at published list prices ────────────
        # actual = provider-reported tokens x price; estimated = pre-generation
        # upper bound; baseline = same tokens at the strongest target. Rows
        # without tokens or without a known price stay None (never imputed).
        actual_spend: list[float] = [v for v in (r["cost_usd"] for r in rows) if v is not None]
        estimated_spend: list[float] = [
            v for v in (r["estimated_cost_usd"] for r in rows) if v is not None
        ]
        baseline_spend: list[float] = [
            v for v in (r["baseline_cost_usd"] for r in rows) if v is not None
        ]
        # A request is "priced" when it succeeded and produced tokens; only
        # then does missing money mean missing price data.
        successful_unpriced = sum(
            1
            for r in rows
            if r["status"] == "success" and r["cost_usd"] is None
        )
        pricing_complete = successful_unpriced == 0

        spend_by_model: dict[str, float] = {}
        for r in rows:
            if r["cost_usd"] is not None:
                key = str(r["final_model"])
                spend_by_model[key] = round(spend_by_model.get(key, 0.0) + float(r["cost_usd"]), 8)

        actual_total = round(sum(actual_spend), 6) if actual_spend else None
        estimated_total = round(sum(estimated_spend), 6) if estimated_spend else None
        baseline_total = round(sum(baseline_spend), 6) if baseline_spend else None
        savings_usd: float | None = None
        savings_pct: float | None = None
        if (
            actual_total is not None
            and baseline_total is not None
            and pricing_complete
            and baseline_total > 0
        ):
            savings_usd = round(baseline_total - actual_total, 6)
            savings_pct = round(savings_usd / baseline_total, 4)

        # ── Router overhead and escalation ───────────────────
        overheads = [
            float(r["routing_overhead_ms"])
            for r in rows
            if r["routing_overhead_ms"] is not None
        ]
        router_overhead = round(mean(overheads), 2) if overheads else None
        escalation_cnt = sum(1 for r in rows if r["escalation_used"])
        escalation_rate = round(escalation_cnt / total, 4)

        return AnalyticsResponse(
            total_requests=total,
            successful_requests=successful,
            failed_requests=failed,
            success_rate=success_rate,
            average_latency_ms=avg_latency,
            median_latency_ms=med_latency,
            latency_p50_ms=p50,
            latency_p90_ms=p90,
            latency_p95_ms=p95,
            requests_by_category=by_cat,
            requests_by_model=by_model,
            requests_by_provider=by_prov,
            fallback_count=fallback_cnt,
            fallback_rate=fallback_rate,
            auto_vs_manual=auto_vs_man,
            error_breakdown=error_breakdown,
            latency_by_provider={
                key: _latency_summary(values)
                for key, values in sorted(latencies_by_provider.items())
            },
            latency_by_model={
                key: _latency_summary(values)
                for key, values in sorted(latencies_by_model.items())
            },
            requests_by_day=requests_by_day,
            total_input_tokens=total_input_tokens,
            total_output_tokens=total_output_tokens,
            last_request_at=last_request_at,
            days=days,
            actual_spend_usd=actual_total,
            estimated_spend_usd=estimated_total,
            baseline_spend_usd=baseline_total,
            savings_usd=savings_usd,
            savings_pct=savings_pct,
            spend_by_model=spend_by_model,
            pricing_complete=pricing_complete,
            unpriced_requests=successful_unpriced,
            router_avg_overhead_ms=router_overhead,
            escalation_count=escalation_cnt,
            escalation_rate=escalation_rate,
        )

    def latency_priors(self) -> dict[str, float]:
        """
        Median success latency per 'provider:model' from the request log.

        Feeds the decision engine's latency score with measured data instead
        of priors. Empty dict before any traffic has been recorded.
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT final_provider, final_model, latency_ms
                FROM requests
                WHERE status = 'success'
                """
            )
            rows = cursor.fetchall()

        grouped: dict[str, list[float]] = {}
        for row in rows:
            key = f"{row['final_provider']}:{row['final_model']}"
            grouped.setdefault(key, []).append(float(row["latency_ms"]))

        return {key: round(median(values), 2) for key, values in grouped.items()}

    def clear(self):
        """Clear all records (used for test isolation)."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM requests")
            conn.commit()


# Default singleton instance
db_repository = DatabaseRepository()
