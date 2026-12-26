"""
Tests for the cloud-only multi-provider decision engine, confidence/quality
escalation, list-price costing, BYOK scope, and empty-answer provider handling.

These cover the routing-intelligence layer: targets are tiered cloud models
across the primary provider ("openai", NVIDIA NIM by default) and Groq; a
cheap model must not win merely by being cheap; uncertain classifications
escalate to the strongest target; spend is derived from real token counts and
published prices (or withheld when unpriced); and an empty model answer is
never recorded as a success.
"""

from __future__ import annotations

import json
from contextlib import contextmanager, ExitStack
from unittest.mock import MagicMock, patch

import pytest

from app.classifiers import RuleBasedClassifier
from app.classifiers.dimensions import analyze_prompt
from app.config import settings
from app.providers.base import ProviderUnavailable
from app.providers.openai_provider import OpenAIProvider
from app.router.decision_engine import DecisionEngine
from app.router.model_registry import (
    build_profile,
    build_registry,
    cheapest_profile,
    find_profile,
    strongest_profile,
)
from app.schemas import RoutingMode
from app.services import costing
from app.storage.database import DatabaseRepository


def _engine() -> DecisionEngine:
    """Decision engine with availability probes forced True (no network)."""
    engine = DecisionEngine(db=None)
    engine._availability._probe = lambda profile: True
    engine._availability._ttl = 1e9
    return engine


def _activate(*, openai: bool = False, groq: bool = False):
    stack = ExitStack()
    if openai:
        stack.enter_context(patch.object(settings, "CLOUD_ENABLED", True))
        stack.enter_context(patch.object(settings, "CLOUD_API_KEY", "nvapi-test-key"))
    if groq:
        stack.enter_context(patch.object(settings, "GROQ_ENABLED", True))
        stack.enter_context(patch.object(settings, "GROQ_API_KEY", "gsk-test-key"))
    return stack


@contextmanager
def _both_targets():
    """Activate both cloud providers so the registry holds all tiers."""
    with _activate(openai=True, groq=True):
        yield


def _decide(prompt: str, engine: DecisionEngine | None = None, **kwargs):
    engine = engine or _engine()
    classifier = RuleBasedClassifier()
    classification = classifier.classify(prompt)
    dimensions = analyze_prompt(prompt, classification)
    classification = classification.model_copy(update={"dimensions": dimensions})
    decision = engine.decide(
        classification,
        dimensions,
        estimated_input_tokens=dimensions.estimated_tokens,
        max_tokens=kwargs.pop("max_tokens", 512),
        **kwargs,
    )
    return decision, classification, dimensions


class TestPromptDimensions:
    def test_coding_prompt_flags_code_and_size(self):
        classification = RuleBasedClassifier().classify(
            "Write a Python function to reverse a linked list."
        )
        dims = analyze_prompt("Write a Python function to reverse a linked list.", classification)
        assert dims.coding_required is True
        assert dims.estimated_tokens > 0
        assert dims.context_length in ("short", "medium", "long")

    def test_math_prompt_requires_high_accuracy(self):
        classification = RuleBasedClassifier().classify("Solve 3^(2x) = 27 for x.")
        dims = analyze_prompt("Solve 3^(2x) = 27 for x.", classification)
        assert dims.required_accuracy == "high"
        assert dims.reasoning_required is True

    def test_long_prompt_gets_long_context_bucket(self):
        prompt = "Summarize the following. " + "word " * 900
        classification = RuleBasedClassifier().classify(prompt)
        dims = analyze_prompt(prompt, classification)
        assert dims.context_length == "long"
        assert dims.estimated_tokens >= 400

    def test_depth_markers_raise_complexity(self):
        prompt = (
            "Design an in-depth, step-by-step architecture for a scalable "
            "concurrent system and analyze the trade-offs thoroughly, "
            "including edge cases and failure handling."
        )
        classification = RuleBasedClassifier().classify(prompt)
        dims = analyze_prompt(prompt, classification)
        assert dims.complexity == "high"


