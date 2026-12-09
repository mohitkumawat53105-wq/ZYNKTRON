"""
Unit tests for DatabaseRepository.
"""

from __future__ import annotations

import pytest

from app.storage.database import DatabaseRepository


@pytest.fixture
def test_db(tmp_path):
    """Isolated temporary SQLite database."""
    db_file = str(tmp_path / "test_mavroutiq.db")
    repo = DatabaseRepository(db_path=db_file)
    yield repo
    repo.clear()


class TestDatabaseRepository:
    def test_save_and_retrieve_history(self, test_db):
        record = {
            "id": "req-1",
            "created_at": "2026-11-24T10:00:00Z",
            "category": "coding",
            "classifier_version": "rule_v1",
            "routing_mode": "auto",
            "selected_provider": "ollama",
            "selected_model": "qwen3.5:4b",
            "final_provider": "ollama",
            "final_model": "qwen3.5:4b",
            "routing_reason": "Preferred for code",
            "latency_ms": 1500.5,
            "status": "success",
            "fallback_used": False,
            "error_type": None,
            "input_tokens": 25,
            "output_tokens": 50,
        }
        test_db.save_request(record)

        history = test_db.get_history(limit=10)
        assert len(history) == 1
        assert history[0].id == "req-1"
        assert history[0].category == "coding"
        assert history[0].status == "success"
        assert history[0].fallback_used is False

    def test_analytics_calculation(self, test_db):
        # Insert 3 records: 2 success, 1 failure with fallback
        records = [
            {
                "id": "1",
                "created_at": "2026-11-24T10:00:00Z",
                "category": "coding",
                "classifier_version": "rule_v1",
                "routing_mode": "auto",
                "selected_provider": "ollama",
                "selected_model": "qwen3.5:4b",
                "final_provider": "ollama",
                "final_model": "qwen3.5:4b",
                "routing_reason": "code rule",
                "latency_ms": 1000.0,
                "status": "success",
                "fallback_used": False,
            },
            {
                "id": "2",
                "created_at": "2026-11-24T10:01:00Z",
                "category": "math",
                "classifier_version": "rule_v1",
                "routing_mode": "auto",
                "selected_provider": "openai",
                "selected_model": "z-ai/glm-5.3-flash",
                "final_provider": "ollama",
                "final_model": "qwen3.5:4b",
                "routing_reason": "fallback to local",
                "latency_ms": 2000.0,
                "status": "success",
                "fallback_used": True,
            },
            {
                "id": "3",
                "created_at": "2026-11-24T10:02:00Z",
                "category": "general",
                "classifier_version": "rule_v1",
                "routing_mode": "manual",
                "selected_provider": "openai",
                "selected_model": "z-ai/glm-5.3-flash",
                "final_provider": "openai",
                "final_model": "z-ai/glm-5.3-flash",
                "routing_reason": "manual selection",
                "latency_ms": 500.0,
                "status": "failure",
                "fallback_used": False,
                "error_type": "ProviderAuthenticationError",
            },
        ]
        for r in records:
            test_db.save_request(r)

        analytics = test_db.get_analytics()

        assert analytics.total_requests == 3
        assert analytics.successful_requests == 2
        assert analytics.failed_requests == 1
        assert analytics.success_rate == 0.6667
        assert analytics.average_latency_ms == 1500.0  # mean of 1000 and 2000
        assert analytics.median_latency_ms == 1500.0
        assert analytics.fallback_count == 1
        assert analytics.requests_by_category["coding"] == 1
        assert analytics.requests_by_category["math"] == 1
        assert analytics.requests_by_category["general"] == 1
        assert analytics.auto_vs_manual["auto"] == 2
        assert analytics.auto_vs_manual["manual"] == 1
