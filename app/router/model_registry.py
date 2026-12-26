"""
Model registry: capabilities, prices and cost helpers.

Every routing decision is made against the profiles in this module:

    capability   per-category strength prior (0-1) for each configured cloud
                 model. These are operator-visible priors, overridable with
                 the MODEL_PROFILE_OVERRIDES JSON env var — they are
                 configuration, not measured metrics. Measured quality comes
                 from the benchmark reports in data/evaluation/.
    price        USD per 1M input/output tokens at published list prices when
                 available, each with its provenance string. Groq publishes
                 list prices for its models; NVIDIA's hosted NIM catalog does
                 not publish a per-token price (it runs on a free credit
                 allowance), so NIM default profiles are intentionally
                 unpriced and spend stays None unless the operator supplies
                 an explicit override. Never fabricate a bill.

Spend numbers computed from these prices are therefore "estimated
expenditure at published list prices" — the API reports exactly that,
never a fabricated bill. When any required price or token count is unknown
the value is None.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from typing import Iterable

from app.config import settings
from app.schemas import TaskCategory

# USD per 1M tokens reference scale for the cost score: half a millicent
# per request keeps paid targets in a meaningful band instead of collapsing
# everything to "free enough". Unpriced targets get a neutral 0.75 score.
COST_REFERENCE_USD = 0.0005

_CAPABILITY_KEYS = ("general", "summarization", "math", "reasoning", "coding", "unknown")

# ── Capability priors (configuration, not measurements) ─────
# Tiered so escalation always has a strictly stronger "general" target:
# fast < balanced < strong.
_FAST_CAPABILITY = {
    "general": 0.70, "summarization": 0.72, "math": 0.64,
    "reasoning": 0.66, "coding": 0.66, "unknown": 0.68,
}
_BALANCED_CAPABILITY = {
    "general": 0.80, "summarization": 0.82, "math": 0.80,
    "reasoning": 0.78, "coding": 0.82, "unknown": 0.78,
}
_STRONG_CAPABILITY = {
    "general": 0.87, "summarization": 0.87, "math": 0.87,
    "reasoning": 0.88, "coding": 0.85, "unknown": 0.85,
}

_NIM_COST_SOURCE = (
    "NVIDIA NIM hosted API publishes no per-token list price (free credit "
    "allowance); spend is withheld unless you set MODEL_PROFILE_OVERRIDES "
    "cost_in/cost_out or CLOUD_PRICE_* env vars"
)
_NIM_FAST_COST_SOURCE = _NIM_COST_SOURCE
_NIM_BALANCED_COST_SOURCE = _NIM_COST_SOURCE
_NIM_STRONG_COST_SOURCE = _NIM_COST_SOURCE
_GROQ_COST_SOURCE = (
    "Groq published list price (console.groq.com/docs/models, checked "
    "Dec 2026); override with MODEL_PROFILE_OVERRIDES if your contract differs"
)


@dataclass(frozen=True)
class ModelPreset:
    """Static per-model prior: tier, capability, list price, provenance."""

    tier: str
    capability: dict[str, float]
    cost_in_per_mtok: float | None
    cost_out_per_mtok: float | None
    cost_source: str
    latency_prior: str


# Known shipped targets. Ordering inside each provider's model list is
# controlled by config (fast -> balanced -> strong by default).
_PRESETS: dict[tuple[str, str], ModelPreset] = {
    ("openai", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"): ModelPreset(
        tier="fast",
        capability={
            "general": 0.72, "summarization": 0.74, "math": 0.66,
            "reasoning": 0.68, "coding": 0.66, "unknown": 0.70,
        },
        cost_in_per_mtok=None,
        cost_out_per_mtok=None,
        cost_source=_NIM_FAST_COST_SOURCE,
        latency_prior="fast",
    ),
    ("openai", "qwen/qwen4-35b-a3b"): ModelPreset(
        tier="balanced",
        capability={
            "general": 0.82, "summarization": 0.84, "math": 0.82,
            "reasoning": 0.80, "coding": 0.84, "unknown": 0.80,
        },
        cost_in_per_mtok=None,
        cost_out_per_mtok=None,
        cost_source=_NIM_BALANCED_COST_SOURCE,
        latency_prior="medium",
    ),
    ("openai", "nvidia/nemotron-3.5-super-vl-120b-a12b"): ModelPreset(
        tier="strong",
        capability={
            "general": 0.88, "summarization": 0.88, "math": 0.89,
            "reasoning": 0.90, "coding": 0.86, "unknown": 0.86,
        },
        cost_in_per_mtok=None,
        cost_out_per_mtok=None,
        cost_source=_NIM_STRONG_COST_SOURCE,
        latency_prior="slow",
    ),
    ("groq", "openai/gpt-oss-20b"): ModelPreset(
        tier="fast",
        capability={
            "general": 0.74, "summarization": 0.76, "math": 0.70,
            "reasoning": 0.72, "coding": 0.76, "unknown": 0.72,
        },
        cost_in_per_mtok=0.17,
        cost_out_per_mtok=0.36,
        cost_source=_GROQ_COST_SOURCE,
        latency_prior="fast",
    ),
    ("groq", "openai/gpt-oss-120b"): ModelPreset(
        tier="strong",
        capability={
            "general": 0.85, "summarization": 0.86, "math": 0.84,
            "reasoning": 0.86, "coding": 0.84, "unknown": 0.84,
        },
        cost_in_per_mtok=0.33,
        cost_out_per_mtok=0.71,
        cost_source=_GROQ_COST_SOURCE,
        latency_prior="medium",
    ),
    ("groq", "qwen/qwen3.8-27b"): ModelPreset(
        tier="balanced",
        capability={
            "general": 0.83, "summarization": 0.84, "math": 0.84,
            "reasoning": 0.84, "coding": 0.82, "unknown": 0.82,
        },
        cost_in_per_mtok=0.80,
        cost_out_per_mtok=4.00,
        cost_source=_GROQ_COST_SOURCE,
        latency_prior="medium",
    ),
}

_FAST_HINTS = (
    "nano", "mini", "flash", "lightning", "small", "tiny",
    "e4b", "a3b", "3b", "4b", "7b", "8b", "9b", "20b", "30b",
)
_STRONG_HINTS = (
    "ultra", "super", "opus", "405b", "235b", "120b", "70b", "72b", "large",
)


def _env_float_or(name: str, default: float | None) -> float | None:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_float_first(names: tuple[str, ...], default: float | None) -> float | None:
    """Return the first parseable float among env aliases."""
    for name in names:
        value = _env_float_or(name, None)
        if value is not None:
            return value
    return default


@dataclass(frozen=True)
class ModelProfile:
    """Capability and pricing facts for one configured cloud target."""

    provider: str
    model: str
    kind: str                                # always "cloud" (kept for schema compatibility)
    capability: dict[str, float]             # TaskCategory value -> 0..1
    cost_in_per_mtok: float | None           # USD per 1M input tokens
    cost_out_per_mtok: float | None          # USD per 1M output tokens
    cost_source: str                         # provenance for the price
    latency_prior: str                       # "fast" | "medium" | "slow"
    tier: str = "balanced"                   # "fast" | "balanced" | "strong"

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


def _infer_tier(model: str) -> str:
    lowered = model.lower()
    if any(hint in lowered for hint in _STRONG_HINTS):
        return "strong"
    if any(hint in lowered for hint in _FAST_HINTS):
        return "fast"
    return "balanced"


def _default_latency_prior(tier: str) -> str:
    return {"fast": "fast", "balanced": "medium", "strong": "slow"}.get(tier, "medium")


def _default_capability(tier: str) -> dict[str, float]:
    source = {
        "fast": _FAST_CAPABILITY,
        "balanced": _BALANCED_CAPABILITY,
        "strong": _STRONG_CAPABILITY,
    }.get(tier, _BALANCED_CAPABILITY)
    return dict(source)


def _provider_price_override(provider: str) -> tuple[float | None, float | None, bool]:
    """Operator-wide price override for a provider, if configured."""
    if provider == "openai":
        in_value = _env_float_first(
            ("CLOUD_PRICE_INPUT_PER_MTOK", "OPENAI_PRICE_INPUT_PER_MTOK"), None
        )
        out_value = _env_float_first(
            ("CLOUD_PRICE_OUTPUT_PER_MTOK", "OPENAI_PRICE_OUTPUT_PER_MTOK"), None
        )
    elif provider == "groq":
        in_value = _env_float_first(("GROQ_PRICE_INPUT_PER_MTOK",), None)
        out_value = _env_float_first(("GROQ_PRICE_OUTPUT_PER_MTOK",), None)
    else:
        return None, None, False
    return in_value, out_value, (in_value is not None or out_value is not None)


def _apply_overrides(profile: ModelProfile) -> ModelProfile:
    """Merge MODEL_PROFILE_OVERRIDES JSON, e.g.
    '{"openai:qwen/qwen4-35b-a3b": {"coding": 0.9}}' or
    '{"groq:openai/gpt-oss-20b": {"cost_in": 0.2, "cost_out": 0.4}}'."""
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
    cost_source = profile.cost_source
    latency_prior = profile.latency_prior
    tier = profile.tier
    cost_changed = False
    for field, value in entry.items():
        if field in capability and isinstance(value, (int, float)) and not isinstance(value, bool):
            capability[field] = float(value)
        elif field == "cost_in" and isinstance(value, (int, float)) and not isinstance(value, bool):
            cost_in = float(value)
            cost_changed = True
        elif field == "cost_out" and isinstance(value, (int, float)) and not isinstance(value, bool):
            cost_out = float(value)
            cost_changed = True
        elif field == "latency_prior" and value in ("fast", "medium", "slow"):
            latency_prior = str(value)
        elif field == "tier" and value in ("fast", "balanced", "strong"):
            tier = str(value)
    if cost_changed and "MODEL_PROFILE_OVERRIDES" not in cost_source:
        cost_source = f"{cost_source}; cost overridden via MODEL_PROFILE_OVERRIDES"
    return replace(
        profile,
        capability=capability,
        cost_in_per_mtok=cost_in,
        cost_out_per_mtok=cost_out,
        cost_source=cost_source,
        latency_prior=latency_prior,
        tier=tier,
    )


def build_profile(provider: str, model: str) -> ModelProfile:
    """Build one profile (preset + operator overrides) for a configured target."""
    provider = settings.normalize_provider(provider)
    preset = _PRESETS.get((provider, model))
    if preset is not None:
        tier = preset.tier
        capability = dict(preset.capability)
        cost_in = preset.cost_in_per_mtok
        cost_out = preset.cost_out_per_mtok
        cost_source = preset.cost_source
        latency_prior = preset.latency_prior
    else:
        tier = _infer_tier(model)
        capability = _default_capability(tier)
        cost_in, cost_out = None, None
        cost_source = (
            f"No published list price is configured for '{provider}:{model}'; "
            "spend is withheld unless you set MODEL_PROFILE_OVERRIDES "
            "cost_in/cost_out"
        )
        latency_prior = _default_latency_prior(tier)

    override_in, override_out, has_override = _provider_price_override(provider)
    if has_override:
        if override_in is not None:
            cost_in = override_in
        if override_out is not None:
            cost_out = override_out
        cost_source = (
            f"Operator price override via provider price env vars; "
            f"original provenance: {cost_source}"
        )

    profile = ModelProfile(
        provider=provider,
        model=model,
        kind="cloud",
        capability=capability,
        cost_in_per_mtok=cost_in,
        cost_out_per_mtok=cost_out,
        cost_source=cost_source,
        latency_prior=latency_prior,
        tier=tier,
    )
    return _apply_overrides(profile)


def build_registry(byok_provider: str | None = None) -> list[ModelProfile]:
    """
    Profiles for every target this deployment can route to.

    Server targets appear only for providers that are configured AND enabled
    (the same opt-in rule the rest of the app uses), so an idle key can never
    attract traffic or skew a cost comparison. When a request carries a BYOK
    key for a provider, pass ``byok_provider`` so that provider's configured
    models are included even if the server-side provider is disabled.
    """
    providers = list(settings.active_providers)
    if byok_provider:
        normalized = settings.normalize_provider(byok_provider)
        if normalized not in providers:
            providers.append(normalized)

    profiles: list[ModelProfile] = []
    for provider in providers:
        for model in settings.provider_models(provider):
            profiles.append(build_profile(provider, model))
    return profiles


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
    return max(items, key=lambda p: (p.avg_capability, p.capability_for("general")))


def cheapest_profile(profiles: Iterable[ModelProfile]) -> ModelProfile | None:
    """Lowest estimated per-request cost — the 'always-cheap' baseline."""
    items = list(profiles)
    if not items:
        return None

    def cost(p: ModelProfile) -> float:
        value = p.cost_per_request_usd(500, 500)  # representative request
        return value if value is not None else float("inf")

    return min(items, key=cost)