class TestDecisionEngine:
    def test_registry_is_cloud_only_and_tiered(self):
        with _both_targets():
            profiles = build_registry()
            assert len(profiles) >= 5
            assert all(p.kind == "cloud" for p in profiles)
            assert {"fast", "balanced", "strong"} <= {p.tier for p in profiles}
            assert {p.provider for p in profiles} == {"openai", "groq"}
            strongest = strongest_profile(profiles)
            assert strongest is not None
            assert strongest.provider == "openai"
            cheapest = cheapest_profile(profiles)
            assert cheapest is not None
            assert cheapest.key == "groq:openai/gpt-oss-20b"
            assert cheapest.tier == "fast"

    def test_registry_empty_without_active_provider(self):
        assert build_registry() == []

    def test_auto_without_active_targets_raises_clear_error(self):
        with pytest.raises(ValueError) as excinfo:
            _decide("Summarize this in one sentence.")
        message = str(excinfo.value)
        assert "No active cloud model targets" in message
        assert "CLOUD_ENABLED" in message and "GROQ_ENABLED" in message
        assert "BYOK" in message

    def test_hard_prompt_never_routed_to_cheapest(self):
        """Capability gate: a high-accuracy reasoning prompt must not win
        on cost alone — the cheapest model must be excluded by the gate."""
        with _both_targets():
            cheapest = cheapest_profile(build_registry())
            decision, _, dims = _decide(
                "Analyze the trade-offs between consistency and availability "
                "in distributed systems, step by step, and prove your argument."
            )
            assert dims.required_accuracy == "high"
            chosen = find_profile(
                build_registry(), decision.decision.provider, decision.decision.model
            )
            assert chosen is not None
            assert chosen.key != cheapest.key, (
                f"hard prompt routed to cheapest target {chosen.key}"
            )
            assert chosen.tier == "strong"

    def test_easy_prompt_prefers_a_fast_cloud_tier(self):
        with _both_targets():
            decision, _, dims = _decide("Summarize this in one sentence.")
            assert dims.complexity == "low"
            chosen = find_profile(
                build_registry(), decision.decision.provider, decision.decision.model
            )
            assert chosen is not None
            assert chosen.kind == "cloud"
            assert chosen.tier == "fast"

    def test_low_confidence_escalates_to_strongest(self):
        """Confidence-based fallback: an uncertain classification must not
        decide between models — the strongest target is chosen instead."""
        with _both_targets():
            engine = _engine()
            classifier = RuleBasedClassifier()
            prompt = "What is the capital of France?"
            classification = classifier.classify(prompt)
            dimensions = analyze_prompt(prompt, classification)
            # Force an uncertain classification (below CONFIDENCE_ESCALATION_THRESHOLD).
            classification = classification.model_copy(
                update={"confidence": 0.1, "dimensions": dimensions}
            )
            decision = engine.decide(
                classification,
                dimensions,
                estimated_input_tokens=dimensions.estimated_tokens,
                max_tokens=512,
            )
            strongest = strongest_profile(build_registry())
            assert strongest is not None
            assert decision.decision.provider == strongest.provider
            assert decision.decision.model == strongest.model
            assert "escalated" in decision.decision.reason

    def test_manual_mode_keeps_legacy_behaviour(self):
        decision, _, _ = _decide(
            "anything",
            mode=RoutingMode.MANUAL,
            manual_provider="openai",
            manual_model="custom-model",
        )
        assert decision.decision.provider == "openai"
        assert decision.decision.model == "custom-model"
        assert decision.decision.is_automatic is False
        assert "manually selected" in decision.decision.reason

    def test_manual_mode_rejects_removed_local_provider(self):
        with pytest.raises(ValueError) as excinfo:
            _decide(
                "anything",
                mode=RoutingMode.MANUAL,
                manual_provider="ollama",
                manual_model="qwen3.5:4b",
            )
        assert "Unsupported provider" in str(excinfo.value)

    def test_reason_includes_scores_and_gate(self):
        with _both_targets():
            decision, _, _ = _decide("Write a Python function to sort a list.")
            reason = decision.decision.reason
            assert "score" in reason
            assert "gate" in reason
            assert "quality" in reason and "cost" in reason and "latency" in reason

    def test_escalation_target_is_stronger_distinct(self):
        with _both_targets():
            decision, _, _ = _decide("Summarize this in one sentence.")
            chosen = find_profile(
                build_registry(), decision.decision.provider, decision.decision.model
            )
            assert chosen is not None
            assert decision.escalation_target is not None, (
                "with multiple tiers, a fast primary must reserve a stronger escalation target"
            )
            stronger = find_profile(
                build_registry(),
                decision.escalation_target.provider,
                decision.escalation_target.model,
            )
            assert stronger is not None
            assert (stronger.provider, stronger.model) != (chosen.provider, chosen.model)
            assert stronger.capability_for("general") > chosen.capability_for("general")

    def test_byok_scope_limits_auto_routing_to_owning_provider(self):
        # No server-side provider is active in the test environment; a BYOK
        # key for Groq makes only Groq's configured models eligible.
        decision, _, _ = _decide(
            "Write a Python function to sort a list.",
            byok_provider="groq",
        )
        assert decision.decision.provider == "groq"
        assert decision.decision.model in settings.provider_models("groq")
        assert decision.fallback is not None
        assert decision.fallback.provider == "groq"
        assert decision.fallback.model in settings.provider_models("groq")
        assert (decision.fallback.provider, decision.fallback.model) != (
            decision.decision.provider,
            decision.decision.model,
        )

    def test_byok_scope_openai_includes_tiered_nim_models(self):
        decision, _, _ = _decide(
            "Write a Python function to sort a list.",
            byok_provider="openai",
        )
        assert decision.decision.provider == "openai"
        assert decision.decision.model in settings.provider_models("openai")


