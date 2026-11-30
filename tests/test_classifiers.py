"""
Unit tests for Rule-Based and ML Classifiers.
"""

from __future__ import annotations

import pytest

from app.classifiers import MLClassifier, RuleBasedClassifier, get_classifier
from app.schemas import ClassificationResult, TaskCategory


class TestRuleBasedClassifier:
    """Test pattern-matching prompt classification."""

    def setup_method(self):
        self.clf = RuleBasedClassifier()

    def test_coding_classification(self):
        prompts = [
            "Write a Python function to compute the Fibonacci sequence using recursion.",
            "How do I debug a NullPointerException in Java?",
            "Explain the time complexity of quicksort and implement it in C++.",
            "SELECT user_id, count(*) FROM orders GROUP BY user_id;",
        ]
        for p in prompts:
            res = self.clf.classify(p)
            assert res.category == TaskCategory.CODING, f"Failed on: {p} -> {res.category}"
            assert res.confidence is not None

    def test_math_classification(self):
        prompts = [
            "Solve the quadratic equation 2x^2 + 5x - 3 = 0.",
            "What is the integral of sin(x) with respect to x?",
            "Compute the probability of rolling two sixes on a pair of dice.",
            "Calculate 354 * 28",
        ]
        for p in prompts:
            res = self.clf.classify(p)
            assert res.category == TaskCategory.MATH, f"Failed on: {p} -> {res.category}"

    def test_summarization_classification(self):
        prompts = [
            "Summarize the following article in three bullet points.",
            "Give me a TL;DR of the French Revolution.",
            "Can you condense this text into key takeaways?",
        ]
        for p in prompts:
            res = self.clf.classify(p)
            assert res.category == TaskCategory.SUMMARIZATION, f"Failed on: {p} -> {res.category}"

    def test_reasoning_classification(self):
        prompts = [
            "Compare and contrast microservices and monolithic architectures.",
            "What are the ethical implications of artificial intelligence in healthcare?",
            "Analyze the pros and cons of nuclear energy.",
            "Explain the difference between concurrency and parallelism.",
        ]
        for p in prompts:
            res = self.clf.classify(p)
            assert res.category == TaskCategory.REASONING, f"Failed on: {p} -> {res.category}"

    def test_general_classification(self):
        prompts = [
            "What is the capital of France?",
            "Who was Leonardo da Vinci?",
            "Tell me about the history of tea.",
            "Hello, how are you today?",
        ]
        for p in prompts:
            res = self.clf.classify(p)
            assert res.category == TaskCategory.GENERAL, f"Failed on: {p} -> {res.category}"

    def test_unknown_classification(self):
        prompts = ["", "   ", "a", "asdfghjk", "?"]
        for p in prompts:
            res = self.clf.classify(p)
            assert res.category == TaskCategory.UNKNOWN, f"Failed on: {p} -> {res.category}"


class TestMLClassifier:
    """Test TF-IDF + Logistic Regression classifier."""

    def test_untrained_fallback(self, tmp_path):
        dummy_path = str(tmp_path / "nonexistent.joblib")
        clf = MLClassifier(model_path=dummy_path)
        assert clf.is_trained is False

        # Should fall back cleanly without raising
        res = clf.classify("Write a python function to add two numbers")
        assert res.category == TaskCategory.CODING
        assert "untrained" in res.classifier_version

    def test_training_and_predict(self, tmp_path):
        model_path = str(tmp_path / "test_model.joblib")
        clf = MLClassifier(model_path=model_path)

        # Small training set
        texts = [
            "def foo(): return 1", "write python code", "fix bug in function", "javascript async await",
            "solve equation x + 2 = 5", "calculate derivative of x^2", "probability of coin toss",
            "summarize this book", "give me a brief summary", "tldr of the document",
            "compare sql and nosql", "evaluate trade-offs of microservices",
            "what is the capital of italy", "who invented the telephone",
        ]
        labels = [
            "coding", "coding", "coding", "coding",
            "math", "math", "math",
            "summarization", "summarization", "summarization",
            "reasoning", "reasoning",
            "general", "general",
        ]

        metrics = clf.train(texts, labels)
        assert clf.is_trained is True
        assert metrics["train_macro_f1"] > 0.8

        # Test prediction on unseen similar prompt
        res = clf.classify("write a python script to parse logs")
        assert res.category == TaskCategory.CODING
        assert res.confidence is not None
        assert res.confidence > 0.25


class TestClassifierFactory:
    """Test get_classifier factory function."""

    def test_get_rule_classifier(self):
        clf = get_classifier("rule_based")
        assert isinstance(clf, RuleBasedClassifier)

    def test_get_ml_classifier(self):
        clf = get_classifier("ml")
        assert isinstance(clf, MLClassifier)

    def test_invalid_classifier(self):
        with pytest.raises(ValueError):
            get_classifier("invalid_type")
