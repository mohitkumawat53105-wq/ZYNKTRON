"""Cloud provider environment aliases.

The public contract is CLOUD_*, but existing deployments still set OPENAI_*.
These tests pin the compatibility rules: a CLOUD_* value wins, and a blank
CLOUD_* variable must not erase a populated legacy alias.
"""

from app.config import _env_bool_first, _env_first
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