class TestModelRegistryAndCosting:
    def test_nim_defaults_are_unpriced_with_provenance(self):
        with _activate(openai=True):
            profiles = build_registry()
            assert profiles
            assert all(p.kind == "cloud" for p in profiles)
            for profile in profiles:
                assert profile.cost_in_per_mtok is None
                assert profile.cost_out_per_mtok is None
                assert "no per-token list price" in profile.cost_source
            target = profiles[-1]
            assert costing.actual_cost_usd(target.provider, target.model, 1000, 1000) is None
            assert costing.estimated_cost_usd(target.provider, target.model, "hello", 512) is None

    def test_groq_presets_carry_published_list_prices(self):
        with _activate(groq=True):
            cheap = build_profile("groq", "openai/gpt-oss-20b")
            strong = build_profile("groq", "openai/gpt-oss-120b")
            assert cheap.cost_in_per_mtok == 0.17
            assert cheap.cost_out_per_mtok == 0.36
            assert strong.cost_in_per_mtok == 0.33
            assert strong.cost_out_per_mtok == 0.71
            assert "Groq published list price" in cheap.cost_source
            # 1M input + 1M output tokens = sum of both per-MTok prices.
            # An unknown model on a supported provider stays unpriced.
            assert costing.actual_cost_usd("groq", "groq/unlisted-model", 1_000_000, 0) is None
            actual = costing.actual_cost_usd("groq", "openai/gpt-oss-120b", 1_000_000, 0)
            assert actual == pytest.approx(0.33)

    def test_costing_is_independent_of_provider_enable_flags(self):
        # Groq is disabled in the test environment, yet BYOK / historical rows
        # on a known Groq model still price from published list prices.
        actual = costing.actual_cost_usd("groq", "openai/gpt-oss-20b", 1000, 1000)
        assert actual == pytest.approx((1000 * 0.17 + 1000 * 0.36) / 1_000_000, abs=1e-8)

    def test_estimated_cost_uses_prompt_tokens_and_output_budget(self):
        est = costing.estimated_cost_usd("groq", "openai/gpt-oss-20b", "hello world", 100)
        expected_tokens = 3  # ceil(11 chars / 4)
        expected = (expected_tokens * 0.17 + 100 * 0.36) / 1_000_000
        assert est == pytest.approx(expected, abs=1e-8)

    def test_baseline_reprices_same_tokens_on_strongest_priced_target(self):
        # Only Groq is active: both cheapest and strongest targets are priced,
        # so the always-strong baseline is a real number.
        with _activate(groq=True):
            profiles = build_registry()
            cheapest = cheapest_profile(profiles)
            strongest = strongest_profile(profiles)
            assert cheapest is not None and strongest is not None
            assert cheapest.key != strongest.key
            baseline = costing.baseline_cost_usd(
                cheapest.provider, cheapest.model, 500, 500
            )
            assert baseline is not None
            assert baseline > 0
            assert baseline == pytest.approx(
                (500 * strongest.cost_in_per_mtok + 500 * strongest.cost_out_per_mtok)
                / 1_000_000
            )
            # Baseline equals actual when the strongest target is the one used.
            assert costing.baseline_cost_usd(
                strongest.provider, strongest.model, 500, 500
            ) == costing.actual_cost_usd(strongest.provider, strongest.model, 500, 500)

    def test_baseline_is_withheld_when_strongest_configured_target_is_unpriced(self):
        with _both_targets():
            strongest = strongest_profile(build_registry())
            assert strongest is not None and strongest.provider == "openai"
            assert costing.baseline_cost_usd("groq", "openai/gpt-oss-20b", 500, 500) is None

    def test_unpriced_rows_stay_none(self):
        assert costing.actual_cost_usd("unknown", "nope", 100, 100) is None
        assert costing.actual_cost_usd("groq", "openai/gpt-oss-20b", None, 100) is None
        assert costing.actual_cost_usd("groq", "openai/gpt-oss-20b", 100, None) is None
        assert costing.actual_cost_usd("groq", "unlisted/custom", 100, 100) is None

    def test_env_price_override_makes_nim_priced(self, monkeypatch):
        monkeypatch.setenv("CLOUD_PRICE_INPUT_PER_MTOK", "0.60")
        monkeypatch.setenv("CLOUD_PRICE_OUTPUT_PER_MTOK", "2.40")
        profile = build_profile("openai", "qwen/qwen4-35b-a3b")
        assert profile.cost_in_per_mtok == 0.60
        assert profile.cost_out_per_mtok == 2.40
        assert "Operator price override" in profile.cost_source
        actual = costing.actual_cost_usd("openai", "qwen/qwen4-35b-a3b", 1_000_000, 0)
        assert actual == pytest.approx(0.60)

    def test_profile_overrides_json_adjusts_capability_and_cost(self, monkeypatch):
        overrides = {
            "openai:qwen/qwen4-35b-a3b": {
                "coding": 0.99,
                "cost_in": 0.25,
                "cost_out": 1.0,
                "latency_prior": "fast",
                "tier": "strong",
            }
        }
        monkeypatch.setenv("MODEL_PROFILE_OVERRIDES", json.dumps(overrides))
        profile = build_profile("openai", "qwen/qwen4-35b-a3b")
        assert profile.capability_for("coding") == 0.99
        assert profile.cost_in_per_mtok == 0.25
        assert profile.cost_out_per_mtok == 1.0
        assert profile.latency_prior == "fast"
        assert profile.tier == "strong"
        assert "MODEL_PROFILE_OVERRIDES" in profile.cost_source


