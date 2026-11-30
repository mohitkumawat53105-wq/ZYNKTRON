"""
Router package.
"""

from __future__ import annotations

from app.router.fallback import ExecutionOutcome, FallbackManager
from app.router.routing_engine import RoutingEngine, RoutingPolicy, Target

__all__ = [
    "RoutingEngine",
    "RoutingPolicy",
    "Target",
    "FallbackManager",
    "ExecutionOutcome",
]
