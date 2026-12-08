"""
Pytest configuration and shared fixtures.

Critical: the environment must be prepared BEFORE importing app.main.
Otherwise the global DatabaseRepository singleton points at the real
data/mavroutiq.db and integration tests pollute production analytics.
"""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile

import pytest

_TEST_DIR = tempfile.mkdtemp(prefix="mavroutiq-tests-")
os.environ["DATABASE_PATH"] = os.path.join(_TEST_DIR, "test_mavroutiq.db")
os.environ["STORE_PROMPTS"] = "true"
os.environ["GEMINI_ENABLED"] = "false"
os.environ["OPENAI_ENABLED"] = "false"
os.environ["OLLAMA_NUM_CTX"] = "4096"
# Auth is opt-in; tests toggle it explicitly (see tests/test_auth.py), so the
# ambient environment must never leak a token into the suite. An explicit ""
# also beats any value a developer's local .env might carry, because
# load_dotenv() does not override variables already present.
os.environ["API_AUTH_TOKEN"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@atexit.register
def _cleanup_test_dir():
    shutil.rmtree(_TEST_DIR, ignore_errors=True)


@pytest.fixture
def client():
    """FastAPI test client for integration tests."""
    with TestClient(app) as c:
        yield c
