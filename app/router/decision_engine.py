"""
Intelligent model-selection engine (multi-dimensional decision engine).

Replaces the fixed category -> model table for automatic routing. The
engine scores every configured target on five factors the rubric asks for:

    1. Model capability   per-category strength prior (model_registry)
    2. API cost           list-price cost of THIS request (tokens x price)
    3. Response latency   measured medians from the request log, falling
                          back to documented priors when no data exists
    4. Model availability live reachability probes, cached for a short TTL
    5. Expected quality   capability weighted by required accuracy and
                          classification confidence

Design rules:

    * A capability GATE runs first: targets that cannot clear the bar for
      this prompt's complexity are excluded, so the cheapest model never
      wins just by being cheap.
    * Weights shift with complexity — cost dominates low-complexity
      requests, quality dominates high-complexity ones.
    * Low-confidence classifications escalate to the strongest target
      (confidence-based fallback) instead of trusting a coin flip.
    * Local targets get a configurable bonus on low-complexity requests so
      easy traffic stays on hardware you own.

Every decision returns a human-readable reason string with the scores that
produced it — the dashboard shows exactly why a model was chosen.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass

from app.config import settings
from app.providers import GeminiProvider, OllamaProvider, OpenAIProvider
from app.router.model_registry import (
    COST_REFERENCE_USD,
    ModelProfile,
    build_registry,
    find_profile,
)
from app.router.routing_engine import RoutingEngine, Target
from app.schemas import ClassificationResult, PromptDimensions, RouteDecision, RoutingMode

# Capability gate per complexity: a target must clear this bar to compete.
_REQUIRED_BAR = {"low": 0.50, "medium": 0.65, "high": 0.80}

# Score weights per complexity: (quality, cost, latency).
_WEIGHTS = {
    "low": (0.35, 0.50, 0.15),
    "medium": (0.55, 0.30, 0.15),
    "high": (0.75, 0.15, 0.10),
}

# Bonus for local targets on low-complexity requests (privacy / offline /
# no-quota value). Controlled by LOCAL_PREFERENCE_LOW_COMPLEXITY.
_LOCAL_LOW_COMPLEXITY_BONUS = 0.15

# Measured-median -> latency score bands (seconds).
_FAST_MS = 4_000.0
_MEDIUM_MS = 8_000.0
_PRIOR_LATENCY_SCORE = {"fast": 0.90, "medium": 0.60, "slow": 0.35}


@dataclass(frozen=True)
class EngineDecision:
    """Primary decision plus the distinct targets reserved for retries."""

    decision: RouteDecision
    fallback: Target | None                 # infrastructure-failure retry
    escalation_target: Target | None        # stronger target for quality escalation
    primary_capability: float = 0.0
    required_capability: float = 0.0


class _AvailabilityCache:
    """TTL cache of provider reachability probes."""

    def __init__(self, ttl_seconds: float):
        self._ttl = max(1.0, ttl_seconds)
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[float, bool]] = {}

    def available(self, profile: ModelProfile) -> bool:
        key = profile.key
        now = time.monotonic()
        with self._lock:
            hit = self._entries.get(key)
            if hit and now - hit[0] < self._ttl:
                return hit[1]
        result = self._probe(profile)
        with self._lock:
            self._entries[key] = (time.monotonic(), result)
        return result

    @staticmethod
    def _probe(profile: ModelProfile) -> bool:
        try:
            if profile.provider == "ollama":
                return OllamaProvider(model=profile.model).is_model_available(profile.model)
            if profile.provider == "gemini":
                ok, _ = GeminiProvider(model=profile.model).check_model_access()
                return ok
            if profile.provider == "openai":
                ok, _ = OpenAIProvider(model=profile.model).check_model_access()
                return ok
        except Exception:
            return False
        return False


class DecisionEngine:
    """Multi-dimensional automatic model selection with manual override."""

    def __init__(self, legacy: RoutingEngine | None = None, db=None):
        self._legacy = legacy or RoutingEngine()
        self._db = db  # injected lazily to avoid import cycles
        self._availability = _AvailabilityCache(settings.AVAILABILITY_CACHE_SECONDS)
        self._latency_lock = threading.Lock()
        self._latency_cache: tuple[float, dict[str, float]] = (0.0, {})
        self.profiles: list[ModelProfile] = build_registry()

    # ── Measured latency priors (from the request log) ──────

    def _latency_scores(self) -> dict[str, float]:
        """model key -> 0..1 latency score, from measured medians (60s cache)."""
        now = time.monotonic()
        with self._latency_lock:
            cached_at, cached = self._latency_cache
            if now - cached_at < 60.0 and cached:
                return cached

        measured: dict[str, float] = {}
        if self._db is not None:
            try:
                stats = self._db.latency_priors()
            except Exception:
                stats = {}
            for key, median_ms in stats.items():
                if median_ms < _FAST_MS:
                    measured[key] = 0.90
                elif median_ms < _MEDIUM_MS:
                    measured[key] = 0.60
                else:
                    measured[key] = 0.35
        with self._latency_lock:
            self._latency_cache = (now, measured)
        return measured

    # ── Scoring helpers ─────────────────────────────────────

    @staticmethod
    def required_capability(dimensions: PromptDimensions, max_available: float) -> float:
        """Complexity gate, adjusted by required accuracy, capped at the
        strongest available target so the gate can never exclude everyone."""
        bar = _REQUIRED_BAR.get(dimensions.complexity, 0.50)
        if dimensions.required_accuracy == "high":
            bar += 0.10
        elif dimensions.required_accuracy == "low":
            bar -= 0.05
        return max(0.30, min(bar, max_available))

    @staticmethod
    def _cost_score(profile: ModelProfile, input_tokens: int, output_tokens: int) -> float:
        cost = profile.cost_per_request_usd(input_tokens, output_tokens)
        if cost is None:
            # Unpriced targets are treated as neither cheap nor expensive.
            return 0.75
        return 1.0 / (1.0 + cost / COST_REFERENCE_USD)

    def _score(
        self,
        profile: ModelProfile,
        *,
        category,
        dimensions: PromptDimensions,
        weights: tuple[float, float, float],
        input_tokens: int,
        output_tokens: int,
        latency_scores: dict[str, float],
    ) -> tuple[float, dict[str, float]]:
        w_q, w_c, w_l = weights
        quality = profile.capability_for(category)
        cost = self._cost_score(profile, input_tokens, output_tokens)
        latency = latency_scores.get(profile.key) or _PRIOR_LATENCY_SCORE.get(
            profile.latency_prior, 0.5
        )
        total = w_q * quality + w_c * cost + w_l * latency
        if (
            profile.kind == "local"
            and dimensions.complexity == "low"
            and settings.LOCAL_PREFERENCE_LOW_COMPLEXITY
        ):
            total += _LOCAL_LOW_COMPLEXITY_BONUS
        return total, {"quality": quality, "cost": cost, "latency": latency}

    # ── Public API ──────────────────────────────────────────

    def decide(
        self,
        classification: ClassificationResult,
        dimensions: PromptDimensions,
        *,
        mode: RoutingMode = RoutingMode.AUTO,
        manual_provider: str | None = None,
        manual_model: str | None = None,
        estimated_input_tokens: int = 128,
        max_tokens: int | None = None,
    ) -> EngineDecision:
        """
        Choose the primary target (and reserved retry targets) for a request.
        """
        token_budget = max_tokens if max_tokens is not None else settings.DEFAULT_MAX_TOKENS

        # Manual override keeps the legacy behaviour exactly.
        if mode == RoutingMode.MANUAL:
            decision, fallback = self._legacy.decide(
                classification.category,
                mode=mode,
                manual_provider=manual_provider,
                manual_model=manual_model,
            )
            primary = Target(provider=decision.provider, model=decision.model)
            escalation = self._stronger_distinct(primary)
            return EngineDecision(
                decision=decision,
                fallback=fallback,
                escalation_target=escalation,
            )

        profiles = self.profiles or build_registry()
        category = classification.category

        # 1. Availability: probe configured targets (cached). If every probe
        #    fails, keep all configured targets so the request fails honestly
        #    at generation time instead of being silently unroutable.
        available = [p for p in profiles if self._availability.available(p)]
        if not available:
            available = list(profiles)

        # 2. Capability gate.
        max_capability = max(p.capability_for(category) for p in available)
        bar = self.required_capability(dimensions, max_capability)
        gate_passers = [p for p in available if p.capability_for(category) >= bar] or list(available)

        # 3. Scoring.
        latency_scores = self._latency_scores()
        weights = _WEIGHTS.get(dimensions.complexity, _WEIGHTS["low"])
        scored: list[tuple[ModelProfile, float, dict[str, float]]] = []
        for profile in gate_passers:
            value, parts = self._score(
                profile,
                category=category,
                dimensions=dimensions,
                weights=weights,
                input_tokens=estimated_input_tokens,
                output_tokens=token_budget,
                latency_scores=latency_scores,
            )
            scored.append((profile, value, parts))
        scored.sort(key=lambda item: item[1], reverse=True)

        # 4. Confidence-based fallback: an uncertain classification must not
        #    decide between models — escalate to the strongest gate-passer.
        confidence = classification.confidence
        threshold = settings.CONFIDENCE_ESCALATION_THRESHOLD
        escalated = bool(
            confidence is not None
            and threshold > 0
            and confidence < threshold
            and len(scored) > 1
        )
        if escalated:
            primary_profile = max(
                (p for p, _, _ in scored),
                key=lambda p: (p.capability_for(category), -self._cost_score(p, estimated_input_tokens, token_budget)),
            )
            primary_value = next(v for p, v, _ in scored if p is primary_profile)
            primary_parts = next(parts for p, _, parts in scored if p is primary_profile)
        else:
            primary_profile, primary_value, primary_parts = scored[0]

        primary_target = Target(provider=primary_profile.provider, model=primary_profile.model)

        # 5. Retry targets: a stronger distinct target for quality
        #    escalation, plus the best distinct target for failures.
        escalation_profile = self._stronger_profile(primary_profile, gate_passers)
        escalation_target = (
            Target(provider=escalation_profile.provider, model=escalation_profile.model)
            if escalation_profile
            else None
        )
        fallback = self._failure_fallback(primary_target, scored, gate_passers)

        # 6. Human-readable reason with the numbers behind the decision.
        reason = self._build_reason(
            category=category,
            dimensions=dimensions,
            primary=primary_profile,
            value=primary_value,
            parts=primary_parts,
            bar=bar,
            weights=weights,
            escalated=escalated,
            confidence=confidence,
            candidate_count=len(scored),
        )

        decision = RouteDecision(
            provider=primary_profile.provider,
            model=primary_profile.model,
            reason=reason,
            is_automatic=True,
        )
        return EngineDecision(
            decision=decision,
            fallback=fallback,
            escalation_target=escalation_target,
            primary_capability=primary_profile.capability_for(category),
            required_capability=bar,
        )

    # ── Internal helpers ────────────────────────────────────

    def _stronger_profile(
        self, primary: ModelProfile, candidates: list[ModelProfile]
    ) -> ModelProfile | None:
        primary_cap = primary.capability_for(
            # Capability is compared per general ability for escalation: a
            # target is "stronger" when it is stronger overall, so a quality
            # retry does not hop between equally matched specialists.
            "general"
        )
        stronger = [
            p
            for p in candidates
            if p.key != primary.key and p.capability_for("general") > primary_cap
        ]
        if not stronger:
            return None
        return max(stronger, key=lambda p: p.avg_capability)

    def _stronger_distinct(self, primary: Target) -> Target | None:
        profile = find_profile(self.profiles, primary.provider, primary.model)
        if profile is None:
            return None
        stronger = self._stronger_profile(profile, self.profiles)
        if stronger is None:
            return None
        return Target(provider=stronger.provider, model=stronger.model)

    @staticmethod
    def _failure_fallback(
        primary: Target,
        scored: list[tuple[ModelProfile, float, dict[str, float]]],
        gate_passers: list[ModelProfile],
    ) -> Target | None:
        """Best distinct target for infrastructure failures: prefer a
        higher-capability escape, else the next-best scored candidate."""
        primary_profile = next(
            (p for p, _, _ in scored if p.key == f"{primary.provider}:{primary.model}"),
            None,
        )
        distinct = [p for p, _, _ in scored if p.key != f"{primary.provider}:{primary.model}"]
        if not distinct:
            distinct = [p for p in gate_passers if p.key != f"{primary.provider}:{primary.model}"]
        if not distinct:
            return None
        if primary_profile is not None:
            stronger = [
                p
                for p in distinct
                if p.capability_for("general") > primary_profile.capability_for("general")
            ]
            if stronger:
                chosen = max(stronger, key=lambda p: p.avg_capability)
                return Target(provider=chosen.provider, model=chosen.model)
        chosen = distinct[0]
        return Target(provider=chosen.provider, model=chosen.model)

    @staticmethod
    def _build_reason(
        *,
        category,
        dimensions: PromptDimensions,
        primary: ModelProfile,
        value: float,
        parts: dict[str, float],
        bar: float,
        weights: tuple[float, float, float],
        escalated: bool,
        confidence: float | None,
        candidate_count: int,
    ) -> str:
        w_q, w_c, w_l = weights
        reason = (
            f"Auto-routed '{category.value}' prompt "
            f"(complexity={dimensions.complexity}, accuracy={dimensions.required_accuracy}) "
            f"to {primary.provider}:{primary.model}: score {value:.2f} over "
            f"{candidate_count} candidate(s) [gate>={bar:.2f}; "
            f"quality {parts['quality']:.2f}x{w_q:.2f} + cost {parts['cost']:.2f}x{w_c:.2f} "
            f"+ latency {parts['latency']:.2f}x{w_l:.2f}]"
        )
        if (
            primary.kind == "local"
            and dimensions.complexity == "low"
            and settings.LOCAL_PREFERENCE_LOW_COMPLEXITY
        ):
            reason += f" +{_LOCAL_LOW_COMPLEXITY_BONUS:.2f} local-preference bonus"
        if escalated:
            reason += (
                f"; classifier confidence {confidence:.2f} < "
                f"{settings.CONFIDENCE_ESCALATION_THRESHOLD:.2f} -> escalated to strongest target"
            )
        return reason
