"""
Classifiers package.
"""

from __future__ import annotations

from app.classifiers.base import BaseClassifier
from app.classifiers.ml_classifier import MLClassifier
from app.classifiers.rule_based import RuleBasedClassifier
from app.config import settings


def get_classifier(classifier_type: str | None = None) -> BaseClassifier:
    """Factory to retrieve a classifier instance by name."""
    choice = (classifier_type or settings.DEFAULT_CLASSIFIER).strip().lower()
    if choice in ("rule", "rule_based", "rules"):
        return RuleBasedClassifier()
    elif choice in ("ml", "logistic_regression", "tfidf"):
        return MLClassifier()
    else:
        raise ValueError(f"Unknown classifier type: '{classifier_type}'. Choose 'rule_based' or 'ml'.")


__all__ = [
    "BaseClassifier",
    "RuleBasedClassifier",
    "MLClassifier",
    "get_classifier",
]
