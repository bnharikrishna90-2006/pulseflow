"""Classic Machine Learning pipeline template (logistic regression + CV, pure JSON)."""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Tuple

from pulseflow import Flow, StepContext, card, retry, sandbox, secrets, step


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _dot(w: List[float], x: List[float]) -> float:
    return sum(a * b for a, b in zip(w, x))


def _make_dataset(seed: int, n: int = 180) -> List[Tuple[List[float], int]]:
    rng = random.Random(seed)
    rows: List[Tuple[List[float], int]] = []
    for _ in range(n):
        watch_ratio = rng.random()
        recency = rng.random()
        genre_match = rng.random()
        completion_hist = rng.random()
        noise = rng.gauss(0.0, 0.25)
        score = 2.4 * watch_ratio + 1.8 * genre_match + 1.5 * completion_hist - 1.2 * recency + noise
        label = 1 if score >= 2.2 else 0
        rows.append(([watch_ratio, recency, genre_match, completion_hist], label))
    return rows


def _train_logreg(
    train_rows: List[Tuple[List[float], int]],
    lr: float,
    epochs: int,
    l2: float,
) -> Tuple[List[float], float, List[float]]:
    dim = len(train_rows[0][0])
    w = [0.0] * dim
    b = 0.0
    losses: List[float] = []
    n = float(len(train_rows))

    for _ in range(epochs):
        gw = [0.0] * dim
        gb = 0.0
        total_loss = 0.0
        for x, y in train_rows:
            p = _sigmoid(_dot(w, x) + b)
            p_clamped = max(1e-7, min(1.0 - 1e-7, p))
            total_loss += -(y * math.log(p_clamped) + (1 - y) * math.log(1 - p_clamped))
            err = p - y
            for j in range(dim):
                gw[j] += err * x[j]
            gb += err
        for j in range(dim):
            w[j] -= lr * (gw[j] / n + l2 * w[j])
        b -= lr * (gb / n)
        losses.append(round(total_loss / n, 4))
    return w, b, losses


def _eval_binary(
    rows: List[Tuple[List[float], int]], w: List[float], b: float
) -> Dict[str, float]:
    tp = fp = tn = fn = 0
    for x, y in rows:
        pred = 1 if _sigmoid(_dot(w, x) + b) >= 0.5 else 0
        if pred == 1 and y == 1:
            tp += 1
        elif pred == 1 and y == 0:
            fp += 1
        elif pred == 0 and y == 0:
            tn += 1
        else:
            fn += 1
    acc = (tp + tn) / max(1, len(rows))
    prec = tp / max(1, tp + fp)
    rec = tp / max(1, tp + fn)
    f1 = 2 * prec * rec / max(1e-9, prec + rec)
    return {
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
    }


def build_ml_flow(config: Dict[str, Any] = None) -> Flow:
    defaults = {
        "seed": 42,
        "dataset_size": 180,
        "learning_rate": 0.45,
        "epochs": 40,
        "l2_reg": 0.01,
    }
    if config:
        defaults.update(config)

    flow = Flow(
        "ml_pipeline",
        title="Supervised ML Pipeline",
        category="ML",
        description="Deterministic tabular classifier with z-score scaling, L2 logistic regression, validation metrics, and pickle-free JSON model export.",
        config=defaults,
    )

    @step(stage="data", next_steps=["scale_features"], description="Generate deterministic viewer engagement split")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def ingest_dataset(ctx: StepContext) -> Dict[str, Any]:
        seed = int(ctx.config.get("seed", 42))
        n = int(ctx.config.get("dataset_size", 180))
        rows = _make_dataset(seed, n)
        split = int(len(rows) * 0.75)
        train_rows, val_rows = rows[:split], rows[split:]
        ctx.emit_metric("total_rows", len(rows))
        ctx.emit_metric("train_rows", len(train_rows))
        ctx.emit_metric("val_rows", len(val_rows))
        return {"train_rows": train_rows, "val_rows": val_rows}

    @step(stage="ml", next_steps=["train_classifier"], description="Compute leak-free z-score scaler on train split only")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def scale_features(ctx: StepContext) -> Dict[str, Any]:
        train_rows = ctx.artifacts["train_rows"]
        val_rows = ctx.artifacts["val_rows"]
        dim = len(train_rows[0][0])
        means = [sum(x[j] for x, _ in train_rows) / len(train_rows) for j in range(dim)]
        stds = [
            max(
                1e-6,
                math.sqrt(
                    sum((x[j] - means[j]) ** 2 for x, _ in train_rows) / len(train_rows)
                ),
            )
            for j in range(dim)
        ]

        def _tx(rows):
            return [([(x[j] - means[j]) / stds[j] for j in range(dim)], y) for x, y in rows]

        ctx.emit_metric("features", dim)
        ctx.emit_metric("mean_watch_ratio", round(means[0], 4))
        return {
            "train_scaled": _tx(train_rows),
            "val_scaled": _tx(val_rows),
            "scaler": {"means": [round(m, 5) for m in means], "stds": [round(s, 5) for s in stds]},
        }

    @step(stage="ml", next_steps=["evaluate_model"], description="Train L2-regularized logistic regression")
    @retry(times=1, backoff_seconds=0.01)
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def train_classifier(ctx: StepContext) -> Dict[str, Any]:
        lr = float(ctx.config.get("learning_rate", 0.45))
        epochs = int(ctx.config.get("epochs", 40))
        l2 = float(ctx.config.get("l2_reg", 0.01))
        w, b, losses = _train_logreg(ctx.artifacts["train_scaled"], lr, epochs, l2)
        ctx.emit_metric("final_loss", losses[-1])
        ctx.emit_metric("initial_loss", losses[0])
        ctx.emit_metric("loss_curve", losses)
        return {"weights": [round(v, 5) for v in w], "bias": round(b, 5), "loss_curve": losses}

    @step(stage="security", next_steps=["export_json_model"], description="Evaluate precision, recall, F1 and accuracy")
    @card(title="ML Evaluation Card")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def evaluate_model(ctx: StepContext) -> Dict[str, Any]:
        metrics = _eval_binary(
            ctx.artifacts["val_scaled"],
            ctx.artifacts["weights"],
            ctx.artifacts["bias"],
        )
        for k, v in metrics.items():
            ctx.emit_metric(k, v)
        return {"eval_metrics": metrics}

    @step(stage="deploy", description="Serialize typed JSON model bundle (no pickle)")
    @secrets(["registry/ml_signing_key"], allow_override=False)
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def export_json_model(ctx: StepContext) -> Dict[str, Any]:
        bundle = {
            "format": "pulseflow-linear-json-v1",
            "scaler": ctx.artifacts["scaler"],
            "weights": ctx.artifacts["weights"],
            "bias": ctx.artifacts["bias"],
            "metrics": ctx.artifacts["eval_metrics"],
        }
        ctx.emit_metric("artifact_format", bundle["format"])
        ctx.emit_metric("approved", ctx.artifacts["eval_metrics"]["f1"] >= 0.70)
        return {"model_bundle": bundle}

    for fn in (ingest_dataset, scale_features, train_classifier, evaluate_model, export_json_model):
        flow.add_step(fn)
    return flow
