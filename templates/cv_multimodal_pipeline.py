"""Multimodal Artwork & Thumbnail Personalization blueprint (streaming-scale UX)."""

from __future__ import annotations

import math
from typing import Any, Dict, List

from pulseflow import Flow, StepContext, card, sandbox, step

_VARIANTS = [
    {"id": "art-action-a", "brightness": 0.62, "contrast": 0.85, "faces": 0.8, "text_area": 0.14},
    {"id": "art-moody-b", "brightness": 0.34, "contrast": 0.72, "faces": 0.3, "text_area": 0.18},
    {"id": "art-vibrant-c", "brightness": 0.78, "contrast": 0.90, "faces": 0.9, "text_area": 0.12},
    {"id": "art-minimal-d", "brightness": 0.50, "contrast": 0.45, "faces": 0.2, "text_area": 0.28},
]


def build_cv_multimodal_flow(config: Dict[str, Any] = None) -> Flow:
    defaults = {"contrast_weight": 0.45, "face_weight": 0.35, "clutter_penalty": 0.25}
    if config:
        defaults.update(config)

    flow = Flow(
        "cv_multimodal_pipeline",
        title="Multimodal Artwork Ranker",
        category="Multimodal",
        description="Streaming thumbnail personalization pipeline scoring visual composition, contrast, face saliency, and clutter guardrails.",
        config=defaults,
    )

    @step(stage="data", next_steps=["extract_visual_embeddings"], description="Load candidate artwork variants and safe metadata")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def load_artwork_variants(ctx: StepContext) -> Dict[str, Any]:
        ctx.emit_metric("variants", len(_VARIANTS))
        return {"variants": list(_VARIANTS)}

    @step(stage="ai", next_steps=["score_accessibility_guard"], description="Compute normalized multimodal visual embeddings")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def extract_visual_embeddings(ctx: StepContext) -> Dict[str, Any]:
        cw = float(ctx.config.get("contrast_weight", 0.45))
        fw = float(ctx.config.get("face_weight", 0.35))
        cp = float(ctx.config.get("clutter_penalty", 0.25))
        scored: List[Dict[str, Any]] = []
        for item in ctx.artifacts["variants"]:
            score = cw * item["contrast"] + fw * item["faces"] - cp * item["text_area"]
            scored.append({"id": item["id"], "score": round(score, 4), "brightness": item["brightness"], "contrast": item["contrast"]})
        scored.sort(key=lambda r: r["score"], reverse=True)
        ctx.emit_metric("top_variant", scored[0]["id"])
        ctx.emit_metric("top_score", scored[0]["score"])
        return {"scored": scored}

    @step(stage="security", next_steps=["publish_artwork_slate"], description="Check WCAG-inspired luminance/contrast accessibility thresholds")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def score_accessibility_guard(ctx: StepContext) -> Dict[str, Any]:
        approved = [r for r in ctx.artifacts["scored"] if r["contrast"] >= 0.45]
        ctx.emit_metric("approved_variants", len(approved))
        return {"approved": approved}

    @step(stage="deploy", description="Publish winning artwork variant with softmax click priors")
    @card(title="Artwork Personalization Card")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def publish_artwork_slate(ctx: StepContext) -> Dict[str, Any]:
        approved = ctx.artifacts["approved"]
        exps = [math.exp(r["score"] * 3.0) for r in approved]
        denom = sum(exps)
        probs = {r["id"]: round(e / denom, 4) for r, e in zip(approved, exps)}
        ctx.emit_metric("winner_prob", probs[approved[0]["id"]])
        return {"allocation": probs}

    for fn in (load_artwork_variants, extract_visual_embeddings, score_accessibility_guard, publish_artwork_slate):
        flow.add_step(fn)
    return flow
