"""
Tests for the multi-dimensional decision engine, confidence/quality
escalation, list-price costing, and empty-answer provider handling.

These cover the routing-intelligence layer: a cheap model must not win
merely by being cheap, uncertain classifications must escalate to the
strongest target, spend must be derived from real token counts, and an
empty model answer must never be recorded as a success.
"""

from __future__ import annotations

from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

from app.classifiers import RuleBasedClassifier
from app.classifiers.dimensions import analyze_prompt
from app.config import settings
from app.providers.base import ProviderUnavailable
from app.providers.openai_provider import OpenAIProvider
from app.router.decision_engine import DecisionEngine
from app.router.model_registry import (
    build_registry,
    cheapest_profile,
    find_profile,
    strongest_profile,
)
from app.schemas import RoutingMode, TaskCategory
from app.services import costing
from app.storage.database import DatabaseRepository


def _engine() -> DecisionEngine:
    """Decision engine with availability probes forced True (no network)."""
    engine = DecisionEngine(db=None)
    engine._availability._probe = lambda profile: True
    engine._availability._ttl = 1e9
    return engine


@contextmanager
def _two_targets():
    """
    Enable the OpenAI-compatible target so the registry holds both a local
    and a cloud model. conftest disables cloud providers for isolation, but
    these tests are specifically about multi-target routing decisions.
    Deterministic regardless of whether a real .env key exists.
    """
    with (
        patch.object(settings, "OPENAI_ENABLED", True),
        patch.object(settings, "OPENAI_API_KEY", "nvapi-test-key"),
    ):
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
    def test_registry_has_local_and_strong_targets(self):
        with _two_targets():
            profiles = build_registry()
            assert len(profiles) >= 2
            assert any(p.kind == "local" for p in profiles)
            assert cheapest_profile(profiles).kind == "local"  # local = $0 API spend
            assert strongest_profile(profiles) is not None

    def test_hard_prompt_never_routed_to_cheapest(self):
        """Capability gate: a high-accuracy reasoning prompt must not win
        on cost alone — the cheapest model must be excluded by the gate."""
        with _two_targets():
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

    def test_easy_prompt_stays_local_when_preferred(self):
        with _two_targets():
            decision, _, dims = _decide("Summarize this in one sentence.")
            assert dims.complexity == "low"
            chosen = find_profile(
                build_registry(), decision.decision.provider, decision.decision.model
            )
            assert chosen is not None
            assert chosen.kind == "local", "low-complexity prompt should use the local target"

    def test_low_confidence_escalates_to_strongest(self):
        """Confidence-based fallback: an uncertain classification must not
        decide between models — the strongest target is chosen instead."""
        with _two_targets():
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
            assert decision.decision.provider == strongest.provider
            assert decision.decision.model == strongest.model
            assert "escalated" in decision.decision.reason

    def test_manual_mode_keeps_legacy_behaviour(self):
        decision, _, _ = _decide(
            "anything",
            mode=RoutingMode.MANUAL,
            manual_provider="ollama",
            manual_model="custom-model",
        )
        assert decision.decision.provider == "ollama"
        assert decision.decision.model == "custom-model"
        assert decision.decision.is_automatic is False
        assert "manually selected" in decision.decision.reason

    def test_reason_includes_scores_and_gate(self):
        decision, _, _ = _decide("Write a Python function to sort a list.")
        reason = decision.decision.reason
        assert "score" in reason
        assert "gate" in reason
        assert "quality" in reason and "cost" in reason and "latency" in reason

    def test_escalation_target_is_stronger_distinct(self):
        with _two_targets():
            decision, _, _ = _decide("Summarize this in one sentence.")
            chosen = find_profile(
                build_registry(), decision.decision.provider, decision.decision.model
            )
            assert decision.escalation_target is not None, (
                "with two targets, a local primary must reserve a stronger escalation target"
            )
            assert (
                decision.escalation_target.provider,
                decision.escalation_target.model,
            ) != (chosen.provider, chosen.model)


