"""Flagship Hybrid Streaming Pipeline: Data -> ML -> AI -> RL -> Security -> Canary."""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List

from pulseflow import Flow, StepContext, card, retry, sandbox, secrets, step

_CATALOG = [
    {"id": "t-101", "title": "Solaris Drift", "genre": "scifi", "quality": 0.91, "fresh": 0.85, "vec": (0.9, 0.2, 0.1)},
    {"id": "t-102", "title": "Midnight Harbor", "genre": "thriller", "quality": 0.88, "fresh": 0.62, "vec": (0.3, 0.9, 0.2)},
    {"id": "t-103", "title": "Laugh Track Zero", "genre": "comedy", "quality": 0.79, "fresh": 0.73, "vec": (0.1, 0.2, 0.95)},
    {"id": "t-104", "title": "Deep Ocean Atlas", "genre": "doc", "quality": 0.93, "fresh": 0.41, "vec": (0.6, 0.3, 0.4)},
    {"id": "t-105", "title": "Quantum Heist", "genre": "scifi", "quality": 0.84, "fresh": 0.94, "vec": (0.85, 0.7, 0.1)},
    {"id": "t-106", "title": "City of Lanterns", "genre": "drama", "quality": 0.86, "fresh": 0.58, "vec": (0.4, 0.5, 0.6)},
]


def _cosine(a: tuple, b: tuple) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / max(1e-9, na * nb)


def build_streaming_recsys_flow(config: Dict[str, Any] = None) -> Flow:
    defaults = {
        "seed": 2026,
        "viewer_profile": [0.85, 0.45, 0.20],
        "candidate_k": 5,
        "rl_epsilon": 0.15,
        "canary_traffic_pct": 10,
    }
    if config:
        defaults.update(config)

    flow = Flow(
        "streaming_recsys_hybrid",
        title="Streaming Hybrid RecSys (ML + AI + RL)",
        category="Hybrid",
        description="Netflix/Prime-caliber end-to-end streaming recommendation architecture uniting ML candidate generation, AI semantic re-ranking, RL slate optimization, and zero-trust security gates.",
        config=defaults,
    )

    @step(stage="data", next_steps=["ml_candidate_gen"], description="Ingest streaming events and catalog feature store")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def ingest_feature_store(ctx: StepContext) -> Dict[str, Any]:
        ctx.emit_metric("catalog_items", len(_CATALOG))
        ctx.emit_metric("feature_dims", 3)
        return {"catalog": list(_CATALOG)}

    @step(stage="ml", next_steps=["ai_semantic_rerank"], description="Two-stage ML candidate scoring (quality + freshness blend)")
    @retry(times=1, backoff_seconds=0.01)
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def ml_candidate_gen(ctx: StepContext) -> Dict[str, Any]:
        k = max(2, min(len(ctx.artifacts["catalog"]), int(ctx.config.get("candidate_k", 5))))
        ranked = []
        for item in ctx.artifacts["catalog"]:
            ml_score = 0.65 * item["quality"] + 0.35 * item["fresh"]
            ranked.append({**item, "ml_score": round(ml_score, 4)})
        ranked.sort(key=lambda r: r["ml_score"], reverse=True)
        top = ranked[:k]
        ctx.emit_metric("candidates", len(top))
        ctx.emit_metric("avg_ml_score", round(sum(r["ml_score"] for r in top) / len(top), 4))
        return {"candidates": top}

    @step(stage="ai", next_steps=["rl_slate_policy"], description="Semantic vector affinity re-ranking (AI embedding tower)")
    @secrets(["ai/embedding_service_key"], allow_override=False)
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def ai_semantic_rerank(ctx: StepContext) -> Dict[str, Any]:
        profile = tuple(float(v) for v in ctx.config.get("viewer_profile", [0.85, 0.45, 0.20]))
        reranked = []
        for item in ctx.artifacts["candidates"]:
            aff = _cosine(profile, item["vec"])
            ai_score = 0.55 * aff + 0.45 * item["ml_score"]
            reranked.append({**item, "affinity": round(aff, 4), "ai_score": round(ai_score, 4)})
        reranked.sort(key=lambda r: r["ai_score"], reverse=True)
        ctx.emit_metric("top_affinity", reranked[0]["affinity"])
        ctx.emit_metric("top_title", reranked[0]["title"])
        return {"reranked": reranked}

    @step(stage="rl", next_steps=["security_policy_gate"], description="RL epsilon-exploration slate optimizer for long-term retention")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def rl_slate_policy(ctx: StepContext) -> Dict[str, Any]:
        rng = random.Random(int(ctx.config.get("seed", 2026)))
        eps = float(ctx.config.get("rl_epsilon", 0.15))
        items = list(ctx.artifacts["reranked"])
        explored = False
        if len(items) >= 3 and rng.random() < eps:
            # Controlled exploration swaps #2 with a fresh lower-ranked candidate
            items[1], items[-1] = items[-1], items[1]
            explored = True
        exp_reward = round(sum(item["ai_score"] * (0.9 ** idx) for idx, item in enumerate(items[:3])) / 2.71, 4)
        ctx.emit_metric("exploration_applied", explored)
        ctx.emit_metric("expected_reward", exp_reward)
        ctx.emit_metric("slate_top_3", [i["title"] for i in items[:3]])
        return {"final_slate": items[:3], "expected_reward": exp_reward}

    @step(stage="security", next_steps=["canary_deploy"], description="Enforce diversity, non-pickle, strict-bool, and CSP card checks")
    @card(title="Hybrid RecSys Security & Quality Gate")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def security_policy_gate(ctx: StepContext) -> Dict[str, Any]:
        slate = ctx.artifacts["final_slate"]
        genres = {item["genre"] for item in slate}
        diversity = round(len(genres) / max(1, len(slate)), 3)
        gate_passed = diversity >= 0.5 and ctx.artifacts["expected_reward"] >= 0.5
        ctx.emit_metric("genre_diversity", diversity)
        ctx.emit_metric("gate_passed", gate_passed)
        return {"gate_passed": gate_passed}

    @step(stage="deploy", description="Promote validated JSON slate policy to canary ring")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def canary_deploy(ctx: StepContext) -> Dict[str, Any]:
        pct = int(ctx.config.get("canary_traffic_pct", 10))
        ctx.emit_metric("canary_traffic_pct", pct)
        ctx.emit_metric("deployment_status", "canary_live" if ctx.artifacts["gate_passed"] else "held_back")
        return {"canary_status": "canary_live" if ctx.artifacts["gate_passed"] else "held_back"}

    for fn in (
        ingest_feature_store,
        ml_candidate_gen,
        ai_semantic_rerank,
        rl_slate_policy,
        security_policy_gate,
        canary_deploy,
    ):
        flow.add_step(fn)
    return flow
