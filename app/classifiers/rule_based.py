"""
Rule-Based Prompt Classifier.

Uses keyword and regex pattern matching to categorize prompts into:
- coding
- math
- summarization
- reasoning
- general
- unknown

Provides transparent rationales and follows strict precedence rules.
"""

from __future__ import annotations

import re

from app.classifiers.base import BaseClassifier
from app.schemas import ClassificationResult, TaskCategory


class RuleBasedClassifier(BaseClassifier):
    """Deterministic, transparent pattern-matching classifier."""

    VERSION = "rule_v1"

    # Pre-compiled regex patterns for each category

    CODING_PATTERNS = [
        r"```",                                      # Code blocks
        r"\b(?:def|class|lambda|return)\b",          # Python keywords
        r"\b(?:function|const|let|var|async|await)\b", # JS keywords
        r"\b(?:int|float|void|public|private)\b",     # Typed languages
        r"\b(?:debug|fix|syntax|compile|runtime|bug|refactor)\b",
        r"\b(?:sql|query|select\s+.*\s+from|insert\s+into)\b",
        r"\b(?:html|css|json|yaml|xml|regex)\b",
        r"\b(?:python|javascript|typescript|java|rust|golang|c#)\b",
        r"(?:c\+\+|\bc\s+programming|\bc\s+code|\bc\s+compiler)\b",                            # C and C++
        r"\b(?:algorithm|binary search|sorting|quicksort|mergesort|linked list|tree|graph)\b",
        r"\b(?:time complexity|space complexity|big o)\b",
        r"\b(?:api|endpoint|rest|graphql|docker|git)\b",
        r"\b(?:write\s+a\s+(?:script|program|code|function)|implement\b)",
    ]

    MATH_PATTERNS = [
        r"\b(?:solve|calculate|compute|derive|integrate|differentiate)\b",
        r"\b(?:integral|derivative|calculus|algebra|matrix|matrices|vector)\b",
        r"\b(?:probability|statistics|mean|median|variance|deviation)\b",
        r"\b(?:geometry|triangle|circle|hypotenuse|pythagorean)\b",
        r"\b(?:equation|polynomial|quadratic|linear algebra|eigenvalue)\b",
        r"\b(?:prime number|factor|fibonacci|factorial)\b",
        r"[\d\s]+[\+\-\*\/\^%][\d\s]+=",            # e.g. 5 + 3 =
        r"\b\d+\s*[\+\-\*\/]\s*\d+\b",              # e.g. 24 * 7
        r"\b(?:sqrt|sin|cos|tan|log|ln)\(",          # functions
    ]

    SUMMARIZATION_PATTERNS = [
        r"\b(?:summarize|summarise|summary)\b",
        r"\btl;?dr\b",
        r"\b(?:key\s+(?:takeaways|points|highlights))\b",
        r"\b(?:in\s+a\s+nutshell|briefly\s+explain|condense|in\s+brief)\b",
        r"\b(?:give\s+me\s+the\s+gist|bullet\s+points?\s+summary)\b",
        r"\b(?:executive\s+summary|recap)\b",
    ]

    REASONING_PATTERNS = [
        r"\b(?:compare\s+and\s+contrast|pros\s+and\s+cons|advantages\s+and\s+disadvantages)\b",
        r"\b(?:evaluate|analyze|analyse|critique|assess)\b",
        r"\b(?:why\s+does|why\s+is|what\s+causes|how\s+come)\b",
        r"\b(?:trade-?offs?|implications?|consequences?)\b",
        r"\b(?:deduce|infer|hypothesis|logical\s+conclusion)\b",
        r"\b(?:explain\s+the\s+difference\s+between)\b",
        r"\b(?:step[- ]by[- ]step\s+(?:reasoning|thought|analysis))\b",
        r"\b(?:what\s+if|counter-?argument|ethical\s+implications)\b",
    ]

    GENERAL_PATTERNS = [
        r"\b(?:who\s+is|who\s+was|what\s+is|what\s+are|where\s+is|when\s+did)\b",
        r"\b(?:tell\s+me\s+about|history\s+of|biography\s+of|capital\s+of)\b",
        r"\b(?:hello|hi|hey|greetings|how\s+are\s+you)\b",
        r"\b(?:recipe|translate|recommend|movie|book|travel)\b",
    ]

    @property
    def version(self) -> str:
        return self.VERSION

    def classify(self, prompt: str) -> ClassificationResult:
        """
        Classify prompt using pattern matching with precedence.

        Precedence order:
        1. Summarization (specific user intent)
        2. Coding (technical indicators / code keywords)
        3. Math (mathematical / computational tasks)
        4. Reasoning (analytical / comparative tasks)
        5. General (informational / conversational)
        6. Unknown (ambiguous or unrecognized)
        """
        cleaned = prompt.strip().lower()

        if not cleaned or len(cleaned) < 2:
            return ClassificationResult(
                category=TaskCategory.UNKNOWN,
                confidence=1.0,
                rationale="Prompt is too short or empty to determine a category.",
                classifier_version=self.VERSION,
            )

        # 1. Summarization check
        for pat in self.SUMMARIZATION_PATTERNS:
            if re.search(pat, cleaned, re.IGNORECASE):
                return ClassificationResult(
                    category=TaskCategory.SUMMARIZATION,
                    confidence=0.9,
                    rationale=f"Matched summarization pattern: '{pat}'",
                    classifier_version=self.VERSION,
                )

        # 2. Coding check
        coding_matches = [pat for pat in self.CODING_PATTERNS if re.search(pat, cleaned, re.IGNORECASE)]
        if coding_matches:
            return ClassificationResult(
                category=TaskCategory.CODING,
                confidence=min(1.0, 0.7 + len(coding_matches) * 0.1),
                rationale=f"Matched programming keywords/patterns: {coding_matches[:2]}",
                classifier_version=self.VERSION,
            )

        # 3. Math check
        math_matches = [pat for pat in self.MATH_PATTERNS if re.search(pat, cleaned, re.IGNORECASE)]
        if math_matches:
            return ClassificationResult(
                category=TaskCategory.MATH,
                confidence=min(1.0, 0.7 + len(math_matches) * 0.1),
                rationale=f"Matched mathematical keywords/patterns: {math_matches[:2]}",
                classifier_version=self.VERSION,
            )

        # 4. Reasoning check
        reasoning_matches = [pat for pat in self.REASONING_PATTERNS if re.search(pat, cleaned, re.IGNORECASE)]
        if reasoning_matches:
            return ClassificationResult(
                category=TaskCategory.REASONING,
                confidence=min(1.0, 0.65 + len(reasoning_matches) * 0.1),
                rationale=f"Matched analytical/reasoning pattern: {reasoning_matches[:2]}",
                classifier_version=self.VERSION,
            )

        # 5. General check
        general_matches = [pat for pat in self.GENERAL_PATTERNS if re.search(pat, cleaned, re.IGNORECASE)]
        if general_matches:
            return ClassificationResult(
                category=TaskCategory.GENERAL,
                confidence=0.75,
                rationale=f"Matched general informational pattern: {general_matches[:2]}",
                classifier_version=self.VERSION,
            )

        # If it has meaningful words (> 4 words), default to general with lower confidence
        words = cleaned.split()
        if len(words) >= 4:
            return ClassificationResult(
                category=TaskCategory.GENERAL,
                confidence=0.5,
                rationale="No specialized category keywords matched; classified as general query.",
                classifier_version=self.VERSION,
            )

        # Unrecognized short text
        return ClassificationResult(
            category=TaskCategory.UNKNOWN,
            confidence=0.3,
            rationale="No matching category keywords found and prompt lacks structure.",
            classifier_version=self.VERSION,
        )
