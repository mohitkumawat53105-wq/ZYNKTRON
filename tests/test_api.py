"""
Integration tests for FastAPI endpoints.
"""

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from unittest.mock import MagicMock, patch

import pytest

from app.config import settings
from app.main import UI_AVAILABLE
from app.router.decision_engine import _AvailabilityCache
from app.schemas import ProviderResponse
from app.services.orchestrator import ModelDiscoveryResult


@contextmanager
def _active_cloud(*, openai: bool = True, groq: bool = False):
    """Activate fake server-side cloud providers and skip live probes."""
    with ExitStack() as stack:
        stack.enter_context(
            patch.object(_AvailabilityCache, "_probe", staticmethod(lambda profile: True))
        )
        if openai:
            stack.enter_context(patch.object(settings, "CLOUD_ENABLED", True))
            stack.enter_context(patch.object(settings, "CLOUD_API_KEY", "nvapi-test-key"))
        if groq:
            stack.enter_context(patch.object(settings, "GROQ_ENABLED", True))
            stack.enter_context(patch.object(settings, "GROQ_API_KEY", "gsk-test-key"))
        yield


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


class TestModelsEndpoint:
    def test_models_returns_configured_targets(self, client):
        response = client.get("/models")
        assert response.status_code == 200
        data = response.json()
        assert "models" in data
        assert len(data["models"]) == 5  # 3 NIM defaults + 2 Groq defaults
        providers = {model["provider"] for model in data["models"]}
        assert providers == {"openai", "groq"}
        assert all(model["kind"] == "cloud" for model in data["models"])
        assert all(model["available"] is False for model in data["models"])
        assert all(model["verification"] == "not_configured" for model in data["models"])

    def test_model_discovery_requires_a_key(self, client):
        response = client.post("/models/discover")
        assert response.status_code == 400

    @patch("app.api.routes.orchestrator.discover_models")
    def test_model_discovery_returns_catalog_without_echoing_key(
        self, mock_discover, client
    ):
        mock_discover.return_value = ModelDiscoveryResult(
            models=[
                {"id": "qwen/qwen4-35b-a3b", "owned_by": "qwen", "created": 1},
                {
                    "id": "nvidia/nemotron-3.5-super-vl-120b-a12b",
                    "owned_by": "nvidia",
                    "created": 2,
                },
            ],
            validated=True,
            detail="Key verified with a one-token test request.",
        )
        key = "nvapi-user-supplied-key"
        response = client.post(
            "/models/discover", headers={"X-Provider-API-Key": key}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["provider"] == "openai"
        assert data["base_url"] == settings.provider_base_url("openai")
        assert data["count"] == 2
        assert [model["id"] for model in data["models"]] == [
            "qwen/qwen4-35b-a3b",
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
        ]
        assert data["validated"] is True
        assert "one-token" in data["validation_detail"]
        assert key not in str(data)
        mock_discover.assert_called_once_with(key, provider="openai")

    @patch("app.api.routes.orchestrator.discover_models")
    def test_model_discovery_supports_groq_provider(self, mock_discover, client):
        mock_discover.return_value = ModelDiscoveryResult(
            models=[{"id": "openai/gpt-oss-20b", "owned_by": "openai", "created": 1}],
            validated=True,
            detail="Key verified with a one-token test request to 'openai/gpt-oss-20b'.",
        )
        key = "gsk-user-supplied-key"
        response = client.post(
            "/models/discover?provider=groq",
            headers={"X-Provider-API-Key": key},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["provider"] == "groq"
        assert data["base_url"] == settings.provider_base_url("groq")
        assert [model["id"] for model in data["models"]] == ["openai/gpt-oss-20b"]
        assert key not in str(data)
        mock_discover.assert_called_once_with(key, provider="groq")

    @patch("app.api.routes.orchestrator.discover_models")
    def test_model_discovery_rejects_unsupported_provider(self, mock_discover, client):
        response = client.post(
            "/models/discover?provider=ollama",
            headers={"X-Provider-API-Key": "some-key"},
        )
        assert response.status_code == 400
        assert "Unsupported provider" in response.json()["detail"]
        mock_discover.assert_not_called()

    @patch("app.api.routes.orchestrator.discover_models")
    def test_model_discovery_rejects_invalid_key(self, mock_discover, client):
        from app.providers import ProviderAuthenticationError

        mock_discover.side_effect = ProviderAuthenticationError(
            "Authentication failed (HTTP 401)."
        )
        key = "nvapi-invalid-key"
        response = client.post(
            "/models/discover", headers={"X-Provider-API-Key": key}
        )
        assert response.status_code == 401
        assert key not in response.text


class TestRouteEndpoint:
    def test_route_validation_empty_prompt(self, client):
        response = client.post("/route", json={"prompt": ""})
        assert response.status_code == 422

    def test_route_auto_without_active_targets_returns_400(self, client):
        response = client.post(
            "/route",
            json={"prompt": "Summarize this in one sentence.", "mode": "auto"},
        )
        assert response.status_code == 400
        assert "No active cloud model targets" in response.json()["detail"]

    @patch("app.router.fallback.get_provider")
    def test_route_auto_generation_success(self, mock_get_provider, client):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = ProviderResponse(
            text="def fib(n): return n if n <= 1 else fib(n-1) + fib(n-2)",
            provider="openai",
            model="qwen/qwen4-35b-a3b",
            input_tokens=15,
            output_tokens=30,
        )
        mock_get_provider.return_value = mock_provider

        with _active_cloud():
            response = client.post(
                "/route",
                json={
                    "prompt": "Write a python function to compute fibonacci numbers.",
                    "mode": "auto",
                },
            )
        assert response.status_code == 200
        data = response.json()
        assert data["category"] == "coding"
        assert data["routing_mode"] == "auto"
        assert data["status"] == "success"
        assert "fib" in data["response_text"]
        assert data["fallback_used"] is False
        assert data["selected_provider"] in ("openai", "groq")
        assert "latency_ms" in data

    @patch("app.router.fallback.get_provider")
    def test_route_manual_mode(self, mock_get_provider, client):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = ProviderResponse(
            text="Manual response text",
            provider="openai",
            model="custom-manual-model",
        )
        mock_get_provider.return_value = mock_provider

        response = client.post(
            "/route",
            json={
                "prompt": "Hello world",
                "mode": "manual",
                "provider": "openai",
                "model": "custom-manual-model",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["routing_mode"] == "manual"
        assert data["selected_provider"] == "openai"
        assert data["selected_model"] == "custom-manual-model"
        assert mock_get_provider.call_args.args[0] == "openai"

    def test_route_manual_unsupported_provider_returns_400(self, client):
        response = client.post(
            "/route",
            json={
                "prompt": "Hello world",
                "mode": "manual",
                "provider": "ollama",
                "model": "qwen3.5:4b",
            },
        )
        assert response.status_code == 400
        assert "Unsupported provider" in response.json()["detail"]

    @patch("app.router.fallback.get_provider")
    def test_route_forwards_bring_your_own_key_default_openai(
        self, mock_get_provider, client
    ):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = ProviderResponse(
            text="BYOK response",
            provider="openai",
            model="qwen/qwen4-35b-a3b",
        )
        mock_get_provider.return_value = mock_provider
        key = "nvapi-user-supplied-key"

        response = client.post(
            "/route",
            headers={"X-Provider-API-Key": key},
            json={
                "prompt": "Hello from a BYOK request",
                "mode": "manual",
                "provider": "openai",
                "model": "qwen/qwen4-35b-a3b",
                "allow_fallback": False,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert key not in str(data)
        assert mock_get_provider.call_args.kwargs["api_key"] == key

    @patch("app.router.fallback.get_provider")
    def test_route_byok_groq_provider_header_is_forwarded(
        self, mock_get_provider, client
    ):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = ProviderResponse(
            text="Groq BYOK response",
            provider="groq",
            model="openai/gpt-oss-20b",
        )
        mock_get_provider.return_value = mock_provider
        key = "gsk-user-supplied-key"

        response = client.post(
            "/route",
            headers={
                "X-Provider-API-Key": key,
                "X-Provider-Name": "groq",
            },
            json={
                "prompt": "Hello from a Groq BYOK request",
                "mode": "manual",
                "provider": "groq",
                "model": "openai/gpt-oss-20b",
                "allow_fallback": False,
            },
        )
        assert response.status_code == 200
        assert response.json()["status"] == "success"
        assert mock_get_provider.call_args.args[0] == "groq"
        assert mock_get_provider.call_args.kwargs["api_key"] == key

    @patch("app.router.fallback.get_provider")
    def test_route_byok_invalid_provider_header_returns_400(
        self, mock_get_provider, client
    ):
        response = client.post(
            "/route",
            headers={
                "X-Provider-API-Key": "some-key",
                "X-Provider-Name": "ollama",
            },
            json={"prompt": "Hello", "mode": "auto", "allow_fallback": False},
        )
        assert response.status_code == 400
        assert "Unsupported provider" in response.json()["detail"]
        mock_get_provider.assert_not_called()


class TestHistoryAndAnalytics:
    def test_history_and_analytics_flow(self, client):
        hist_res = client.get("/history?limit=10")
        assert hist_res.status_code == 200
        assert "records" in hist_res.json()

        analytics_res = client.get("/analytics")
        assert analytics_res.status_code == 200
        assert "total_requests" in analytics_res.json()


class TestEnrichedApiContract:
    def test_models_expose_registry_metadata(self, client):
        data = client.get("/models").json()
        assert data["checked_at"]
        assert data["models"]
        for model in data["models"]:
            assert {
                "kind",
                "configured",
                "enabled",
                "reachable",
                "verification",
                "tier",
                "is_default",
                "detail",
            } <= set(model)
            assert model["kind"] == "cloud"
            assert model["tier"] in ("fast", "balanced", "strong")

    def test_system_info_never_exposes_secrets(self, client):
        with (
            patch.object(settings, "CLOUD_API_KEY", "nvapi-super-secret-value"),
            patch.object(settings, "GROQ_API_KEY", "gsk-super-secret-value"),
        ):
            response = client.get("/system/info")
        assert response.status_code == 200
        data = response.json()
        assert data["version"]
        assert "cloud_configured" in data
        assert "cloud_provider" in data
        assert "store_prompts" in data
        assert "ollama" not in str(data).lower()
        assert "gemini" not in str(data).lower()
        assert "nvapi-super-secret-value" not in str(data)
        assert "gsk-super-secret-value" not in str(data)
        providers = {entry["provider"]: entry for entry in data["providers"]}
        assert set(providers) == {"openai", "groq"}
        assert providers["openai"]["credential_env"] == "CLOUD_API_KEY"
        assert providers["groq"]["credential_env"] == "GROQ_API_KEY"
        assert providers["groq"]["base_url"] == settings.provider_base_url("groq")
        assert data["active_providers"] == []

    def test_system_info_cloud_model_reflects_effective_tiered_default(self, client):
        with (
            patch.object(settings, "CLOUD_MODELS", "fast/model, strong/model"),
            patch.object(settings, "CLOUD_MODEL", "stale/legacy-model"),
        ):
            data = client.get("/system/info").json()
            listed = client.get("/models").json()["models"]
        assert data["cloud_model"] == "strong/model"
        providers = {entry["provider"]: entry for entry in data["providers"]}
        assert providers["openai"]["default_model"] == "strong/model"
        assert [m["model"] for m in listed if m["provider"] == "openai"] == [
            "fast/model",
            "strong/model",
        ]

    def test_system_info_distinct_fallback_flag_tracks_active_targets(self, client):
        assert client.get("/system/info").json()["distinct_fallback_configured"] is False
        with (
            patch.object(settings, "CLOUD_ENABLED", True),
            patch.object(settings, "CLOUD_API_KEY", "nvapi-test-key"),
        ):
            data = client.get("/system/info").json()
        # A single active provider already ships 3 distinct tiered models.
        assert data["active_providers"] == ["openai"]
        assert data["distinct_fallback_configured"] is True
        assert data["cloud_active"] is True

    def test_experiments_returns_real_reports(self, client):
        response = client.get("/experiments")
        assert response.status_code == 200
        data = response.json()
        assert data["classification"]["available"] is True
        assert data["routing"]["available"] is True
        assert data["classification"]["report"]["dataset_size"] == 120
        assert data["dataset_size"] == 120

    @patch("app.router.fallback.get_provider")
    def test_provider_failure_is_200_with_metadata(self, mock_get_provider, client):
        from app.providers import ProviderUnavailable

        mock_provider = MagicMock()
        mock_provider.generate.side_effect = ProviderUnavailable("Cloud is offline")
        mock_get_provider.return_value = mock_provider

        with _active_cloud():
            response = client.post(
                "/route",
                json={
                    "prompt": "A short general question for a failure probe.",
                    "mode": "auto",
                    "allow_fallback": False,
                },
            )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "failure"
        assert data["error_type"] == "ProviderUnavailable"
        assert "offline" in data["error_message"]

    @patch("app.router.fallback.get_provider")
    def test_generation_options_are_forwarded(self, mock_get_provider, client):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = ProviderResponse(
            text="Option echo",
            provider="openai",
            model="qwen/qwen4-35b-a3b",
            input_tokens=3,
            output_tokens=4,
        )
        mock_get_provider.return_value = mock_provider

        with _active_cloud():
            response = client.post(
                "/route",
                json={
                    "prompt": "Explain a binary tree in one sentence.",
                    "mode": "auto",
                    "allow_fallback": False,
                    "system_prompt": "Be concise.",
                    "temperature": 0.7,
                    "max_tokens": 256,
                    "top_p": 0.8,
                },
            )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["input_tokens"] == 3
        assert data["output_tokens"] == 4
        mock_provider.generate.assert_called_once()
        kwargs = mock_provider.generate.call_args.kwargs
        assert kwargs["system_prompt"] == "Be concise."
        assert kwargs["temperature"] == 0.7
        assert kwargs["max_tokens"] == 256
        assert kwargs["top_p"] == 0.8

    @patch("app.router.fallback.get_provider")
    def test_history_search_and_prompt_storage(self, mock_get_provider, client):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = ProviderResponse(
            text="Stored prompt response",
            provider="openai",
            model="qwen/qwen4-35b-a3b",
        )
        mock_get_provider.return_value = mock_provider

        unique = "searchable-prompt-marker-42"
        with _active_cloud():
            route_response = client.post(
                "/route",
                json={
                    "prompt": f"Summarize this {unique} in one sentence.",
                    "mode": "auto",
                    "allow_fallback": False,
                },
            )
        assert route_response.status_code == 200

        history = client.get(f"/history?search={unique}")
        assert history.status_code == 200
        data = history.json()
        assert data["total"] >= 1
        assert data["records"][0]["prompt"].startswith("Summarize this")
        assert data["limit"] == 20
        assert data["offset"] == 0
        assert "has_more" in data

    def test_analytics_exposes_time_series_and_percentiles(self, client):
        data = client.get("/analytics?days=7").json()
        assert data["days"] == 7
        assert len(data["requests_by_day"]) == 7
        assert "latency_p90_ms" in data
        assert "latency_by_provider" in data
        assert "latency_by_model" in data
        assert "error_breakdown" in data
        assert "total_input_tokens" in data
        assert "total_output_tokens" in data


@pytest.mark.skipif(not UI_AVAILABLE, reason="frontend/dist is not built")
class TestUiShellServing:
    """
    The built UI and the API share paths (/models, /history, /analytics,
    /experiments). The Accept header decides who answers: a browser
    navigation or refresh asks for text/html and must receive the app shell,
    while JSON clients keep receiving API responses on the same path.
    """

    def test_browser_navigation_gets_the_app_shell(self, client):
        browser_accept = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        for path in ("/history", "/models", "/analytics", "/experiments", "/playground"):
            response = client.get(path, headers={"Accept": browser_accept})
            assert response.status_code == 200, path
            assert response.headers["content-type"].startswith("text/html"), path
            assert '<div id="root">' in response.text, path

    def test_json_client_still_receives_api_data(self, client):
        response = client.get("/history", headers={"Accept": "application/json"})
        assert response.status_code == 200
        payload = response.json()
        assert "records" in payload and "total" in payload

    def test_default_accept_header_still_reaches_the_api(self, client):
        # httpx and curl send Accept: */*, which must never be mistaken for
        # a browser page load.
        response = client.get("/models", headers={"Accept": "*/*"})
        assert response.status_code == 200
        assert "models" in response.json()

    def test_colliding_paths_vary_on_accept_and_are_not_stored(self, client):
        # A navigation caches the shell for /experiments; the dashboard then
        # fetches the same URL as JSON. Without Vary: Accept and no-store,
        # the browser can replay the cached HTML and the page renders empty.
        browser_accept = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        shell = client.get("/experiments", headers={"Accept": browser_accept})
        api = client.get("/experiments", headers={"Accept": "application/json"})

        assert shell.headers["content-type"].startswith("text/html")
        assert api.headers["content-type"].startswith("application/json")
        for response in (shell, api):
            assert "accept" in response.headers["vary"].lower()
            assert response.headers["cache-control"] == "no-store"