class TestCosting:
    def test_local_target_costs_zero(self):
        assert costing.actual_cost_usd("ollama", settings.OLLAMA_MODEL, 1000, 1000) == 0.0

    def test_actual_matches_published_price(self):
        with _two_targets():
            profiles = build_registry()
            cloud = next((p for p in profiles if p.kind == "cloud"), None)
            assert cloud is not None
            expected = (500 * cloud.cost_in_per_mtok + 500 * cloud.cost_out_per_mtok) / 1_000_000
            actual = costing.actual_cost_usd(cloud.provider, cloud.model, 500, 500)
            assert actual == pytest.approx(expected)

    def test_baseline_reprices_same_tokens_on_strongest(self):
        with _two_targets():
            cheapest = cheapest_profile(build_registry())
            strongest = strongest_profile(build_registry())
            baseline = costing.baseline_cost_usd(cheapest.provider, cheapest.model, 500, 500)
            assert baseline is not None
            assert cheapest.key != strongest.key
            assert baseline > 0
            # Baseline equals actual when the strongest target is the one used.
            assert costing.baseline_cost_usd(
                strongest.provider, strongest.model, 500, 500
            ) == costing.actual_cost_usd(strongest.provider, strongest.model, 500, 500)

    def test_unpriced_rows_stay_none(self):
        assert costing.actual_cost_usd("unknown", "nope", 100, 100) is None
        assert costing.actual_cost_usd("ollama", settings.OLLAMA_MODEL, None, 100) is None

    def test_estimate_is_upper_bound_for_local(self):
        est = costing.estimated_cost_usd("ollama", settings.OLLAMA_MODEL, "hello world", 512)
        assert est == 0.0


class TestAnalyticsSpend:
    def test_spend_and_savings_computed_from_token_rows(self, tmp_path):
        db = DatabaseRepository(db_path=str(tmp_path / "spend.db"))
        strongest = strongest_profile(build_registry())

        # Two priced rows on the cheapest (local, $0) target.
        for i in range(2):
            db.save_request(
                {
                    "id": f"local-{i}",
                    "created_at": "2026-12-01T00:00:00+00:00",
                    "category": "general",
                    "classifier_version": "rule_v1",
                    "routing_mode": "auto",
                    "selected_provider": "ollama",
                    "selected_model": settings.OLLAMA_MODEL,
                    "final_provider": "ollama",
                    "final_model": settings.OLLAMA_MODEL,
                    "routing_reason": "test",
                    "latency_ms": 100.0,
                    "status": "success",
                    "fallback_used": False,
                    "error_type": None,
                    "input_tokens": 500,
                    "output_tokens": 500,
                    "classification_confidence": 0.9,
                    "prompt": "hello",
                    "cost_usd": 0.0,
                    "estimated_cost_usd": 0.0,
                    "baseline_cost_usd": 0.000325,
                    "routing_overhead_ms": 2.5,
                    "escalation_used": False,
                }
            )

        analytics = db.get_analytics(days=30)
        assert analytics.actual_spend_usd == 0.0
        assert analytics.baseline_spend_usd == pytest.approx(0.00065)
        assert analytics.savings_usd == pytest.approx(0.00065)
        assert analytics.savings_pct == pytest.approx(1.0)
        assert analytics.pricing_complete is True
        assert analytics.router_avg_overhead_ms == pytest.approx(2.5)
        assert analytics.escalation_count == 0
        assert strongest is not None
        assert analytics.spend_by_model == {settings.OLLAMA_MODEL: 0.0}

    def test_unpriced_success_withholds_savings(self, tmp_path):
        db = DatabaseRepository(db_path=str(tmp_path / "unpriced.db"))
        db.save_request(
            {
                "id": "no-tokens",
                "created_at": "2026-12-01T00:00:00+00:00",
                "category": "general",
                "classifier_version": "rule_v1",
                "routing_mode": "auto",
                "selected_provider": "ollama",
                "selected_model": settings.OLLAMA_MODEL,
                "final_provider": "ollama",
                "final_model": settings.OLLAMA_MODEL,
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
            patch.object(settings, "OPENAI_ENABLED", True),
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
            patch.object(settings, "OPENAI_ENABLED", True),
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
            patch.object(settings, "OPENAI_ENABLED", True),
            patch("app.providers.openai_provider.httpx.Client", return_value=mock_client),
        ):
            result = provider.generate("What is the answer?")

        assert result.text == "42"
        assert result.input_tokens == 10
        assert result.output_tokens == 2
