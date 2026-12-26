"""
Cost accounting at published list prices.

Three numbers per request, all derived from real token counts and the
prices (with provenance) in app.router.model_registry:

    actual     provider-reported tokens x list price  (post-generation)
    estimated  pre-generation upper bound: prompt chars/4 input tokens and
               the full max_tokens output budget — never below actual
    baseline   the SAME tokens re-priced at the strongest configured target,
               i.e. what an "always use the strongest model" policy would
               have spent.

Providers with published list prices (e.g. Groq) produce spend and baseline
figures; vendors that do not publish per-token prices (e.g. NVIDIA's hosted
NIM catalog) stay unpriced unless the operator supplies an override, so their
spend is None rather than an invented number. When a price or a token count
is unknown the value is None — never imputed.
"""

from __future__ import annotations

import math

from app.router.model_registry import (
    ModelProfile,
    build_profile,
    build_registry,
    strongest_profile,
)


def _request_profile(provider: str, model: str) -> ModelProfile | None:
    """Price facts for any supported target, independent of enable switches.

    A request can target a provider that is not server-enabled when the caller
    supplied a BYOK key, and past rows may belong to a provider that was later
    disabled. Pricing must not depend on today's enable flags; costs are
    resolved from the profile presets/overrides for any supported provider.
    """
    try:
        return build_profile(provider, model)
    except ValueError:
        return None


def actual_cost_usd(
    provider: str, model: str, input_tokens: int | None, output_tokens: int | None
) -> float | None:
    """List-price cost from provider-reported tokens, or None if unpriced."""
    if input_tokens is None or output_tokens is None:
        return None
    profile = _request_profile(provider, model)
    if profile is None:
        return None
    cost = profile.cost_per_request_usd(int(input_tokens), int(output_tokens))
    return None if cost is None else round(cost, 8)


def estimated_cost_usd(provider: str, model: str, prompt: str, max_tokens: int) -> float | None:
    """Pre-generation upper-bound estimate (prompt-derived input tokens)."""
    profile = _request_profile(provider, model)
    if profile is None:
        return None
    est_input = max(1, math.ceil(len(prompt) / 4))
    cost = profile.cost_per_request_usd(est_input, max(0, int(max_tokens)))
    return None if cost is None else round(cost, 8)


def baseline_cost_usd(
    provider: str, model: str, input_tokens: int | None, output_tokens: int | None
) -> float | None:
    """Cost of the same tokens if the strongest configured target had run them."""
    if input_tokens is None or output_tokens is None:
        return None
    profiles = build_registry()
    strongest = strongest_profile(profiles)
    if strongest is None:
        return None
    # If the strongest target IS this target, the baseline equals actual.
    if strongest.provider == provider and strongest.model == model:
        return actual_cost_usd(provider, model, input_tokens, output_tokens)
    cost = strongest.cost_per_request_usd(int(input_tokens), int(output_tokens))
    return None if cost is None else round(cost, 8)
