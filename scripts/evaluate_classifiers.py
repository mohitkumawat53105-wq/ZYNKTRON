"""
Experiment 1 — Classification Evaluation.

Compares keyword-based classification against TF-IDF + Logistic Regression
using the exact same labeled dataset and held-out test split (70% train, 30% test).
Measures: Accuracy, Macro-Precision, Macro-Recall, Macro-F1, Confusion Matrix.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Add project root to sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split

from app.classifiers import MLClassifier, RuleBasedClassifier


def run_experiment_1():
    print("=" * 70)
    print(" EXPERIMENT 1: CLASSIFICATION EVALUATION (RULE-BASED vs ML)")
    print("=" * 70)

    dataset_path = _PROJECT_ROOT / "data" / "evaluation" / "dataset.json"
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found at {dataset_path}. Run generate_dataset.py first.")

    with open(dataset_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    df = pd.DataFrame(data)
    X = df["prompt"].tolist()
    y = df["category"].tolist()

    # Stratified 70/30 split (held-out test set)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.30, random_state=42, stratify=y
    )

    print(f"\nDataset Statistics:")
    print(f"Total samples:     {len(X)}")
    print(f"Training split:    {len(X_train)} (70%)")
    print(f"Held-out test:     {len(X_test)} (30%)")
    print(f"Categories ({len(set(y))}): {sorted(list(set(y)))}\n")

    # ── 1. Evaluate Rule-Based Classifier on Held-Out Test Split ──
    print("-" * 50)
    print("Evaluating Model A: Rule-Based Classifier...")
    rule_clf = RuleBasedClassifier()
    rule_preds = [rule_clf.classify(p).category.value for p in X_test]

    rule_acc = accuracy_score(y_test, rule_preds)
    rule_p, rule_r, rule_f1, _ = precision_recall_fscore_support(y_test, rule_preds, average="macro", zero_division=0)
    labels_unique = sorted(list(set(y_test) | set(rule_preds)))
    rule_cm = confusion_matrix(y_test, rule_preds, labels=labels_unique)

    print(f"Rule-Based Accuracy:  {rule_acc * 100:.2f}%")
    print(f"Rule-Based Macro-F1:  {rule_f1:.4f}")
    print(f"Rule-Based Precision: {rule_p:.4f}")
    print(f"Rule-Based Recall:    {rule_r:.4f}")

    # ── 2. Train and Evaluate ML Classifier ──────────────────────
    print("\n" + "-" * 50)
    print("Training Model B: TF-IDF + Logistic Regression on Training Split...")
    model_artifact = _PROJECT_ROOT / "models" / "classifier.joblib"
    ml_clf = MLClassifier(model_path=str(model_artifact))
    train_metrics = ml_clf.train(X_train, y_train)
    print(f"Training finished on {train_metrics['samples']} samples (train Macro-F1: {train_metrics['train_macro_f1']:.4f})")

    print("\nEvaluating Model B on Held-Out Test Split...")
    ml_preds = [ml_clf.classify(p).category.value for p in X_test]

    ml_acc = accuracy_score(y_test, ml_preds)
    ml_p, ml_r, ml_f1, _ = precision_recall_fscore_support(y_test, ml_preds, average="macro", zero_division=0)
    ml_cm = confusion_matrix(y_test, ml_preds, labels=labels_unique)

    print(f"ML-Based Accuracy:   {ml_acc * 100:.2f}%")
    print(f"ML-Based Macro-F1:   {ml_f1:.4f}")
    print(f"ML-Based Precision:  {ml_p:.4f}")
    print(f"ML-Based Recall:     {ml_r:.4f}")

    # ── 3. Comparative Summary Table ─────────────────────────────
    print("\n" + "=" * 70)
    print(" COMPARISON SUMMARY")
    print("=" * 70)

    summary_df = pd.DataFrame([
        {
            "Classifier": "Rule-Based (Keywords/Patterns)",
            "Accuracy": f"{rule_acc * 100:.2f}%",
            "Macro-Precision": f"{rule_p:.4f}",
            "Macro-Recall": f"{rule_r:.4f}",
            "Macro-F1": f"{rule_f1:.4f}",
        },
        {
            "Classifier": "ML (TF-IDF + Logistic Regression)",
            "Accuracy": f"{ml_acc * 100:.2f}%",
            "Macro-Precision": f"{ml_p:.4f}",
            "Macro-Recall": f"{ml_r:.4f}",
            "Macro-F1": f"{ml_f1:.4f}",
        },
    ])
    print(summary_df.to_string(index=False))

    # Confusion matrices
    print("\n--- Confusion Matrix: Rule-Based Classifier ---")
    df_rule_cm = pd.DataFrame(rule_cm, index=labels_unique, columns=labels_unique)
    print(df_rule_cm)

    print("\n--- Confusion Matrix: ML Classifier ---")
    df_ml_cm = pd.DataFrame(ml_cm, index=labels_unique, columns=labels_unique)
    print(df_ml_cm)

    # Save detailed JSON report
    report = {
        "experiment": "Experiment 1 - Classification Evaluation",
        "dataset_size": len(X),
        "train_size": len(X_train),
        "test_size": len(X_test),
        "classes": labels_unique,
        "rule_based": {
            "accuracy": float(rule_acc),
            "macro_precision": float(rule_p),
            "macro_recall": float(rule_r),
            "macro_f1": float(rule_f1),
            "confusion_matrix": rule_cm.tolist(),
        },
        "ml_classifier": {
            "accuracy": float(ml_acc),
            "macro_precision": float(ml_p),
            "macro_recall": float(ml_r),
            "macro_f1": float(ml_f1),
            "confusion_matrix": ml_cm.tolist(),
        },
    }

    out_json = _PROJECT_ROOT / "data" / "evaluation" / "experiment1_classification_report.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nSaved empirical report to: {out_json}")
    return report


if __name__ == "__main__":
    run_experiment_1()
