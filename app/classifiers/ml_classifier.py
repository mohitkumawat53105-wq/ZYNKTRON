"""
Machine Learning Prompt Classifier.

Uses TF-IDF feature extraction with Logistic Regression (Scikit-Learn).
Supports training on labeled prompt datasets, model persistence (joblib),
and probability-based confidence estimation.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.pipeline import Pipeline

from app.classifiers.base import BaseClassifier
from app.classifiers.rule_based import RuleBasedClassifier
from app.config import settings
from app.schemas import ClassificationResult, TaskCategory


class MLClassifier(BaseClassifier):
    """TF-IDF + Logistic Regression prompt classifier."""

    VERSION = "ml_logreg_v1"

    def __init__(self, model_path: str | None = None):
        self._model_path = model_path or settings.ML_MODEL_PATH
        self._pipeline: Pipeline | None = None
        self._fallback_rule_classifier = RuleBasedClassifier()
        self._load_model()

    @property
    def version(self) -> str:
        return self.VERSION

    @property
    def is_trained(self) -> bool:
        return self._pipeline is not None

    def _load_model(self) -> bool:
        """Attempt to load saved model from disk."""
        if os.path.exists(self._model_path):
            try:
                self._pipeline = joblib.load(self._model_path)
                return True
            except Exception as exc:
                print(f"Warning: Failed to load ML model from {self._model_path}: {exc}")
                self._pipeline = None
        return False

    def train(self, texts: list[str], labels: list[str]) -> dict[str, Any]:
        """
        Train the pipeline on labeled data and save to disk.
        """
        pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=2500,
                sublinear_tf=True,
                stop_words="english",
            )),
            ("clf", LogisticRegression(
                C=1.0,
                max_iter=500,
                class_weight="balanced",
                random_state=42,
            )),
        ])

        pipeline.fit(texts, labels)
        self._pipeline = pipeline

        # Save to disk
        Path(self._model_path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(pipeline, self._model_path)

        train_preds = pipeline.predict(texts)
        train_f1 = f1_score(labels, train_preds, average="macro")

        return {
            "samples": len(texts),
            "train_macro_f1": float(train_f1),
            "classes": list(pipeline.classes_),
            "model_path": self._model_path,
        }

    def classify(self, prompt: str) -> ClassificationResult:
        """
        Classify a prompt using the trained ML model.
        If untrained, transparently uses the rule-based baseline.
        """
        cleaned = prompt.strip()
        if not cleaned or len(cleaned) < 2:
            return ClassificationResult(
                category=TaskCategory.UNKNOWN,
                confidence=1.0,
                rationale="Prompt is too short or empty.",
                classifier_version=self.VERSION,
            )

        if not self.is_trained:
            # Fall back to rule-based with note
            rule_res = self._fallback_rule_classifier.classify(prompt)
            return ClassificationResult(
                category=rule_res.category,
                confidence=rule_res.confidence,
                rationale=f"[ML untrained, fallback to rule] {rule_res.rationale}",
                classifier_version=f"{self.VERSION} (untrained)",
            )

        # Predict with probabilities
        try:
            probs = self._pipeline.predict_proba([cleaned])[0]
            classes = self._pipeline.classes_
            max_idx = probs.argmax()
            predicted_label = classes[max_idx]
            confidence = float(probs[max_idx])

            # Map label string to TaskCategory enum safely
            try:
                category = TaskCategory(predicted_label.lower())
            except ValueError:
                category = TaskCategory.UNKNOWN

            # If confidence is near uniform distribution (1/6 ≈ 0.166), categorize as unknown
            if confidence < 0.18:
                category = TaskCategory.UNKNOWN
                rationale = f"ML model low confidence ({confidence:.2f}) across categories."
            else:
                rationale = (
                    f"TF-IDF + LogisticRegression predicted '{category.value}' "
                    f"with confidence {confidence * 100:.1f}%."
                )

            return ClassificationResult(
                category=category,
                confidence=confidence,
                rationale=rationale,
                classifier_version=self.VERSION,
            )
        except Exception as exc:
            # Fallback on inference error
            rule_res = self._fallback_rule_classifier.classify(prompt)
            return ClassificationResult(
                category=rule_res.category,
                confidence=rule_res.confidence,
                rationale=f"[ML prediction failed: {exc}; fallback to rule] {rule_res.rationale}",
                classifier_version=f"{self.VERSION} (fallback)",
            )