class TestAnalyticsSpend:
    def test_spend_and_savings_computed_from_token_rows(self, tmp_path):
        db = DatabaseRepository(db_path=str(tmp_path / "spend.db"))
        cheap_model = "openai/gpt-oss-20b"
        with _activate(groq=True):
            strongest = strongest_profile(build_registry())
            assert strongest is not None
            actual_each = costing.actual_cost_usd("groq", cheap_model, 500, 500)
            baseline_each = costing.baseline_cost_usd("groq", cheap_model, 500, 500)
        assert actual_each is not None and baseline_each is not None

        for i in range(2):
            db.save_request(
                {
                    "id": f"cheap-{i}",
                    "created_at": "2026-12-01T00:00:00+00:00",
                    "category": "general",
                    "classifier_version": "rule_v1",
                    "routing_mode": "auto",
                    "selected_provider": "groq",
                    "selected_model": cheap_model,
                    "final_provider": "groq",
                    "final_model": cheap_model,
                    "routing_reason": "test",
                    "latency_ms": 100.0,
                    "status": "success",
                    "fallback_used": False,
                    "error_type": None,
                    "input_tokens": 500,
                    "output_tokens": 500,
                    "classification_confidence": 0.9,
                    "prompt": "hello",
                    "cost_usd": actual_each,
                    "estimated_cost_usd": actual_each,
                    "baseline_cost_usd": baseline_each,
                    "routing_overhead_ms": 2.5,
                    "escalation_used": False,
                }
            )

        analytics = db.get_analytics(days=30)
        assert analytics.actual_spend_usd == pytest.approx(actual_each * 2)
        assert analytics.baseline_spend_usd == pytest.approx(baseline_each * 2)
        assert analytics.savings_usd == pytest.approx((baseline_each - actual_each) * 2)
        assert analytics.savings_pct == pytest.approx(
            (baseline_each - actual_each) * 2 / (baseline_each * 2), rel=1e-3
        )
        assert analytics.pricing_complete is True
        assert analytics.router_avg_overhead_ms == pytest.approx(2.5)
        assert analytics.escalation_count == 0
        assert set(analytics.spend_by_model) == {cheap_model}
        assert analytics.spend_by_model[cheap_model] == pytest.approx(actual_each * 2)

    def test_unpriced_success_withholds_savings(self, tmp_path):
        db = DatabaseRepository(db_path=str(tmp_path / "unpriced.db"))
        db.save_request(
            {
                "id": "no-tokens",
                "created_at": "2026-12-01T00:00:00+00:00",
                "category": "general",
                "classifier_version": "rule_v1",
                "routing_mode": "auto",
                "selected_provider": "openai",
                "selected_model": settings.provider_default_model("openai"),
                "final_provider": "openai",
                "final_model": settings.provider_default_model("openai"),
                "routing_reason": "test",
                "latency_ms": 100.0,
                "status": "success",
                "fallback_used": False,
                "error_type": None,
                "input_tokens": None,
                "output_tokens": None,
                "classification_confidence": None,
                "prompt": "hello",
                "cost_usd": None,
                "estimated_cost_usd": None,
                "baseline_cost_usd": None,
                "routing_overhead_ms": None,
                "escalation_used": False,
            }
        )
        analytics = db.get_analytics(days=30)
        assert analytics.pricing_complete is False
        assert analytics.unpriced_requests == 1
        # Savings are withheld rather than computed from partial data.
        assert analytics.savings_usd is None
        assert analytics.savings_pct is None


