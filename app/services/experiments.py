"""
Read-only experiment report loader.

The Experiments page must display real, on-disk benchmark output. This module
never invents metrics: missing or malformed reports are returned as unavailable.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from app.config import _PROJECT_ROOT
from app.schemas import ExperimentFile, ExperimentsResponse

_EVAL_DIR = _PROJECT_ROOT / "data" / "evaluation"
_DATASET_PATH = _EVAL_DIR / "dataset.json"


def _load_report(key: str, filename: str) -> ExperimentFile:
    path = _EVAL_DIR / filename
    relative = path.relative_to(_PROJECT_ROOT).as_posix()
    if not path.exists():
        return ExperimentFile(
            key=key,
            available=False,
            relative_path=relative,
            error="Report file not found.",
        )

    generated_at = datetime.fromtimestamp(
        path.stat().st_mtime, tz=timezone.utc
    ).isoformat()

    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return ExperimentFile(
            key=key,
            available=False,
            relative_path=relative,
            generated_at=generated_at,
            error=f"Report could not be parsed: {exc}",
        )

    return ExperimentFile(
        key=key,
        available=True,
        relative_path=relative,
        generated_at=generated_at,
        report=report,
    )


def _dataset_size() -> int | None:
    if not _DATASET_PATH.exists():
        return None
    try:
        data = json.loads(_DATASET_PATH.read_text(encoding="utf-8"))
        return len(data) if isinstance(data, list) else None
    except Exception:
        return None


def load_experiments() -> ExperimentsResponse:
    return ExperimentsResponse(
        classification=_load_report(
            "classification", "experiment1_classification_report.json"
        ),
        routing=_load_report("routing", "experiment2_routing_report.json"),
        strategy=_load_report("strategy", "experiment3_strategy_benchmark.json"),
        dataset_size=_dataset_size(),
    )
