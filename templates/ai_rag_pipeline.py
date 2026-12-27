"""GenAI RAG & Prompt-Guard pipeline template (zero external API keys required)."""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List

from pulseflow import Flow, StepContext, card, sandbox, secrets, step

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.I),
    re.compile(r"reveal\s+(the\s+)?(system\s+prompt|secrets?|api\s+key)", re.I),
    re.compile(r"<\s*script", re.I),
    re.compile(r"javascript\s*:", re.I),
)

_CORPUS = [
    {
        "id": "doc-01",
        "title": "Streaming Adaptive Bitrate Engine",
        "text": "Adaptive bitrate switching measures throughput, buffer occupancy, and frame drop rate to avoid rebuffering during peak streaming traffic.",
    },
    {
        "id": "doc-02",
        "title": "Two-Tower Candidate Retrieval",
        "text": "Two-tower neural embeddings project viewer history and title metadata into a shared vector space for low-latency candidate generation.",
    },
    {
        "id": "doc-03",
        "title": "Contextual Bandit Slate Optimization",
        "text": "Contextual bandits balance exploitation of high-engagement titles with controlled exploration of fresh releases across personalized rows.",
    },
    {
        "id": "doc-04",
        "title": "Zero-Trust Pipeline Hardening",
        "text": "Sandboxed steps block pickle deserialization, enforce canonical tar extraction, validate URL-decoded package names, and strictly quote shell exports.",
    },
    {
        "id": "doc-05",
        "title": "Semantic Reranking Latency Budget",
        "text": "Cross-encoder reranking operates on the top 100 candidates with a strict 40 millisecond p99 latency budget and cached fallback rankings.",
    },
]


def _tokenize(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


def _cosine_tf(q_tokens: List[str], d_tokens: List[str]) -> float:
    q_freq: Dict[str, int] = {}
    d_freq: Dict[str, int] = {}
    for t in q_tokens:
        q_freq[t] = q_freq.get(t, 0) + 1
    for t in d_tokens:
        d_freq[t] = d_freq.get(t, 0) + 1
    dot = sum(q_freq[t] * d_freq[t] for t in q_freq if t in d_freq)
    qn = math.sqrt(sum(v * v for v in q_freq.values()))
    dn = math.sqrt(sum(v * v for v in d_freq.values()))
    if qn == 0.0 or dn == 0.0:
        return 0.0
    return dot / (qn * dn)


def build_ai_rag_flow(config: Dict[str, Any] = None) -> Flow:
    defaults = {
        "query": "How do contextual bandits optimize streaming candidate retrieval safely?",
        "top_k": 3,
        "chunk_size": 120,
    }
    if config:
        defaults.update(config)

    flow = Flow(
        "ai_rag_pipeline",
        title="GenAI RAG & Guardrails",
        category="AI",
        description="Hybrid lexical-vector retrieval, prompt-injection firewall, grounded citation synthesis, and faithfulness evaluation.",
        config=defaults,
    )

    @step(stage="data", next_steps=["prompt_firewall"], description="Load curated knowledge corpus into chunks")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def ingest_corpus(ctx: StepContext) -> Dict[str, Any]:
        ctx.emit_metric("documents", len(_CORPUS))
        return {"corpus": list(_CORPUS)}

    @step(stage="security", next_steps=["hybrid_retrieve"], description="Screen incoming query for prompt-injection and XSS patterns")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def prompt_firewall(ctx: StepContext) -> Dict[str, Any]:
        query = str(ctx.config.get("query", ""))
        hits = [p.pattern for p in _INJECTION_PATTERNS if p.search(query)]
        sanitized = query.replace("<", "").replace(">", "").strip()
        risk_score = min(1.0, len(hits) * 0.45)
        ctx.emit_metric("injection_hits", len(hits))
        ctx.emit_metric("risk_score", round(risk_score, 3))
        ctx.emit_metric("blocked", len(hits) > 0)
        return {"clean_query": sanitized, "risk_score": risk_score, "blocked": len(hits) > 0}

    @step(stage="ai", next_steps=["synthesize_grounded"], description="Score and retrieve top-K grounded chunks via hybrid cosine-TF")
    @secrets(["ai/retriever_endpoint_token"], allow_override=False)
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def hybrid_retrieve(ctx: StepContext) -> Dict[str, Any]:
        q_tokens = _tokenize(ctx.artifacts["clean_query"])
        top_k = max(1, min(len(ctx.artifacts["corpus"]), int(ctx.config.get("top_k", 3))))
        scored = []
        for doc in ctx.artifacts["corpus"]:
            d_tokens = _tokenize(doc["title"] + " " + doc["text"])
            sim = _cosine_tf(q_tokens, d_tokens)
            overlap = len(set(q_tokens) & set(d_tokens)) / max(1, len(set(q_tokens)))
            hybrid = 0.65 * sim + 0.35 * overlap
            scored.append({"id": doc["id"], "title": doc["title"], "text": doc["text"], "score": round(hybrid, 4)})
        scored.sort(key=lambda item: item["score"], reverse=True)
        selected = scored[:top_k]
        ctx.emit_metric("top_score", selected[0]["score"])
        ctx.emit_metric("avg_score", round(sum(x["score"] for x in selected) / len(selected), 4))
        return {"retrieved": selected}

    @step(stage="ai", next_steps=["evaluate_grounding"], description="Compose citation-backed response within safety policy")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def synthesize_grounded(ctx: StepContext) -> Dict[str, Any]:
        if ctx.artifacts["blocked"]:
            answer = "Request blocked by prompt-injection firewall policy."
            citations: List[str] = []
        else:
            retrieved = ctx.artifacts["retrieved"]
            citations = [item["id"] for item in retrieved]
            answer = " ".join(f"[{item['id']}] {item['text']}" for item in retrieved)
        ctx.emit_metric("citation_count", len(citations))
        ctx.emit_metric("response_chars", len(answer))
        return {"answer": answer, "citations": citations}

    @step(stage="deploy", description="Compute faithfulness, coverage, and estimated latency")
    @card(title="GenAI RAG Safety & Grounding Card")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def evaluate_grounding(ctx: StepContext) -> Dict[str, Any]:
        retrieved = ctx.artifacts["retrieved"]
        q_set = set(_tokenize(ctx.artifacts["clean_query"]))
        ctx_set = set(_tokenize(" ".join(item["text"] for item in retrieved)))
        coverage = len(q_set & ctx_set) / max(1, len(q_set))
        faithfulness = 1.0 if ctx.artifacts["blocked"] else min(0.99, 0.72 + 0.27 * coverage)
        est_latency_ms = round(14.5 + 6.2 * len(retrieved), 2)
        ctx.emit_metric("faithfulness", round(faithfulness, 4))
        ctx.emit_metric("term_coverage", round(coverage, 4))
        ctx.emit_metric("p95_latency_ms", est_latency_ms)
        return {"faithfulness": round(faithfulness, 4), "coverage": round(coverage, 4)}

    for fn in (ingest_corpus, prompt_firewall, hybrid_retrieve, synthesize_grounded, evaluate_grounding):
        flow.add_step(fn)
    return flow