class TestEmptyAnswerNeverSucceeds:
    def test_openai_empty_content_raises_provider_unavailable(self):
        """finish_reason=length with no answer text must fail (and be
        fallback-eligible), not return an empty success."""
        provider = OpenAIProvider(model="test-model", api_key="test-key")
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [
                {"message": {"content": ""}, "finish_reason": "length"}
            ],
            "usage": {"prompt_tokens": 22, "completion_tokens": 64},
        }
        mock_client = MagicMock()
        mock_client.__enter__.return_value = mock_client
        mock_client.post.return_value = mock_response

        with (
            patch.object(settings, "CLOUD_ENABLED", True),
            patch("app.providers.openai_provider.httpx.Client", return_value=mock_client),
            pytest.raises(ProviderUnavailable) as excinfo,
        ):
            provider.generate("Write code.", max_tokens=64)

        assert "max_tokens" in str(excinfo.value)
        assert "reasoning" in str(excinfo.value)

    def test_openai_whitespace_content_also_fails(self):
        provider = OpenAIProvider(model="test-model", api_key="test-key")
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "   \n"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 3},
        }
        mock_client = MagicMock()
        mock_client.__enter__.return_value = mock_client
        mock_client.post.return_value = mock_response

        with (
            patch.object(settings, "CLOUD_ENABLED", True),
            patch("app.providers.openai_provider.httpx.Client", return_value=mock_client),
            pytest.raises(ProviderUnavailable),
        ):
            provider.generate("hi")

    def test_openai_valid_content_still_succeeds(self):
        provider = OpenAIProvider(model="test-model", api_key="test-key")
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "42"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 2},
        }
        mock_client = MagicMock()
        mock_client.__enter__.return_value = mock_client
        mock_client.post.return_value = mock_response

        with (
            patch.object(settings, "CLOUD_ENABLED", True),
            patch("app.providers.openai_provider.httpx.Client", return_value=mock_client),
        ):
            result = provider.generate("What is the answer?")

        assert result.text == "42"
        assert result.input_tokens == 10
        assert result.output_tokens == 2
