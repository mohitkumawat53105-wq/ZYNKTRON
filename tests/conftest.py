"""
Pytest configuration and shared fixtures.

Critical: the environment must be prepared BEFORE importing app.main.
Otherwise the global DatabaseRepository singleton points at the real
data/zynktron.db and integration tests pollute production analytics.
"""

from __future__ import annotations

import atexit
import os
import shutil
import tempfile

import pytest

_TEST_DIR = tempfile.mkdtemp(prefix="zynktron-tests-")
os.environ["DATABASE_PATH"] = os.path.join(_TEST_DIR, "test_zynktron.db")
os.environ["STORE_PROMPTS"] = "true"
# Isolate tests from any real keys/models in the developer's .env. Explicit
# empty strings beat .env values because load_dotenv() does not override
# variables already present in the environment. Tests that need an active
# provider patch settings.* explicitly.
os.environ["CLOUD_ENABLED"] = "false"
os.environ["CLOUD_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["CLOUD_MODEL"] = ""
os.environ["OPENAI_MODEL"] = ""
os.environ["CLOUD_MODELS"] = ""
os.environ["CLOUD_PRICE_INPUT_PER_MTOK"] = ""
os.environ["CLOUD_PRICE_OUTPUT_PER_MTOK"] = ""
os.environ["OPENAI_PRICE_INPUT_PER_MTOK"] = ""
os.environ["OPENAI_PRICE_OUTPUT_PER_MTOK"] = ""
os.environ["GROQ_ENABLED"] = "false"
os.environ["GROQ_API_KEY"] = ""
os.environ["GROQ_MODEL"] = ""
os.environ["GROQ_MODELS"] = ""
os.environ["GROQ_PRICE_INPUT_PER_MTOK"] = ""
os.environ["GROQ_PRICE_OUTPUT_PER_MTOK"] = ""
os.environ["MODEL_PROFILE_OVERRIDES"] = ""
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
