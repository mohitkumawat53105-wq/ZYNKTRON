"""
Experiment 2 — Routing Evaluation.

Compares three routing strategies using the exact same prompt benchmark set:
1. Baseline: Fixed Single-Model Routing (every request to the strongest
   configured cloud target).
2. Rule-Based Routing: Automatic routing driven by keyword/regex task classification.
3. ML-Based Routing: Automatic routing driven by TF-IDF + Logistic Regression.

Requires at least one active cloud provider (key configured and provider
enabled; see .env.example). Everything runs against the real cloud targets.

Measures:
- Mean and Median Latency (ms)
- Success Rate (%)
- Fallback Frequency (%)
- Response Quality (1–5 rubric evaluation)
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from statistics import mean, median

# Add project root to sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from app.classifiers import MLClassifier, RuleBasedClassifier
from app.config import settings
from app.router import FallbackManager, RoutingEngine, Target
from app.router.model_registry import build_registry, strongest_profile
from app.schemas import RequestStatus, RoutingMode
from app.services.quality import evaluate_quality_heuristic

BENCHMARK_PROMPTS = [
    # Coding
    {"id": "code_1", "category": "coding", "prompt": "Write a Python function to check if a word is a palindrome."},
    {"id": "code_2", "category": "coding", "prompt": "Explain the difference between let, const, and var in JavaScript with examples."},
    {"id": "code_3", "category": "coding", "prompt": "Write a SQL query to select the top 5 highest-spending customers from an orders table."},

    # Math
    {"id": "math_1", "category": "math", "prompt": "Solve for x: 4x - 7 = 21."},
    {"id": "math_2", "category": "math", "prompt": "What is the derivative of f(x) = 3x^3 - 5x + 2?"},
    {"id": "math_3", "category": "math", "prompt": "Calculate the probability of drawing an ace from a standard 52-card deck."},

    # Reasoning
    {"id": "reas_1", "category": "reasoning", "prompt": "Compare and contrast synchronous and asynchronous programming paradigms."},
    {"id": "reas_2", "category": "reasoning", "prompt": "Evaluate the trade-offs of using monolithic vs microservices architecture."},
    {"id": "reas_3", "category": "reasoning", "prompt": "Explain why correlation does not imply causation with a clear example."},

    # Summarization
    {"id": "summ_1", "category": "summarization", "prompt": "Summarize the water cycle in 3 clear bullet points."},
    {"id": "summ_2", "category": "summarization", "prompt": "Give a brief 2-sentence executive summary of the theory of plate tectonics."},
    {"id": "summ_3", "category": "summarization", "prompt": "In a nutshell, explain how solar panels generate electricity."},

    # General Knowledge
    {"id": "gen_1", "category": "general", "prompt": "What is the capital city of Japan?"},
    {"id": "gen_2", "category": "general", "prompt": "Who is credited with discovering gravity and what is the famous anecdote?"},
    {"id": "gen_3", "category": "general", "prompt": "What are the three primary states of matter?"},
]


def run_configuration(config_name: str, routing_strategy: str, prompts: list[dict]) -> dict:
    """Execute the benchmark suite under a specific configuration."""
    print(f"\nRunning Configuration: {config_name} ({routing_strategy}) on {len(prompts)} prompts...")

    rule_clf = RuleBasedClassifier()
    ml_clf = MLClassifier()
    router = RoutingEngine()

    results = []
    latencies = []
    qualities = []
    fallbacks = 0
    successes = 0

    profiles = build_registry()
    if not profiles:
        raise SystemExit(
            "No active cloud targets. Configure and enable at least one provider "
            "(CLOUD_API_KEY + CLOUD_ENABLED, or GROQ_API_KEY + GROQ_ENABLED)."
        )

    # Fixed baseline target: the strongest configured cloud model. The
    # fallback is the next strongest distinct target so a provider outage
    # does not turn every sample into a failure.
    fixed_profile = strongest_profile(profiles)
    assert fixed_profile is not None
    fixed_target = Target(provider=fixed_profile.provider, model=fixed_profile.model)
    distinct = [p for p in profiles if p.key != fixed_profile.key]
    fixed_fallback_profile = strongest_profile(distinct)
    fixed_fallback = (
        Target(provider=fixed_fallback_profile.provider, model=fixed_fallback_profile.model)
        if fixed_fallback_profile
        else None
    )

    for item in prompts:
        p = item["prompt"]
        cat_expected = item["category"]

        if routing_strategy == "fixed":
            # Strategy 1: Fixed single-model baseline
            primary = fixed_target
            fallback = fixed_fallback
            dec_reason = "Fixed baseline model"
            cat_detected = cat_expected

        elif routing_strategy == "rule_based":
            # Strategy 2: Rule-based routing
            cls_res = rule_clf.classify(p)
            cat_detected = cls_res.category.value
            decision, fallback = router.decide(cls_res.category, mode=RoutingMode.AUTO)
            primary = Target(provider=decision.provider, model=decision.model)
            dec_reason = decision.reason

        elif routing_strategy == "ml_based":
            # Strategy 3: ML-based routing
            cls_res = ml_clf.classify(p)
            cat_detected = cls_res.category.value
            decision, fallback = router.decide(cls_res.category, mode=RoutingMode.AUTO)
            primary = Target(provider=decision.provider, model=decision.model)
            dec_reason = decision.reason
        else:
            raise ValueError(f"Unknown strategy: {routing_strategy}")

        # Execute generation
        outcome = FallbackManager.execute(
            primary=primary,
            fallback=fallback,
            prompt=p,
            max_tokens=64,
            allow_fallback=True,
        )

        resp_text = outcome.response.text if outcome.response else (outcome.error_message or "")
        quality_score = evaluate_quality_heuristic(cat_expected, resp_text)

        latencies.append(outcome.latency_ms)
        qualities.append(quality_score)
        if outcome.status == RequestStatus.SUCCESS:
            successes += 1
        if outcome.fallback_used:
            fallbacks += 1

        results.append({
            "prompt_id": item["id"],
            "category_expected": cat_expected,
            "category_detected": cat_detected,
            "target": f"{outcome.final_provider}:{outcome.final_model}",
            "latency_ms": outcome.latency_ms,
            "status": outcome.status.value,
            "fallback_used": outcome.fallback_used,
            "quality_score": quality_score,
            "preview": resp_text[:80].replace("\n", " "),
        })

    avg_lat = round(mean(latencies), 2)
    med_lat = round(median(latencies), 2)
    avg_qual = round(mean(qualities), 2)
    success_rate = round(successes / len(prompts), 4) * 100
    fallback_rate = round(fallbacks / len(prompts), 4) * 100

    print(f"  -> Mean Latency:    {avg_lat} ms")
    print(f"  -> Median Latency:  {med_lat} ms")
    print(f"  -> Avg Quality:     {avg_qual}/5.0")
    print(f"  -> Success Rate:    {success_rate:.1f}%")
    print(f"  -> Fallback Rate:   {fallback_rate:.1f}%")

    return {
        "configuration": config_name,
        "strategy": routing_strategy,
        "sample_count": len(prompts),
        "mean_latency_ms": avg_lat,
        "median_latency_ms": med_lat,
        "avg_quality_score": avg_qual,
        "success_rate_pct": success_rate,
        "fallback_rate_pct": fallback_rate,
        "details": results,
    }


def run_experiment_2(quick: bool = True):
    print("=" * 70)
    print(" EXPERIMENT 2: ROUTING EVALUATION (FIXED vs RULE-BASED vs ML)")
    print("=" * 70)

    # If quick: 1 prompt per category (5 diverse prompts)
    if quick:
        test_prompts = [
            BENCHMARK_PROMPTS[0],  # coding
            BENCHMARK_PROMPTS[3],  # math
            BENCHMARK_PROMPTS[6],  # reasoning
            BENCHMARK_PROMPTS[9],  # summarization
            BENCHMARK_PROMPTS[12], # general
        ]
        print(f"Mode: Fast Empirical Run ({len(test_prompts)} prompts across 5 categories)")
    else:
        test_prompts = BENCHMARK_PROMPTS
        print(f"Mode: Full Suite ({len(test_prompts)} prompts across 5 categories)")

    # Run the three configurations
    baseline_res = run_configuration("Config 1: Fixed Baseline", "fixed", test_prompts)
    rule_res = run_configuration("Config 2: Rule-Based Routing", "rule_based", test_prompts)
    ml_res = run_configuration("Config 3: ML-Based Routing", "ml_based", test_prompts)

    profiles = build_registry()
    report = {
        "experiment": "Experiment 2 - Routing Evaluation",
        "benchmark_prompts_count": len(test_prompts),
        "hardware_environment": {
            "deployment": "cloud-only",
            "active_providers": ", ".join(settings.active_providers) or "none",
            "routing_targets": ", ".join(p.key for p in profiles),
            "fixed_baseline": (
                f"{strongest_profile(profiles).provider}:{strongest_profile(profiles).model}"
                if profiles and strongest_profile(profiles)
                else "n/a"
            ),
        },
        "configurations": [baseline_res, rule_res, ml_res],
    }

    out_file = _PROJECT_ROOT / "data" / "evaluation" / "experiment2_routing_report.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n" + "=" * 70)
    print(" EXPERIMENT 2 COMPARATIVE SUMMARY")
    print("=" * 70)
    import pandas as pd
    summary_df = pd.DataFrame([
        {
            "Configuration": c["configuration"],
            "Mean Latency (ms)": c["mean_latency_ms"],
            "Median Latency (ms)": c["median_latency_ms"],
            "Avg Quality (1-5)": c["avg_quality_score"],
            "Success Rate": f"{c['success_rate_pct']:.1f}%",
            "Fallback Rate": f"{c['fallback_rate_pct']:.1f}%",
        }
        for c in [baseline_res, rule_res, ml_res]
    ])
    print(summary_df.to_string(index=False))
    print(f"\nSaved detailed routing benchmark to: {out_file}")
    return report


if __name__ == "__main__":
    is_full = "--full" in sys.argv
    run_experiment_2(quick=not is_full)
