"""Cloud provider configuration and environment alias rules.

The public contract is CLOUD_* (primary provider id "openai") and GROQ_* for
the second provider. Legacy OPENAI_* aliases still work, a CLOUD_* value wins,
and a blank CLOUD_* variable must not erase a populated legacy alias.
"""

from unittest.mock import patch

import pytest

from app.config import (
    DEFAULT_GROQ_MODELS,
    DEFAULT_OPENAI_MODELS,
    SUPPORTED_PROVIDERS,
    Settings,
    _env_bool_first,
    _env_first,
    _split_models,
    settings,
)
from app.router.model_registry import _env_float_first


def test_cloud_env_falls_back_to_legacy_alias(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "legacy-key")
    monkeypatch.delenv("CLOUD_API_KEY", raising=False)

    assert _env_first("CLOUD_API_KEY", "OPENAI_API_KEY") == "legacy-key"

    monkeypatch.setenv("CLOUD_API_KEY", "")

    assert _env_first("CLOUD_API_KEY", "OPENAI_API_KEY") == "legacy-key"


def test_cloud_env_takes_precedence_over_legacy_alias(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "legacy-key")
    monkeypatch.setenv("CLOUD_API_KEY", "cloud-key")

    assert _env_first("CLOUD_API_KEY", "OPENAI_API_KEY") == "cloud-key"


def test_cloud_enabled_alias_uses_first_explicit_value(monkeypatch):
    monkeypatch.delenv("CLOUD_ENABLED", raising=False)
    monkeypatch.setenv("OPENAI_ENABLED", "true")

    assert _env_bool_first(("CLOUD_ENABLED", "OPENAI_ENABLED"), False) is True

    monkeypatch.setenv("CLOUD_ENABLED", "false")

    assert _env_bool_first(("CLOUD_ENABLED", "OPENAI_ENABLED"), False) is False


def test_cloud_price_alias_falls_back_to_legacy_value(monkeypatch):
    monkeypatch.setenv("OPENAI_PRICE_INPUT_PER_MTOK", "1.25")
    monkeypatch.delenv("CLOUD_PRICE_INPUT_PER_MTOK", raising=False)

    assert _env_float_first(
        ("CLOUD_PRICE_INPUT_PER_MTOK", "OPENAI_PRICE_INPUT_PER_MTOK"), 0.60
    ) == 1.25

    monkeypatch.setenv("CLOUD_PRICE_INPUT_PER_MTOK", "0.95")

    assert _env_float_first(
        ("CLOUD_PRICE_INPUT_PER_MTOK", "OPENAI_PRICE_INPUT_PER_MTOK"), 0.60
    ) == 0.95


def test_supported_providers_are_cloud_only():
    assert SUPPORTED_PROVIDERS == ("openai", "groq")
    assert "ollama" not in SUPPORTED_PROVIDERS


def test_default_model_lists_are_tiered_and_avoid_broken_default():
    assert DEFAULT_OPENAI_MODELS == (
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
        "qwen/qwen4-35b-a3b",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
    )
    assert "nvidia/nemotron-3-ultra-550b-a55b" not in DEFAULT_OPENAI_MODELS
    assert DEFAULT_GROQ_MODELS == ("openai/gpt-oss-20b", "openai/gpt-oss-120b")
    # No retired Groq models are shipped as defaults.
    assert all("llama-3" not in model for model in DEFAULT_GROQ_MODELS)


def test_split_models_preserves_order_and_dedupes():
    assert _split_models(" a , b,,a,c ") == ["a", "b", "c"]
    assert _split_models("   ") == []


def test_normalize_provider_accepts_case_and_whitespace():
    assert settings.normalize_provider(" OpenAI ") == "openai"
    assert settings.normalize_provider("GROQ") == "groq"
    with pytest.raises(ValueError) as excinfo:
        settings.normalize_provider("ollama")
    message = str(excinfo.value)
    assert "Unsupported provider" in message
    assert "ollama" not in message.split("Supported providers:")[1]


def test_provider_models_prefer_list_over_single_model():
    with (
        patch.object(settings, "CLOUD_MODELS", "model-a, model-b"),
        patch.object(settings, "GROQ_MODELS", "gpt-a, gpt-b"),
    ):
        assert settings.provider_models("openai") == ["model-a", "model-b"]
        assert settings.provider_models("groq") == ["gpt-a", "gpt-b"]
        assert settings.provider_default_model("openai") == "model-b"
        assert settings.provider_default_model("groq") == "gpt-b"


def test_single_legacy_model_still_works_when_explicit():
    with (
        patch.object(settings, "CLOUD_MODELS", ""),
        patch.object(settings, "CLOUD_MODEL", "legacy/single-model"),
        patch.object(Settings, "_CLOUD_MODEL_EXPLICIT", True),
    ):
        assert settings.provider_models("openai") == ["legacy/single-model"]


def test_provider_credentials_and_endpoints_are_separate():
    with (
        patch.object(settings, "CLOUD_API_KEY", "nvapi-first"),
        patch.object(settings, "GROQ_API_KEY", "gsk-second"),
        patch.object(settings, "CLOUD_BASE_URL", "https://integrate.api.nvidia.com/v1/"),
        patch.object(settings, "GROQ_BASE_URL", "https://api.groq.com/openai/v1/"),
    ):
        assert settings.provider_api_key("openai") == "nvapi-first"
        assert settings.provider_api_key("groq") == "gsk-second"
        assert settings.provider_base_url("openai") == "https://integrate.api.nvidia.com/v1"
        assert settings.provider_base_url("groq") == "https://api.groq.com/openai/v1"
        assert settings.provider_credential_env("openai") == "CLOUD_API_KEY"
        assert settings.provider_credential_env("groq") == "GROQ_API_KEY"
        assert settings.provider_enabled_env("openai") == "CLOUD_ENABLED"
        assert settings.provider_enabled_env("groq") == "GROQ_ENABLED"


def test_provider_active_requires_key_and_enable():
    with (
        patch.object(settings, "CLOUD_API_KEY", "nvapi-first"),
        patch.object(settings, "CLOUD_ENABLED", True),
        patch.object(settings, "GROQ_API_KEY", "gsk-second"),
        patch.object(settings, "GROQ_ENABLED", False),
    ):
        assert settings.provider_configured("openai") is True
        assert settings.provider_active("openai") is True
        assert settings.provider_configured("groq") is True
        assert settings.provider_active("groq") is False
        assert settings.active_providers == ["openai"]
        assert settings.cloud_active is True
        assert settings.groq_active is False


def test_active_providers_can_include_both_cloud_providers():
    with (
        patch.object(settings, "CLOUD_API_KEY", "nvapi-first"),
        patch.object(settings, "CLOUD_ENABLED", True),
        patch.object(settings, "GROQ_API_KEY", "gsk-second"),
        patch.object(settings, "GROQ_ENABLED", True),
    ):
        assert settings.active_providers == ["openai", "groq"]
