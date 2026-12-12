"""
ZYNKTRON — Centralized configuration.

All settings are loaded from environment variables (via .env file).
No secrets are hardcoded. Every setting has a sensible default so the
app can start in local-only mode without any .env file at all.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (two levels up from this file)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env")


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


class Settings:
    """Read-only application settings from environment variables."""

    # ── Ollama ──────────────────────────────────────────────
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    OLLAMA_CODING_MODEL: str = os.getenv("OLLAMA_CODING_MODEL", "qwen2.5-coder:3b")

    # Runtime controls that keep a 4 GB GPU usable.
    OLLAMA_NUM_CTX: int = _env_int("OLLAMA_NUM_CTX", 4096)
    OLLAMA_NUM_PREDICT: int = _env_int("OLLAMA_NUM_PREDICT", 512)
    OLLAMA_THINK: bool = _env_bool("OLLAMA_THINK", False)
    OLLAMA_KEEP_ALIVE: str = os.getenv("OLLAMA_KEEP_ALIVE", "10m")

    # ── Cloud LLM (OpenAI-compatible API) ───────────────────
    # ZYNKTRON speaks the OpenAI /chat/completions protocol, so the same
    # adapter works with NVIDIA NIM, OpenAI, OpenRouter, Groq, DeepSeek,
    # Together, or a local vLLM/LM Studio server. The shipped defaults target
    # NVIDIA NIM, but any compatible endpoint is supported.
    #
    # CLOUD_* is the current public contract. OPENAI_* remains as a legacy
    # alias so existing .env files keep working; the CLOUD_* value wins.
    CLOUD_API_KEY: str = _env_first("CLOUD_API_KEY", "OPENAI_API_KEY")
    CLOUD_BASE_URL: str = _env_first(
        "CLOUD_BASE_URL",
        "OPENAI_BASE_URL",
        default="https://integrate.api.nvidia.com/v1",
    )
    CLOUD_MODEL: str = _env_first(
        "CLOUD_MODEL",
        "OPENAI_MODEL",
        default="nvidia/nemotron-3-ultra-550b-a55b",
    )
    # A key alone must never attract traffic: keep cloud routing opt-in until
    # the account credit and model name are confirmed.
    CLOUD_ENABLED: bool = _env_bool_first(("CLOUD_ENABLED", "OPENAI_ENABLED"), False)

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
    # Give local targets a score bonus on low-complexity requests so easy
    # traffic stays on hardware you own (privacy, offline, no quota).
    # Disable to let pure cost/latency economics decide every request.
    LOCAL_PREFERENCE_LOW_COMPLEXITY: bool = _env_bool("LOCAL_PREFERENCE_LOW_COMPLEXITY", True)
    # How long a provider reachability probe stays valid (seconds).
    AVAILABILITY_CACHE_SECONDS: int = _env_int("AVAILABILITY_CACHE_SECONDS", 60)

    # ── Derived helpers ─────────────────────────────────────
    @property
    def cloud_available(self) -> bool:
        """True only when an OpenAI-compatible API key is actually configured."""
        return bool(self.CLOUD_API_KEY and self.CLOUD_API_KEY.strip())

    @property
    def cloud_active(self) -> bool:
        """True only when the cloud target is configured and enabled."""
        return self.cloud_available and self.CLOUD_ENABLED

    @property
    def cloud_provider(self) -> str | None:
        """Provider name automatic routing uses for cloud targets, or None.

        ZYNKTRON ships one cloud contract (OpenAI-compatible), so the id is
        stable even when the endpoint is NVIDIA NIM, OpenRouter, or vLLM.
        """
        return "openai" if self.cloud_active else None

    @property
    def cloud_model(self) -> str | None:
        """Model tag for the active cloud provider, or None when inactive."""
        return self.CLOUD_MODEL if self.cloud_active else None

    def default_model_for(self, provider: str) -> str:
        """Default model tag when manual mode omits an explicit model."""
        provider = provider.strip().lower()
        if provider == "openai":
            return self.CLOUD_MODEL
        return self.OLLAMA_MODEL

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def auth_enabled(self) -> bool:
        """True only when a non-empty API token has been configured."""
        return bool(self.API_AUTH_TOKEN.strip())


# Singleton — import this everywhere
settings = Settings()
