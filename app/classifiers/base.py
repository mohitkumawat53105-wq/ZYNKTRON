"""
Base classifier interface.

Both the rule-based and ML classifiers implement this interface
so the routing engine can swap them transparently.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas import ClassificationResult


class BaseClassifier(ABC):
    """
    Abstract base class for prompt classifiers.

    Every classifier must:
    1. Accept a prompt string.
    2. Return a ClassificationResult with category, confidence, and rationale.
    3. Report its version string for analytics tracking.
    """

    @property
    @abstractmethod
    def version(self) -> str:
        """Classifier version identifier, e.g. 'rule_v1' or 'ml_logreg_v1'."""
        ...

    @abstractmethod
    def classify(self, prompt: str) -> ClassificationResult:
        """
        Classify a user prompt into a task category.

        Args:
            prompt: The raw user input text.

        Returns:
            ClassificationResult with category, optional confidence,
            human-readable rationale, and classifier version.
        """
        ...

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(version={self.version!r})"
