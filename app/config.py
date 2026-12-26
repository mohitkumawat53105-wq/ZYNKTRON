"""
ZYNKTRON — Centralized configuration.

All settings are loaded from environment variables (via .env file).
No secrets are hardcoded. Every setting has a sensible default so the
app can start without any .env file; cloud routing stays disabled until
a provider key is configured AND that provider is explicitly enabled.

Providers (both OpenAI-compatible):
  * openai — primary cloud endpoint (NVIDIA NIM by default). Keeps the
    historical provider id "openai" and the CLOUD_* / legacy OPENAI_* env
    names for backward compatibility with existing history and deployments.
  * groq   — second cloud endpoint for cross-provider fallback, configured
    with GROQ_* env vars.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (two levels up from this file)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env")

# Ordered provider ids. "openai" is the historical wire id for the primary
# OpenAI-compatible cloud endpoint (NVIDIA NIM by default).
SUPPORTED_PROVIDERS: tuple[str, ...] = ("openai", "groq")

DEFAULT_OPENAI_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_OPENAI_MODELS: tuple[str, ...] = (
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
    "qwen/qwen4-35b-a3b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
)
DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODELS: tuple[str, ...] = (
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
)


def _env_bool(name: str, default: bool = False) -> bool:
    """Read a boolean environment variable without surprising truthiness."""
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_first(*names: str, default: str = "") -> str:
    """Return the first non-empty value among aliases, else the default."""
    for name in names:
        raw = os.getenv(name)
        if raw is not None and raw.strip():
            return raw.strip()
    return default


def _env_bool_first(names: tuple[str, ...], default: bool = False) -> bool:
    """Return the first explicitly set boolean among aliases."""
    for name in names:
        raw = os.getenv(name)
        if raw is not None and raw.strip():
            return raw.strip().lower() in ("1", "true", "yes", "on")
    return default


def _split_models(raw: str) -> list[str]:
    """Parse a comma-separated model list, preserving order and dropping blanks."""
    seen: set[str] = set()
    models: list[str] = []
    for part in raw.split(","):
        model = part.strip()
        if model and model not in seen:
            seen.add(model)
            models.append(model)
    return models


class Settings:
    """Read-only application settings from environment variables."""

    # ── Primary cloud provider ("openai": any OpenAI-compatible API) ──
    # ZYNKTRON speaks the OpenAI /chat/completions protocol, so the same
    # adapter works with NVIDIA NIM (shipped default), OpenAI, OpenRouter,
    # DeepSeek, Together, or a hosted vLLM/LM Studio server.
    #
    # CLOUD_* is the current public contract. OPENAI_* remains as a legacy
    # alias so existing .env files keep working; the CLOUD_* value wins.
    CLOUD_API_KEY: str = _env_first("CLOUD_API_KEY", "OPENAI_API_KEY")
    CLOUD_BASE_URL: str = _env_first(
        "CLOUD_BASE_URL",
        "OPENAI_BASE_URL",
        default=DEFAULT_OPENAI_BASE_URL,
    )
    # CLOUD_MODELS (comma-separated) takes precedence. Without it, a legacy
    # CLOUD_MODEL / OPENAI_MODEL keeps working as a single-model config.
    CLOUD_MODELS: str = os.getenv("CLOUD_MODELS", "").strip()
    CLOUD_MODEL: str = _env_first(
        "CLOUD_MODEL",
        "OPENAI_MODEL",
        default=DEFAULT_OPENAI_MODELS[-1],
    )
    _CLOUD_MODEL_EXPLICIT: bool = bool(
        (os.getenv("CLOUD_MODEL") or "").strip()
        or (os.getenv("OPENAI_MODEL") or "").strip()
    )
    # A key alone must never attract traffic: keep cloud routing opt-in until
    # the account credit and model names are confirmed.
    CLOUD_ENABLED: bool = _env_bool_first(("CLOUD_ENABLED", "OPENAI_ENABLED"), False)

    # ── Second cloud provider (Groq, OpenAI-compatible) ─────
    # Use a separate GROQ_* key so cross-provider fallback needs no proxy or
    # custom endpoint. GROQ_MODELS takes precedence over legacy GROQ_MODEL.
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_BASE_URL: str = os.getenv("GROQ_BASE_URL", DEFAULT_GROQ_BASE_URL).strip() or DEFAULT_GROQ_BASE_URL
    GROQ_MODELS: str = os.getenv("GROQ_MODELS", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "").strip() or DEFAULT_GROQ_MODELS[-1]
    _GROQ_MODEL_EXPLICIT: bool = bool((os.getenv("GROQ_MODEL") or "").strip())
    GROQ_ENABLED: bool = _env_bool("GROQ_ENABLED", False)

    # ── Application ─────────────────────────────────────────
    API_HOST: str = os.getenv("API_HOST", "127.0.0.1")
    API_PORT: int = _env_int("API_PORT", 8000)
    REQUEST_TIMEOUT_SECONDS: int = _env_int("REQUEST_TIMEOUT_SECONDS", 120)
    MAX_PROMPT_LENGTH: int = _env_int("MAX_PROMPT_LENGTH", 4000)
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", str(_PROJECT_ROOT / "data" / "zynktron.db"))

    # ── Generation defaults ─────────────────────────────────
    DEFAULT_TEMPERATURE: float = _env_float("DEFAULT_TEMPERATURE", 0.2)
    DEFAULT_TOP_P: float = _env_float("DEFAULT_TOP_P", 0.9)
    DEFAULT_MAX_TOKENS: int = _env_int("DEFAULT_MAX_TOKENS", 512)
    MAX_OUTPUT_TOKENS: int = _env_int("MAX_OUTPUT_TOKENS", 2048)

    # ── Privacy / observability ─────────────────────────────
    # Prompt text is metadata-sensitive. Keep it off by default; local demos
    # can opt in so the History page can show and search prompts.
    STORE_PROMPTS: bool = _env_bool("STORE_PROMPTS", False)
    ANALYTICS_DEFAULT_DAYS: int = _env_int("ANALYTICS_DEFAULT_DAYS", 30)

    # ── API authentication ──────────────────────────────────
    # Shared bearer token for the HTTP API. Empty (the default) disables
    # authentication so local development and the existing test suite keep
    # working unchanged. Set it for any network-exposed deployment: the
    # secured nginx profile injects it at the edge so the browser never
    # sees the backend token.
    API_AUTH_TOKEN: str = os.getenv("API_AUTH_TOKEN", "")

    # ── CORS ────────────────────────────────────────────────
    CORS_ORIGINS: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173",
    )

    # ── Classifier ──────────────────────────────────────────
    DEFAULT_CLASSIFIER: str = os.getenv("DEFAULT_CLASSIFIER", "rule_based")
    ML_MODEL_PATH: str = os.getenv("ML_MODEL_PATH", str(_PROJECT_ROOT / "models" / "classifier.joblib"))

    # ── Decision engine (multi-dimensional routing) ─────────
    # When classifier confidence falls below this threshold the router
    # ignores cost and picks the strongest configured target instead
    # ("confidence-based fallback"). Set to 0 to disable.
    CONFIDENCE_ESCALATION_THRESHOLD: float = _env_float("CONFIDENCE_ESCALATION_THRESHOLD", 0.55)
    # When a successful answer scores below QUALITY_ESCALATION_MIN_SCORE on
    # the shared 1-5 heuristic, retry once on a stronger distinct target
    # ("escalation on inadequate answers"). Bounded to one retry total.
    QUALITY_ESCALATION_ENABLED: bool = _env_bool("QUALITY_ESCALATION_ENABLED", True)
    QUALITY_ESCALATION_MIN_SCORE: int = _env_int("QUALITY_ESCALATION_MIN_SCORE", 3)
    # How long a provider reachability probe stays valid (seconds).
    AVAILABILITY_CACHE_SECONDS: int = _env_int("AVAILABILITY_CACHE_SECONDS", 60)

    # ── Provider helpers ────────────────────────────────────
    @staticmethod
    def normalize_provider(provider: str) -> str:
        normalized = (provider or "").strip().lower()
        if normalized not in SUPPORTED_PROVIDERS:
            supported = ", ".join(repr(name) for name in SUPPORTED_PROVIDERS)
            raise ValueError(
                f"Unsupported provider: '{provider}'. Supported providers: {supported}."
            )
        return normalized

    @property
    def provider_names(self) -> tuple[str, ...]:
        return SUPPORTED_PROVIDERS

    def provider_api_key(self, provider: str) -> str:
        provider = self.normalize_provider(provider)
        if provider == "openai":
            return (self.CLOUD_API_KEY or "").strip()
        return (self.GROQ_API_KEY or "").strip()

    def provider_base_url(self, provider: str) -> str:
        provider = self.normalize_provider(provider)
        if provider == "openai":
            return (self.CLOUD_BASE_URL or DEFAULT_OPENAI_BASE_URL).rstrip("/")
        return (self.GROQ_BASE_URL or DEFAULT_GROQ_BASE_URL).rstrip("/")

    def provider_enabled(self, provider: str) -> bool:
        provider = self.normalize_provider(provider)
        return bool(self.CLOUD_ENABLED if provider == "openai" else self.GROQ_ENABLED)

    def provider_configured(self, provider: str) -> bool:
        return bool(self.provider_api_key(provider))

    def provider_active(self, provider: str) -> bool:
        """Configured with a key AND explicitly enabled."""
        return self.provider_configured(provider) and self.provider_enabled(provider)

    @property
    def active_providers(self) -> list[str]:
        return [name for name in SUPPORTED_PROVIDERS if self.provider_active(name)]

    @property
    def cloud_models(self) -> list[str]:
        """Configured primary-provider models, in routing order."""
        raw = (self.CLOUD_MODELS or "").strip()
        if raw:
            return _split_models(raw)
        model = (self.CLOUD_MODEL or "").strip()
        if self._CLOUD_MODEL_EXPLICIT or (model and model != DEFAULT_OPENAI_MODELS[-1]):
            return [model] if model else []
        return list(DEFAULT_OPENAI_MODELS)

    @property
    def groq_models(self) -> list[str]:
        """Configured Groq models, in routing order."""
        raw = (self.GROQ_MODELS or "").strip()
        if raw:
            return _split_models(raw)
        model = (self.GROQ_MODEL or "").strip()
        if self._GROQ_MODEL_EXPLICIT or (model and model != DEFAULT_GROQ_MODELS[-1]):
            return [model] if model else []
        return list(DEFAULT_GROQ_MODELS)

    def provider_models(self, provider: str) -> list[str]:
        provider = self.normalize_provider(provider)
        return list(self.cloud_models if provider == "openai" else self.groq_models)

    def provider_default_model(self, provider: str) -> str:
        """Default model tag for manual requests that omit an explicit model."""
        models = self.provider_models(provider)
        if models:
            return models[-1]
        provider = self.normalize_provider(provider)
        return (self.CLOUD_MODEL if provider == "openai" else self.GROQ_MODEL).strip()

    def provider_credential_env(self, provider: str) -> str:
        provider = self.normalize_provider(provider)
        return "CLOUD_API_KEY" if provider == "openai" else "GROQ_API_KEY"

    def provider_enabled_env(self, provider: str) -> str:
        provider = self.normalize_provider(provider)
        return "CLOUD_ENABLED" if provider == "openai" else "GROQ_ENABLED"

    def provider_models_env(self, provider: str) -> str:
        provider = self.normalize_provider(provider)
        return "CLOUD_MODELS" if provider == "openai" else "GROQ_MODELS"

    def provider_base_url_env(self, provider: str) -> str:
        provider = self.normalize_provider(provider)
        return "CLOUD_BASE_URL" if provider == "openai" else "GROQ_BASE_URL"

    # ── Backward-compatible primary-provider properties ─────
    @property
    def cloud_available(self) -> bool:
        """True only when the primary cloud API key is actually configured."""
        return self.provider_configured("openai")

    @property
    def cloud_active(self) -> bool:
        """True only when the primary cloud target is configured and enabled."""
        return self.provider_active("openai")

    @property
    def cloud_provider(self) -> str | None:
        """Provider name for the primary cloud target, or None when inactive."""
        return "openai" if self.cloud_active else None

    @property
    def cloud_model(self) -> str | None:
        """Default model tag for the active primary cloud provider, or None."""
        return self.provider_default_model("openai") if self.cloud_active else None

    @property
    def groq_available(self) -> bool:
        return self.provider_configured("groq")

    @property
    def groq_active(self) -> bool:
        return self.provider_active("groq")

    @property
    def groq_model(self) -> str | None:
        return self.provider_default_model("groq") if self.groq_active else None

    def default_model_for(self, provider: str) -> str:
        """Default model tag when manual mode omits an explicit model."""
        return self.provider_default_model(self.normalize_provider(provider))

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def auth_enabled(self) -> bool:
        """True only when a non-empty API token has been configured."""
        return bool(self.API_AUTH_TOKEN.strip())


# Singleton — import this everywhere
settings = Settings()
