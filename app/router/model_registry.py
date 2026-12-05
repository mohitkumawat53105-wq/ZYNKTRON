"""
Model registry: capabilities, prices and cost helpers.

Every routing decision is made against the profiles in this module:

    capability   per-category strength prior (0-1) for each configured target.
                 These are operator-visible priors, overridable with the
                 MODEL_PROFILE_OVERRIDES JSON env var — they are configuration,
                 not measured metrics. Measured quality comes from the
                 benchmark reports in data/evaluation/.
    price        USD per 1M input/output tokens at published list prices,
                 each with its provenance string. Local inference is $0 API
                 spend. NVIDIA's hosted catalog publishes no per-token price
                 (free credit allowance), so the NIM default is the model
                 vendor's list price and is overridable via env.

Spend numbers computed from these prices are therefore "estimated
expenditure at published list prices" — the API reports exactly that,
never a fabricated bill.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from typing import Iterable

from app.config import settings
from app.schemas import TaskCategory

# USD per 1M tokens reference scale for the cost score: half a millicent
# per request keeps free local targets at 1.0 and paid cloud targets in a
# meaningful 0.6-0.9 band instead of collapsing everything to "free enough".
COST_REFERENCE_USD = 0.0005


def _env_float_or(name: str, default: float | None) -> float | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class ModelProfile:
    """Capability and pricing facts for one configured target."""

    provider: str
    model: str
    kind: str                                # "local" | "cloud"
    capability: dict[str, float]             # TaskCategory value -> 0..1
    cost_in_per_mtok: float | None           # USD per 1M input tokens
    cost_out_per_mtok: float | None          # USD per 1M output tokens
    cost_source: str                         # provenance for the price
    latency_prior: str                       # "fast" | "medium" | "slow"

    @property
    def key(self) -> str:
        return f"{self.provider}:{self.model}"

    def capability_for(self, category: TaskCategory | str) -> float:
        name = category.value if isinstance(category, TaskCategory) else str(category)
        # Unknown requests are graded on general ability.
        return self.capability.get(name, self.capability.get("general", 0.5))

    @property
    def avg_capability(self) -> float:
        return round(sum(self.capability.values()) / max(1, len(self.capability)), 4)

    def cost_per_request_usd(self, input_tokens: int, output_tokens: int) -> float | None:
        """List-price cost of one request, or None when any part is unpriced."""
        if self.cost_in_per_mtok is None or self.cost_out_per_mtok is None:
            return None
        return (
            input_tokens * self.cost_in_per_mtok
            + output_tokens * self.cost_out_per_mtok
        ) / 1_000_000.0


# ── Capability priors (configuration, not measurements) ─────
# Small local models (<=8B) handle everyday tasks but degrade on hard
# reasoning/math; frontier-class cloud models are strong everywhere.
_LOCAL_GENERAL_CAPABILITY = {
    "general": 0.65, "summarization": 0.65, "math": 0.40,
    "reasoning": 0.40, "coding": 0.50, "unknown": 0.50,
}
_LOCAL_CODING_CAPABILITY = {
    "general": 0.55, "summarization": 0.50, "math": 0.40,
    "reasoning": 0.35, "coding": 0.60, "unknown": 0.50,
}
_GEMINI_CAPABILITY = {
    "general": 0.85, "summarization": 0.90, "math": 0.80,
    "reasoning": 0.80, "coding": 0.80, "unknown": 0.80,
}
_NIM_GLM_CAPABILITY = {
    "general": 0.80, "summarization": 0.85, "math": 0.85,
    "reasoning": 0.85, "coding": 0.85, "unknown": 0.80,
}

_LOCAL_COST_SOURCE = "local inference - no API charge (electricity/hardware excluded)"
_GEMINI_COST_SOURCE = (
    "Google AI Studio list price, checked 2026-12 "
    "(aistudio.google.com/docs/pricing)"
)
# NVIDIA does not publish a per-token price for the hosted catalog (it is a
# free credit allowance); this is the model vendor's published list price.
_NIM_COST_SOURCE = (
    "Z.ai published list price for GLM-5.3-Flash (docs.z.ai pricing); "
    "NVIDIA NIM hosted API itself bills free credits - treat as list-price "
    "estimate, override with OPENAI_PRICE_* env vars"
)


def _apply_overrides(profile: ModelProfile) -> ModelProfile:
    """Merge MODEL_PROFILE_OVERRIDES JSON, e.g.
    '{"ollama:qwen3.5:4b": {"coding": 0.7}}' or '{"...": {"cost_in": 0.2}}'."""
    raw = os.getenv("MODEL_PROFILE_OVERRIDES")
    if not raw:
        return profile
    try:
        overrides = json.loads(raw)
    except (ValueError, TypeError):
        return profile
    entry = overrides.get(profile.key) if isinstance(overrides, dict) else None
    if not isinstance(entry, dict):
        return profile

    capability = dict(profile.capability)
    cost_in, cost_out = profile.cost_in_per_mtok, profile.cost_out_per_mtok
    for field, value in entry.items():
        if field in capability and isinstance(value, (int, float)):
            capability[field] = float(value)
        elif field == "cost_in" and isinstance(value, (int, float)):
            cost_in = float(value)
        elif field == "cost_out" and isinstance(value, (int, float)):
            cost_out = float(value)
    return replace(profile, capability=capability, cost_in_per_mtok=cost_in, cost_out_per_mtok=cost_out)


def build_registry() -> list[ModelProfile]:
    """
    Profiles for every target this deployment can route to.

    Cloud targets only appear when they are configured AND enabled (the
    same opt-in rule the rest of the app uses), so an idle key can never
    attract traffic or skew a cost comparison.
    """
    profiles: list[ModelProfile] = []

    # Local general model — always a candidate (reachability is probed
    # separately by the decision engine).
    profiles.append(
        ModelProfile(
            provider="ollama",
            model=settings.OLLAMA_MODEL,
            kind="local",
            capability=dict(_LOCAL_GENERAL_CAPABILITY),
            cost_in_per_mtok=0.0,
            cost_out_per_mtok=0.0,
            cost_source=_LOCAL_COST_SOURCE,
            latency_prior="slow",  # ~11 s measured for a 4B model on RTX 3050
        )
    )

    # Local coding specialist — only when it is a genuinely distinct model.
    if settings.OLLAMA_CODING_MODEL and settings.OLLAMA_CODING_MODEL != settings.OLLAMA_MODEL:
        profiles.append(
            ModelProfile(
                provider="ollama",
                model=settings.OLLAMA_CODING_MODEL,
                kind="local",
                capability=dict(_LOCAL_CODING_CAPABILITY),
                cost_in_per_mtok=0.0,
                cost_out_per_mtok=0.0,
                cost_source=_LOCAL_COST_SOURCE,
                latency_prior="slow",
            )
        )

    # Gemini (opt-in).
    if settings.gemini_active:
        profiles.append(
            ModelProfile(
                provider="gemini",
                model=settings.GEMINI_MODEL,
                kind="cloud",
                capability=dict(_GEMINI_CAPABILITY),
                cost_in_per_mtok=_env_float_or("GEMINI_PRICE_INPUT_PER_MTOK", 0.10),
                cost_out_per_mtok=_env_float_or("GEMINI_PRICE_OUTPUT_PER_MTOK", 0.40),
                cost_source=_GEMINI_COST_SOURCE,
                latency_prior="fast",
            )
        )

    # OpenAI-compatible target, e.g. NVIDIA NIM (opt-in).
    if settings.openai_active:
        profiles.append(
            ModelProfile(
                provider="openai",
                model=settings.OPENAI_MODEL,
                kind="cloud",
                capability=dict(_NIM_GLM_CAPABILITY),
                cost_in_per_mtok=_env_float_or("OPENAI_PRICE_INPUT_PER_MTOK", 0.15),
                cost_out_per_mtok=_env_float_or("OPENAI_PRICE_OUTPUT_PER_MTOK", 0.50),
                cost_source=_NIM_COST_SOURCE,
                latency_prior="fast",
            )
        )

    return [_apply_overrides(p) for p in profiles]


def find_profile(profiles: Iterable[ModelProfile], provider: str, model: str) -> ModelProfile | None:
    for profile in profiles:
        if profile.provider == provider and profile.model == model:
            return profile
    return None


def strongest_profile(profiles: Iterable[ModelProfile]) -> ModelProfile | None:
    """Highest average capability — the 'always-strong' cost baseline."""
    items = list(profiles)
    if not items:
        return None
    return max(items, key=lambda p: (p.avg_capability, p.kind == "cloud"))


def cheapest_profile(profiles: Iterable[ModelProfile]) -> ModelProfile | None:
    """Lowest estimated per-request cost — the 'always-cheap' baseline."""
    items = list(profiles)
    if not items:
        return None

    def cost(p: ModelProfile) -> float:
        value = p.cost_per_request_usd(500, 500)  # representative request
        return value if value is not None else float("inf")

    return min(items, key=cost)
