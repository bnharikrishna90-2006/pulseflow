"""Built-in PulseFlow pipeline template registry."""

from __future__ import annotations

from typing import Callable, Dict

from pulseflow import Flow

from .ai_rag_pipeline import build_ai_rag_flow
from .cv_multimodal_pipeline import build_cv_multimodal_flow
from .ml_pipeline import build_ml_flow
from .rl_agent_pipeline import build_rl_agent_flow
from .streaming_recsys_hybrid import build_streaming_recsys_flow

TEMPLATE_REGISTRY: Dict[str, Callable[[], Flow]] = {
    "streaming_recsys_hybrid": build_streaming_recsys_flow,
    "ml_pipeline": build_ml_flow,
    "ai_rag_pipeline": build_ai_rag_flow,
    "rl_agent_pipeline": build_rl_agent_flow,
    "cv_multimodal_pipeline": build_cv_multimodal_flow,
}

__all__ = ["TEMPLATE_REGISTRY"]
