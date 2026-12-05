"""
Multi-dimensional prompt analysis.

A single category label ("coding", "math", ...) is not enough to choose a
model: "print hello world" and "design a thread-safe connection pool" are
both coding, but they need very different models. This module derives a
PromptDimensions record alongside the category:

    complexity         low / medium / high  (how hard is this request?)
    reasoning_required does it demand multi-step reasoning?
    coding_required    does it demand code output?
    context_length     short / medium / long (prompt size bucket)
    required_accuracy  low / medium / high (how wrong can the answer be?)
    estimated_tokens   chars / 4 heuristic (used for cost estimation)

Everything here is deterministic and derived from the prompt text only —
no network calls, no model calls — so it adds ~0 ms of router overhead and
is identical for the rule-based and ML classifiers.
"""

from __future__ import annotations

import math
import re

from app.schemas import ClassificationResult, PromptDimensions, TaskCategory

# ── Prompt-size buckets (in estimated tokens: chars / 4) ────
_SHORT_TOKENS = 100
_MEDIUM_TOKENS = 400

# ── Complexity scoring ──────────────────────────────────────
# Base difficulty per predicted category, then add points for size and
# for markers of multi-step / depth-heavy work.
_BASE_COMPLEXITY: dict[TaskCategory, int] = {
    TaskCategory.MATH: 2,            # always needs verified computation
    TaskCategory.REASONING: 2,       # always needs an argument, not a fact
    TaskCategory.CODING: 1,          # trivial scripts stay cheap
    TaskCategory.SUMMARIZATION: 1,
    TaskCategory.GENERAL: 1,
    TaskCategory.UNKNOWN: 1,
}

# Markers that raise the bar: the request wants depth, not a quick answer.
_DEPTH_RE = re.compile(
    r"\b(?:step[- ]by[- ]step|prove|proof|optimi[sz]e|refactor|debug|"
    r"edge cases?|time complexity|space complexity|trade-?offs?|"
    r"design|architect|in-?depth|thorough|detailed|compare and contrast|"
    r"evaluate|analy[sz]e|verify|handle failures|scalable|concurrent)\b",
    re.IGNORECASE,
)

_REASONING_RE = re.compile(
    r"\b(?:why|because|explain|compare|contrast|evaluate|analy[sz]e|"
    r"implications?|consequences?|trade-?offs?|justify|argument)\b",
    re.IGNORECASE,
)

_CODE_RE = re.compile(
    r"```|\b(?:def |function |return |class |import |console\.log|"
    r"select .* from|<html|<div|#!/bin)\b",
    re.IGNORECASE,
)

_ACCURACY_RE = re.compile(
    r"\b(?:exact|precisely|precise|correct answer|guarantee|accurate|"
    r"mathematically|prove|verify|must be right)\b",
    re.IGNORECASE,
)

_LIST_LINE_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+", re.MULTILINE)

_LOW_ACCURACY_CATEGORIES = {TaskCategory.SUMMARIZATION, TaskCategory.GENERAL}
_HIGH_ACCURACY_CATEGORIES = {TaskCategory.MATH, TaskCategory.REASONING}


def analyze_prompt(prompt: str, classification: ClassificationResult) -> PromptDimensions:
    """
    Derive multi-dimensional facts about a prompt.

    Args:
        prompt: Raw user prompt.
        classification: The category already predicted for this prompt.

    Returns:
        PromptDimensions with every field populated.
    """
    text = prompt.strip()
    lowered = text.lower()
    category = classification.category

    # ── Size ────────────────────────────────────────────────
    estimated_tokens = max(1, math.ceil(len(text) / 4))
    if estimated_tokens < _SHORT_TOKENS:
        context_length = "short"
    elif estimated_tokens < _MEDIUM_TOKENS:
        context_length = "medium"
    else:
        context_length = "long"

    # ── Required capabilities ────────────────────────────────
    coding_required = category is TaskCategory.CODING or bool(_CODE_RE.search(text))
    reasoning_required = (
        category in (TaskCategory.REASONING, TaskCategory.MATH)
        or bool(_REASONING_RE.search(text))
    )

    # ── Complexity ──────────────────────────────────────────
    score = _BASE_COMPLEXITY.get(category, 1)
    if context_length == "long":
        score += 1
    if _DEPTH_RE.search(text):
        score += 1
    # Multiple discrete instructions (3+ sentences or 2+ list items).
    sentences = [s for s in re.split(r"[.!?]+\s+", lowered) if s.strip()]
    if len(sentences) >= 3 or len(_LIST_LINE_RE.findall(text)) >= 2:
        score += 1

    complexity = "low" if score <= 1 else ("medium" if score == 2 else "high")

    # ── Required accuracy ───────────────────────────────────
    if category in _HIGH_ACCURACY_CATEGORIES or _ACCURACY_RE.search(text):
        required_accuracy = "high"
    elif category in _LOW_ACCURACY_CATEGORIES and complexity == "low":
        required_accuracy = "low"
    elif category is TaskCategory.CODING and complexity == "high":
        required_accuracy = "high"
    else:
        required_accuracy = "medium"

    return PromptDimensions(
        complexity=complexity,
        reasoning_required=reasoning_required,
        coding_required=coding_required,
        context_length=context_length,
        required_accuracy=required_accuracy,
        estimated_tokens=estimated_tokens,
    )
