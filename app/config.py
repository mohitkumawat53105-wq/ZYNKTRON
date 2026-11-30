"""
RouteLLM — Centralized configuration.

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

    # ── Application ─────────────────────────────────────────
    API_HOST: str = os.getenv("API_HOST", "127.0.0.1")
    API_PORT: int = _env_int("API_PORT", 8000)
    REQUEST_TIMEOUT_SECONDS: int = _env_int("REQUEST_TIMEOUT_SECONDS", 120)
    MAX_PROMPT_LENGTH: int = _env_int("MAX_PROMPT_LENGTH", 4000)
    DATABASE_PATH: str = os.getenv("DATABASE_PATH", str(_PROJECT_ROOT / "data" / "routellm.db"))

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
