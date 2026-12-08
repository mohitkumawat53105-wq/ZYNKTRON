"""
MavRoutiq — Centralized configuration.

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

    # ── Gemini API ──────────────────────────────────────────
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    # The key may be present while the Google project has no usable quota.
    # Keep cloud routing opt-in so a 403 cannot break automatic local routing.
    GEMINI_ENABLED: bool = _env_bool("GEMINI_ENABLED", False)

    # ── OpenAI-compatible API (cloud LLM — alternative) ─────
    # Works with OpenAI, OpenRouter, Groq, DeepSeek, Together, Mistral,
    # or any endpoint that speaks the OpenAI /chat/completions protocol.
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    # Same opt-in rule as Gemini: a key alone must never attract traffic.
    OPENAI_ENABLED: bool = _env_bool("OPENAI_ENABLED", False)

    # Which cloud target automatic routing prefers when more than one cloud
    # provider is configured AND enabled: "auto" (default) keeps Gemini first
    # for backward compatibility, then the OpenAI-compatible endpoint.
    # Pin explicitly with CLOUD_PROVIDER=gemini or CLOUD_PROVIDER=openai.
    CLOUD_PROVIDER: str = os.getenv("CLOUD_PROVIDER", "auto")

    # ── Application ─────────────────────────────────────────
    API_HOST: str = os.getenv("API_HOST", "127.0.0.1")
    API_PORT: int = _env_int("API_PORT", 8000)
    REQUEST_TIMEOUT_SECONDS: int = _env_int("REQUEST_TIMEOUT_SECONDS", 120)
    MAX_PROMPT_LENGTH: int = _env_int("MAX_PROMPT_LENGTH", 4000)
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", str(_PROJECT_ROOT / "data" / "mavroutiq.db"))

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
    # Streamlit dashboard sends it from settings.api_auth_headers, and the
    # secured nginx profile injects it at the edge so the browser never
    # sees the backend token.
    API_AUTH_TOKEN: str = os.getenv("API_AUTH_TOKEN", "")

    # ── CORS ────────────────────────────────────────────────
    CORS_ORIGINS: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173,"
        "http://localhost:8501,http://127.0.0.1:8501",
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
    def gemini_available(self) -> bool:
        """True only when a Gemini API key is actually configured."""
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())

    @property
    def gemini_active(self) -> bool:
        """True only when cloud routing is both configured and explicitly enabled."""
        return self.gemini_available and self.GEMINI_ENABLED

    @property
    def openai_available(self) -> bool:
        """True only when an OpenAI-compatible API key is actually configured."""
        return bool(self.OPENAI_API_KEY and self.OPENAI_API_KEY.strip())

    @property
    def openai_active(self) -> bool:
        """True only when the OpenAI-compatible target is configured and enabled."""
        return self.openai_available and self.OPENAI_ENABLED

    @property
    def cloud_active(self) -> bool:
        """True when any cloud provider (Gemini or OpenAI-compatible) is usable."""
        return self.gemini_active or self.openai_active

    @property
    def cloud_provider(self) -> str | None:
        """
        Provider name automatic routing should use for cloud targets, or None.

        Honours CLOUD_PROVIDER when pinned; "auto" prefers Gemini so existing
        deployments behave exactly as before, then the OpenAI-compatible one.
        """
        choice = (self.CLOUD_PROVIDER or "auto").strip().lower()
        if choice == "gemini":
            return "gemini" if self.gemini_active else None
        if choice == "openai":
            return "openai" if self.openai_active else None
        if self.gemini_active:
            return "gemini"
        if self.openai_active:
            return "openai"
        return None

    @property
    def cloud_model(self) -> str | None:
        """Model tag for the active cloud provider, or None when no cloud is active."""
        provider = self.cloud_provider
        if provider == "gemini":
            return self.GEMINI_MODEL
        if provider == "openai":
            return self.OPENAI_MODEL
        return None

    def default_model_for(self, provider: str) -> str:
        """Default model tag when manual mode omits an explicit model."""
        provider = provider.strip().lower()
        if provider == "gemini":
            return self.GEMINI_MODEL
        if provider == "openai":
            return self.OPENAI_MODEL
        return self.OLLAMA_MODEL

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def auth_enabled(self) -> bool:
        """True only when a non-empty API token has been configured."""
        return bool(self.API_AUTH_TOKEN.strip())

    @property
    def api_auth_headers(self) -> dict[str, str]:
        """Bearer headers internal HTTP clients must attach when auth is on."""
        token = self.API_AUTH_TOKEN.strip()
        return {"Authorization": f"Bearer {token}"} if token else {}

    @property
    def api_base_url(self) -> str:
        return f"http://{self.API_HOST}:{self.API_PORT}"


# Singleton — import this everywhere
settings = Settings()
