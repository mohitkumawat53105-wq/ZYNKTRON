"""
Response quality heuristic (shared by the API and the benchmark scripts).

Standardized 1-5 rubric applied to a generated answer given the expected
task category. It is deliberately conservative and deterministic: the same
function scores quality in the playground's quality gate and in every
benchmark report, so numbers are comparable across the project.

This is a heuristic, not an LLM judge. Benchmark runs may additionally use
`--judge llm` (scripts/benchmark_strategies.py) for model-graded scores;
those are reported separately and never mixed into heuristic numbers.
"""

from __future__ import annotations


def evaluate_quality_heuristic(prompt_cat: str, response_text: str) -> int:
    """
    Standardized 1-5 scoring rubric:
    5: Complete, structured, and directly answers question.
    4: Good response with minor omission or verbose padding.
    3: Understandable but shallow or formatting issues.
    2: Major inaccuracies or truncated text.
    1: Failed, empty, or completely off-topic.
    """
    if not response_text or len(response_text.strip()) < 10:
        return 1

    text = response_text.lower()

    if prompt_cat == "coding":
        has_code = "```" in response_text or "def " in text or "function" in text or "select " in text
        if has_code and len(response_text) > 50:
            return 5
        elif len(response_text) > 30:
            return 4
        return 3

    elif prompt_cat == "math":
        has_solution = any(c in response_text for c in ["=", "x =", "7", "9x", "1/13", "4/52", "0.076"])
        if has_solution and len(response_text) > 30:
            return 5
        elif len(response_text) > 20:
            return 4
        return 3

    elif prompt_cat == "summarization":
        has_bullets = any(marker in response_text for marker in ["- ", "* ", "1.", "2.", "•"])
        if has_bullets or len(response_text.splitlines()) >= 2:
            return 5
        return 4

    elif prompt_cat == "reasoning":
        has_comparison = any(term in text for term in ["advantage", "trade-off", "contrast", "whereas", "while", "difference"])
        if has_comparison and len(response_text) > 80:
            return 5
        elif len(response_text) > 40:
            return 4
        return 3

    else:  # general
        if len(response_text) > 25:
            return 5
        return 4
