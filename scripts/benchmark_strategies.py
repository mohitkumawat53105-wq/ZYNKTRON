"""
Experiment 3 — Strategy Benchmark (the comparative evaluation).

Runs the SAME representative prompt set through five routing strategies:

    Strategy        Purpose
    ----------      ------------------------------------------------------
    strong_only     Quality baseline: always the strongest configured target
    cheap_only      Cost baseline: always the cheapest configured target
    random          Basic routing baseline: seeded random choice
    rule_based      Heuristic baseline: keyword classifier + fixed policy
    ml_router       Proposed system: ML classifier + multi-dimensional
                    decision engine + confidence/quality escalation

and measures, for each: total API spend at published list prices, cost
reduction vs the strong-only baseline, average and P95 latency, answer
quality (heuristic rubric and optional LLM judge), classification
accuracy, fallback rate, escalation rate, success rate — plus the
router's OWN inference cost and latency, so savings claims cannot hide
the price of routing itself.

All generation goes through the real providers. Nothing is simulated, and
the report records pricing provenance and caveats next to the numbers.

Usage:
    python scripts/benchmark_strategies.py --max-prompts 25
    python scripts/benchmark_strategies.py --max-prompts 120 --workers 4
    python scripts/benchmark_strategies.py --judge llm          # model-graded quality
    python scripts/benchmark_strategies.py --strategies ml_router,rule_based

The report is written to data/evaluation/experiment3_strategy_benchmark.json
and surfaced by GET /experiments (Experiments + Analytics pages).
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

# Add project root to sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from app.classifiers import MLClassifier, RuleBasedClassifier  # noqa: E402
from app.classifiers.dimensions import analyze_prompt  # noqa: E402
from app.config import settings  # noqa: E402
from app.router import FallbackManager, RoutingEngine, Target  # noqa: E402
from app.router.decision_engine import DecisionEngine  # noqa: E402
from app.router.model_registry import (  # noqa: E402
    build_registry,
    cheapest_profile,
    strongest_profile,
)
from app.schemas import RequestStatus, RoutingMode  # noqa: E402
from app.services import costing  # noqa: E402
from app.services.quality import evaluate_quality_heuristic  # noqa: E402

DATASET_PATH = _PROJECT_ROOT / "data" / "evaluation" / "dataset.json"
DEFAULT_OUT = _PROJECT_ROOT / "data" / "evaluation" / "experiment3_strategy_benchmark.json"

STRATEGY_LABELS = {
    "strong_only": "Strong model only (quality baseline)",
    "cheap_only": "Cheap model only (cost baseline)",
    "random": "Random routing (basic baseline)",
    "rule_based": "Rule-based routing (heuristic baseline)",
    "ml_router": "ML router (proposed: decision engine + escalation)",
}
ALL_STRATEGIES = list(STRATEGY_LABELS)


# ── Helpers ─────────────────────────────────────────────────


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def load_dataset(max_prompts: int, seed: int) -> list[dict]:
    """Representative prompts from the labelled dataset, deterministically sampled."""
    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise SystemExit(f"Dataset at {DATASET_PATH} is empty or malformed.")
    if max_prompts >= len(data):
        return data
    # Stratified by category so every class is represented proportionally.
    by_category: dict[str, list[dict]] = {}
    for item in data:
        by_category.setdefault(str(item.get("category", "general")), []).append(item)
    rng = random.Random(seed)
    for items in by_category.values():
        rng.shuffle(items)
    picked: list[dict] = []
    round_no = 0
    while len(picked) < max_prompts:
        added = False
        for category in sorted(by_category):
            items = by_category[category]
            if round_no < len(items):
                picked.append(items[round_no])
                added = True
                if len(picked) >= max_prompts:
                    break
        if not added:
            break
        round_no += 1
    return picked


def _strong_and_cheap() -> tuple[Target | None, Target | None]:
    profiles = build_registry()
    strong = strongest_profile(profiles)
    cheap = cheapest_profile(profiles)
    strong_t = Target(strong.provider, strong.model) if strong else None
    cheap_t = Target(cheap.provider, cheap.model) if cheap else None
    return strong_t, cheap_t


# ── LLM judge (optional, reported separately) ──────────────

_JUDGE_LOCK = threading.Lock()
_JUDGE_STATE = {"cost_usd": 0.0, "scored": 0, "failed": 0}


def llm_judge(prompt: str, answer: str, category: str) -> int | None:
    """
    Grade an answer 1-5 with an active cloud model.
    Evaluation spend is aggregated separately from strategy spend.
    """
    from app.providers import get_provider

    active = settings.active_providers
    if not active:
        return None
    provider_name = active[0]
    model_name = settings.provider_default_model(provider_name)
    rubric = (
        "You are grading answers. Score 1-5: 5=complete and correct, "
        "4=good with minor gaps, 3=understandable but shallow, "
        "2=major errors or truncated, 1=failed/empty/off-topic. "
        "Reply with ONLY a single digit.\n\n"
        f"Task category: {category}\nPrompt: {prompt[:1500]}\n"
        f"Answer: {answer[:2000]}"
    )
    try:
        provider = get_provider(provider_name, model_name)
        # Reasoning models spend thinking tokens before the digit; an
        # 8-token cap would often produce an empty answer. The prompt still
        # asks for a single digit, so normal models stop almost immediately.
        response = provider.generate(rubric, temperature=0.0, max_tokens=512, top_p=1.0)
    except Exception:
        with _JUDGE_LOCK:
            _JUDGE_STATE["failed"] += 1
        return None

    with _JUDGE_LOCK:
        _JUDGE_STATE["scored"] += 1
        cost = costing.actual_cost_usd(
            response.provider, response.model,
            response.input_tokens, response.output_tokens,
        )
        if cost:
            _JUDGE_STATE["cost_usd"] += cost

    match = re.search(r"[1-5]", response.text or "")
    return int(match.group(0)) if match else None


# ── Per-strategy execution ─────────────────────────────────


def _execute_with_escalation(
    primary: Target,
    fallback: Target | None,
    escalation_target: Target | None,
    prompt: str,
    max_tokens: int,
    category_value: str,
    *,
    quality_gate: bool,
    allow_fallback: bool,
) -> tuple[object, bool, int | None]:
    """
    Run one generation with bounded fallback, then (for the proposed
    system) the same quality-gate escalation the API applies. Returns
    (outcome, escalation_used, quality_score).

    Baseline strategies pass allow_fallback=False so they stay pure
    policies: a failure is recorded as a failure instead of being
    silently rescued by the other model (which would make the baseline
    cost and quality numbers misleading).
    """
    outcome = FallbackManager.execute(
        primary=primary,
        fallback=fallback if allow_fallback else None,
        prompt=prompt,
        max_tokens=max_tokens,
        allow_fallback=allow_fallback,
    )
    escalation_used = False
    quality = None
    if outcome.response is not None:
        quality = evaluate_quality_heuristic(category_value, outcome.response.text)

    if (
        quality_gate
        and settings.QUALITY_ESCALATION_ENABLED
        and not outcome.fallback_used
        and outcome.status == RequestStatus.SUCCESS
        and outcome.response is not None
        and escalation_target is not None
        and escalation_target != primary
        and quality is not None
        and quality < settings.QUALITY_ESCALATION_MIN_SCORE
    ):
        retry = FallbackManager.execute(
            primary=escalation_target,
            fallback=None,
            prompt=prompt,
            max_tokens=max_tokens,
            allow_fallback=False,
        )
        if retry.status == RequestStatus.SUCCESS and retry.response is not None:
            outcome = retry._replace(
                latency_ms=round(outcome.latency_ms + retry.latency_ms, 2),
                escalation_used=True,
            )
            escalation_used = True
            quality = evaluate_quality_heuristic(category_value, retry.response.text)

    return outcome, escalation_used, quality


def select_targets(
    strategy: str,
    item: dict,
    ctx: dict,
    index: int,
) -> tuple[Target, Target | None, Target | None, str | None, float]:
    """
    Choose (primary, fallback, escalation_target, detected_category, router_ms).
    router_ms measures the strategy's own decision overhead.

    `index` is passed explicitly (never read from shared ctx) so concurrent
    workers cannot race on it and the random strategy stays reproducible.
    """
    prompt = item["prompt"]
    start = time.perf_counter()

    if strategy == "strong_only":
        primary = ctx["strong"]
        result = (primary, ctx["cheap"] if ctx["cheap"] != primary else None, None, None)
    elif strategy == "cheap_only":
        primary = ctx["cheap"]
        result = (primary, ctx["strong"] if ctx["strong"] != primary else None, None, None)
    elif strategy == "random":
        rng = random.Random(ctx["seed"] * 1_000_003 + index)
        primary = rng.choice(ctx["targets"])
        others = [t for t in ctx["targets"] if t != primary]
        result = (primary, others[0] if others else None, None, None)
    elif strategy == "rule_based":
        classification = ctx["rule_clf"].classify(prompt)
        decision, fallback = ctx["legacy_router"].decide(
            classification.category, mode=RoutingMode.AUTO
        )
        primary = Target(decision.provider, decision.model)
        escalation = None
        profiles = ctx["profiles"]
        for profile in profiles:
            if (profile.provider, profile.model) != (primary.provider, primary.model):
                if profile.capability_for("general") > 0.7:
                    escalation = Target(profile.provider, profile.model)
                    break
        result = (primary, fallback, escalation, classification.category.value)
    elif strategy == "ml_router":
        classification = ctx["ml_clf"].classify(prompt)
        dimensions = analyze_prompt(prompt, classification)
        classification = classification.model_copy(update={"dimensions": dimensions})
        engine_decision = ctx["decision_engine"].decide(
            classification,
            dimensions,
            mode=RoutingMode.AUTO,
            estimated_input_tokens=dimensions.estimated_tokens,
            max_tokens=ctx["max_tokens"],
        )
        primary = Target(
            engine_decision.decision.provider, engine_decision.decision.model
        )
        result = (
            primary,
            engine_decision.fallback,
            engine_decision.escalation_target,
            classification.category.value,
        )
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    router_ms = (time.perf_counter() - start) * 1000.0
    primary, fallback, escalation, detected = result
    return primary, fallback, escalation, detected, router_ms


def run_strategy(strategy: str, prompts: list[dict], args: argparse.Namespace) -> dict:
    ctx = {
        "seed": args.seed,
        "max_tokens": args.max_tokens,
        "profiles": build_registry(),
        "rule_clf": RuleBasedClassifier(),
        "ml_clf": MLClassifier(),
        "legacy_router": RoutingEngine(),
        "decision_engine": DecisionEngine(db=None),
        "index": 0,
    }
    strong, cheap = _strong_and_cheap()
    ctx["strong"], ctx["cheap"] = strong, cheap
    # Random routing is sampled over every active configured target.
    ctx["targets"] = [
        Target(profile.provider, profile.model) for profile in ctx["profiles"]
    ]
    if not ctx["targets"]:
        raise SystemExit("No configured targets — check .env provider settings.")

    print(f"\n=== {STRATEGY_LABELS[strategy]} on {len(prompts)} prompts ===")

    records: list[dict] = []
    lock = threading.Lock()

    def work(index: int, item: dict) -> None:
        prompt = item["prompt"]
        expected = str(item.get("category", "general"))

        primary, fallback, escalation, detected, router_ms = select_targets(
            strategy, item, ctx, index
        )
        # Pure fixed baselines never retry: their failures must stay visible.
        # Routing policies keep the same bounded fallback the API provides.
        allow_fallback = strategy in ("random", "rule_based", "ml_router")
        outcome, escalation_used, quality = _execute_with_escalation(
            primary,
            fallback,
            escalation,
            prompt,
            args.max_tokens,
            expected,
            quality_gate=(strategy == "ml_router"),
            allow_fallback=allow_fallback,
        )

        text = outcome.response.text if outcome.response else (outcome.error_message or "")
        input_tokens = outcome.response.input_tokens if outcome.response else None
        output_tokens = outcome.response.output_tokens if outcome.response else None
        cost = costing.actual_cost_usd(
            outcome.final_provider, outcome.final_model, input_tokens, output_tokens
        )

        judge_score = None
        if args.judge == "llm" and outcome.status == RequestStatus.SUCCESS:
            judge_score = llm_judge(prompt, text, expected)

        record = {
            "prompt_id": item.get("id", f"p{index}"),
            "category_expected": expected,
            "category_detected": detected,
            "target": f"{outcome.final_provider}:{outcome.final_model}",
            "latency_ms": outcome.latency_ms,
            "router_overhead_ms": round(router_ms, 2),
            "status": outcome.status.value,
            "fallback_used": outcome.fallback_used,
            "escalation_used": escalation_used,
            "quality_score": quality,
            "judge_score": judge_score,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": cost,
            "preview": text[:80].replace("\n", " "),
        }
        with lock:
            records.append(record)

    # All targets are remote cloud endpoints; parallelism overlaps network
    # latency across provider requests.
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(work, i, item) for i, item in enumerate(prompts)]
        for future in futures:
            future.result()

    records.sort(key=lambda r: str(r["prompt_id"]))

    latencies = [r["latency_ms"] for r in records]
    qualities = [r["quality_score"] for r in records if r["quality_score"] is not None]
    judge_scores = [r["judge_score"] for r in records if r["judge_score"] is not None]
    costs = [r["cost_usd"] for r in records if r["cost_usd"] is not None]
    successes = sum(1 for r in records if r["status"] == "success")
    # A failed call has no token spend, so it is not "unpriced". Only a
    # successful call that lacks tokens or a known price is unknown spend.
    unpriced_successes = sum(
        1
        for r in records
        if r["status"] == "success" and r["cost_usd"] is None
    )
    fallbacks = sum(1 for r in records if r["fallback_used"])
    escalations = sum(1 for r in records if r["escalation_used"])
    classified = [r for r in records if r["category_detected"] is not None]
    correct = sum(1 for r in classified if r["category_detected"] == r["category_expected"])
    overheads = [r["router_overhead_ms"] for r in records]
    input_tokens_total = sum(r["input_tokens"] or 0 for r in records)
    output_tokens_total = sum(r["output_tokens"] or 0 for r in records)

    # Sum only successful calls that have both token counts and a known price.
    # Failed calls are known to cost nothing and are included at $0. A
    # successful call missing tokens/price stays excluded rather than imputed;
    # priced_calls/successful_calls is reported so partial coverage is explicit.
    total_cost = (
        round(sum(costs), 6)
        if costs or unpriced_successes == 0
        else None
    )
    summary = {
        "strategy": strategy,
        "label": STRATEGY_LABELS[strategy],
        "sample_count": len(records),
        "successful_calls": successes,
        "failed_calls": len(records) - successes,
        "total_input_tokens": input_tokens_total,
        "total_output_tokens": output_tokens_total,
        "total_cost_usd": total_cost,
        "priced_calls": len(costs),
        "unpriced_calls": unpriced_successes,
        "avg_latency_ms": round(mean(latencies), 2) if latencies else 0.0,
        "median_latency_ms": round(median(latencies), 2) if latencies else 0.0,
        "p95_latency_ms": round(_percentile(latencies, 0.95), 2) if latencies else 0.0,
        "avg_quality_score": round(mean(qualities), 2) if qualities else None,
        "avg_judge_score": round(mean(judge_scores), 2) if judge_scores else None,
        "judge_scored": len(judge_scores),
        "success_rate_pct": round(100.0 * successes / len(records), 2) if records else 0.0,
        "fallback_rate_pct": round(100.0 * fallbacks / len(records), 2) if records else 0.0,
        "escalation_rate_pct": round(100.0 * escalations / len(records), 2) if records else 0.0,
        "classification_accuracy": (
            round(correct / len(classified), 4) if classified else None
        ),
        "router_overhead_avg_ms": round(mean(overheads), 2) if overheads else 0.0,
        "details": records,
    }
    print(
        f"  cost={summary['total_cost_usd']} "
        f"({len(costs)}/{successes} successful priced) "
        f"avg_lat={summary['avg_latency_ms']}ms "
        f"p95={summary['p95_latency_ms']}ms quality={summary['avg_quality_score']} "
        f"judge={summary['avg_judge_score']} acc={summary['classification_accuracy']} "
        f"fallback={summary['fallback_rate_pct']}% esc={summary['escalation_rate_pct']}%"
    )
    return summary


# ── Report assembly ────────────────────────────────────────


def build_report(summaries: list[dict], prompts: list[dict], args: argparse.Namespace) -> dict:
    strong_summary = next((s for s in summaries if s["strategy"] == "strong_only"), None)
    strong_cost = strong_summary["total_cost_usd"] if strong_summary else None
    strong_success = strong_summary["success_rate_pct"] if strong_summary else None

    for summary in summaries:
        cost = summary["total_cost_usd"]
        costs_complete = summary.get("unpriced_calls", 0) == 0
        strong_complete = bool(
            strong_summary and strong_summary.get("unpriced_calls", 0) == 0
        )
        # A cheaper run that fails calls is not a saving; require a comparable
        # success rate (within 5 percentage points of strong_only).
        success_comparable = bool(
            strong_success is not None
            and summary["success_rate_pct"] >= strong_success - 5.0
        )
        if (
            costs_complete
            and strong_complete
            and success_comparable
            and cost is not None
            and strong_cost
        ):
            summary["cost_reduction_pct_vs_strong"] = round(
                100.0 * (strong_cost - cost) / strong_cost, 2
            )
        else:
            summary["cost_reduction_pct_vs_strong"] = None

    profiles = build_registry()
    pricing = [
        {
            "target": p.key,
            "cost_in_usd_per_mtok": p.cost_in_per_mtok,
            "cost_out_usd_per_mtok": p.cost_out_per_mtok,
            "source": p.cost_source,
        }
        for p in profiles
    ]

    caveats = [
        "Spend uses published list prices (see pricing table). NVIDIA's hosted "
        "NIM catalog does not publish per-token prices (free credit allowance), "
        "so its targets are unpriced and spend is withheld rather than imputed "
        "unless the operator supplies an explicit price override; published "
        "vendor prices are list-price estimates, not invoices.",
        f"Quality is scored with the shared 1-5 heuristic"
        + (
            " AND an LLM judge (see avg_judge_score)."
            if args.judge == "llm"
            else " (heuristic only; pass --judge llm for model-graded scores)."
        ),
        "Quality averages cover successful answers only — read them together "
        "with success_rate_pct; a strategy that fails hard questions can look "
        "better on quality than it is.",
        "strong_only and cheap_only run as pure fixed policies (no fallback), "
        "so their failures are recorded, not rescued by the other model. The "
        "routing strategies keep the API's bounded single-retry fallback.",
        f"Sample size: {len(prompts)} prompts from data/evaluation/dataset.json "
        "— rerun with --max-prompts 500+ for publication-grade intervals.",
        "Total cost sums priced successful calls plus $0 for failed calls "
        "(no tokens, no charge). Successful calls without tokens or a known "
        "price are excluded, never imputed — unpriced_calls counts them, and "
        "cost_reduction_pct_vs_strong is withheld unless every strategy's "
        "successful calls are priced.",
        "Cost reduction is withheld when a strategy's success rate is more "
        "than 5 percentage points below strong_only; a cheaper run that fails "
        "calls is not a saving.",
        "The router's own inference runs locally (TF-IDF + logistic regression): "
        "$0 API cost, with measured per-request latency in "
        "router_overhead_avg_ms. It is NOT free in wall-clock time.",
        "Classification accuracy measures category prediction only; routing "
        "effectiveness is judged by answer quality and cost together.",
    ]
    failed = [s for s in summaries if s["success_rate_pct"] < 50.0]
    if failed:
        caveats.append(
            "These strategies failed most calls in this run: "
            + ", ".join(f"{s['strategy']} ({s['success_rate_pct']}%)" for s in failed)
            + ". Read the error details before drawing routing conclusions; "
            "provider outages and rate limits can dominate the comparison."
        )
    if strong_summary and strong_summary["strategy"] and len(build_registry()) < 2:
        caveats.append(
            "Only one target was configured for this run — strategies are "
            "not meaningfully distinct. Configure additional models or a "
            "second provider and rerun."
        )

    return {
        "experiment": "Experiment 3 - Strategy Benchmark",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "benchmark_prompts_count": len(prompts),
        "strategy_count": len(summaries),
        "total_evaluations": sum(s["sample_count"] for s in summaries),
        "dataset": {
            "path": "data/evaluation/dataset.json",
            "sampled_from": 120,
            "seed": args.seed,
        },
        "judge": args.judge,
        "run_config": {
            "strategies": [s["strategy"] for s in summaries],
            "workers": args.workers,
            "max_tokens": args.max_tokens,
            "seed": args.seed,
            "judge": args.judge,
        },
        "evaluation_spend_usd": (
            round(_JUDGE_STATE["cost_usd"], 6) if args.judge == "llm" else None
        ),
        "router_inference": {
            "cost_usd": 0.0,
            "note": "TF-IDF + logistic regression runs locally on CPU: no API "
            "charge. Per-request wall-clock cost is measured and reported as "
            "router_overhead_avg_ms per strategy.",
        },
        "cost_basis": "published list prices per 1M tokens (see pricing table)",
        "pricing": pricing,
        "strategies": summaries,
        "hardware_environment": {
            "deployment": "cloud-only",
            "active_providers": ", ".join(settings.active_providers) or "none",
            "routing_targets": ", ".join(p.key for p in profiles),
        },
        "caveats": caveats,
    }


def print_summary_table(report: dict) -> None:
    headers = ["Strategy", "Cost($)", "vs strong", "Avg lat", "P95", "Quality", "Judge", "Acc", "Fb%", "Esc%"]
    rows = []
    for s in report["strategies"]:
        rows.append([
            s["strategy"],
            f"{s['total_cost_usd']:.6f}" if s["total_cost_usd"] is not None else "n/a",
            f"{s['cost_reduction_pct_vs_strong']:.1f}%" if s["cost_reduction_pct_vs_strong"] is not None else "n/a",
            f"{s['avg_latency_ms']:.0f}ms",
            f"{s['p95_latency_ms']:.0f}ms",
            f"{s['avg_quality_score']:.2f}" if s["avg_quality_score"] is not None else "n/a",
            f"{s['avg_judge_score']:.2f}" if s["avg_judge_score"] is not None else "-",
            f"{s['classification_accuracy']:.2f}" if s["classification_accuracy"] is not None else "-",
            f"{s['fallback_rate_pct']:.0f}",
            f"{s['escalation_rate_pct']:.0f}",
        ])
    widths = [max(len(headers[i]), *(len(r[i]) for r in rows)) for i in range(len(headers))]
    line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    print("\n" + "=" * len(line))
    print(" EXPERIMENT 3 — STRATEGY BENCHMARK SUMMARY")
    print("=" * len(line))
    print(line)
    for r in rows:
        print("  ".join(r[i].ljust(widths[i]) for i in range(len(r))))


def main() -> None:
    parser = argparse.ArgumentParser(description="Five-strategy routing benchmark.")
    parser.add_argument("--max-prompts", type=int, default=25,
                        help="Prompts to run per strategy (dataset has 120).")
    parser.add_argument("--strategies", type=str, default=",".join(ALL_STRATEGIES),
                        help="Comma-separated subset of: " + ",".join(ALL_STRATEGIES))
    parser.add_argument("--workers", type=int, default=3,
                        help="Concurrent requests per strategy.")
    parser.add_argument("--judge", choices=["heuristic", "llm", "none"], default="heuristic",
                        help="Quality scoring: shared heuristic, LLM judge, or skip.")
    parser.add_argument("--max-tokens", type=int, default=512,
                        help="Output budget per benchmark call. Reasoning models "
                             "consume part of this on thinking; below ~256 they "
                             "may return no answer text at all.")
    parser.add_argument("--seed", type=int, default=42,
                        help="Seed for sampling and the random strategy.")
    parser.add_argument("--out", type=str, default=str(DEFAULT_OUT))
    args = parser.parse_args()

    strategies = [s.strip() for s in args.strategies.split(",") if s.strip()]
    unknown = [s for s in strategies if s not in ALL_STRATEGIES]
    if unknown:
        raise SystemExit(f"Unknown strategies: {unknown}. Choose from {ALL_STRATEGIES}")
    if args.judge == "none":
        args.judge = "heuristic"  # quality always measured; judge flag only adds llm

    prompts = load_dataset(args.max_prompts, args.seed)
    print(f"Dataset: {len(prompts)} prompts (of 120), seed={args.seed}, "
          f"judge={args.judge}, workers={args.workers}")
    strong, cheap = _strong_and_cheap()
    print(f"Strong target: {strong}   Cheap target: {cheap}")

    started = time.perf_counter()
    summaries = [run_strategy(s, prompts, args) for s in strategies]
    elapsed = time.perf_counter() - started

    report = build_report(summaries, prompts, args)
    report["wall_clock_seconds"] = round(elapsed, 1)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print_summary_table(report)
    if args.judge == "llm":
        print(f"\nEvaluation spend (LLM judge): ${_JUDGE_STATE['cost_usd']:.6f} "
              f"({ _JUDGE_STATE['scored'] } scored, {_JUDGE_STATE['failed']} failed)")
    print(f"\nWall clock: {elapsed:.1f}s")
    print(f"Saved strategy benchmark to: {out_path}")


if __name__ == "__main__":
    main()
