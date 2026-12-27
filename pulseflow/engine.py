"""PulseFlow DAG validation and secure local execution engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import time
from typing import Any, Dict, List, Optional, Tuple

from .cards import render_card_html
from .config import ConfigValue
from .decorators import StepSpec
from .storage import RunStore, validate_identifier
from .tokens import generate_token


class DagValidationError(ValueError):
    """Raised when a workflow DAG has cycles, missing nodes, or invalid names."""


@dataclass
class StepContext:
    flow_id: str
    run_id: str
    step_name: str
    config: ConfigValue
    artifacts: Dict[str, Any] = field(default_factory=dict)
    attempt: int = 0

    def emit_metric(self, key: str, value: Any) -> None:
        self._metrics[key] = value

    def __post_init__(self) -> None:
        self._metrics: Dict[str, Any] = {}

    @property
    def metrics(self) -> Dict[str, Any]:
        return dict(self._metrics)


@dataclass
class StepResult:
    name: str
    stage: str
    status: str
    duration_ms: float
    attempts: int
    metrics: Dict[str, Any]
    artifact_keys: List[str]
    security: Dict[str, Any]
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "stage": self.stage,
            "status": self.status,
            "duration_ms": round(self.duration_ms, 3),
            "attempts": self.attempts,
            "metrics": self.metrics,
            "artifact_keys": self.artifact_keys,
            "security": self.security,
            "error": self.error,
        }


@dataclass
class FlowRunResult:
    flow_id: str
    run_id: str
    category: str
    title: str
    description: str
    status: str
    started_at: str
    finished_at: str
    total_duration_ms: float
    run_token_preview: str
    steps: List[StepResult]
    edges: List[Dict[str, str]]
    summary_metrics: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "flow_id": self.flow_id,
            "run_id": self.run_id,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "total_duration_ms": round(self.total_duration_ms, 3),
            "run_token_preview": self.run_token_preview,
            "steps": [s.to_dict() for s in self.steps],
            "edges": self.edges,
            "summary_metrics": self.summary_metrics,
        }


class Flow:
    """Declarative, security-hardened AI/ML/RL DAG workflow."""

    def __init__(
        self,
        flow_id: str,
        *,
        title: str = "",
        category: str = "Hybrid",
        description: str = "",
        config: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.flow_id = validate_identifier(flow_id, "flow_id")
        self.title = title or flow_id
        self.category = category
        self.description = description
        self.config = ConfigValue(config or {})
        self._steps: Dict[str, StepSpec] = {}

    def add_step(self, fn: Any) -> "Flow":
        meta = getattr(fn, "_pulseflow_meta", None)
        if not meta or not meta.get("is_step"):
            raise DagValidationError(f"Function {fn!r} is not decorated with @step")
        name = validate_identifier(fn.__name__, "step_name")
        if name in self._steps:
            raise DagValidationError(f"Duplicate step name: {name!r}")
        self._steps[name] = StepSpec(
            name=name,
            fn=fn,
            stage=meta["stage"],
            next_steps=tuple(meta["next_steps"]),
            description=meta["description"],
            decorators=list(meta["decorators"]),
            secrets=meta["secrets"],
            retry=meta["retry"],
            sandbox=meta["sandbox"],
            card=meta["card"],
        )
        return self

    def topological_order(self) -> List[str]:
        if not self._steps:
            raise DagValidationError("Flow contains no steps")
        indegree: Dict[str, int] = {name: 0 for name in self._steps}
        for spec in self._steps.values():
            for nxt in spec.next_steps:
                if nxt not in self._steps:
                    raise DagValidationError(
                        f"Step {spec.name!r} references missing next step {nxt!r}"
                    )
                indegree[nxt] += 1

        queue = sorted(name for name, deg in indegree.items() if deg == 0)
        order: List[str] = []
        while queue:
            cur = queue.pop(0)
            order.append(cur)
            for nxt in self._steps[cur].next_steps:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
            queue.sort()

        if len(order) != len(self._steps):
            raise DagValidationError("Flow DAG contains a cycle")
        return order

    def describe_dag(self) -> Dict[str, Any]:
        order = self.topological_order()
        edges: List[Dict[str, str]] = []
        nodes: List[Dict[str, Any]] = []
        for name in order:
            spec = self._steps[name]
            nodes.append(
                {
                    "id": spec.name,
                    "stage": spec.stage,
                    "description": spec.description,
                    "decorators": [d.name for d in spec.decorators],
                    "security": {
                        "allow_pickle": spec.sandbox.allow_pickle,
                        "read_only_root": spec.sandbox.read_only_root,
                        "network_egress": spec.sandbox.network_egress,
                        "secrets_allow_override": (
                            spec.secrets.allow_override if spec.secrets else False
                        ),
                    },
                }
            )
            for nxt in spec.next_steps:
                edges.append({"from": spec.name, "to": nxt})
        return {
            "flow_id": self.flow_id,
            "title": self.title,
            "category": self.category,
            "description": self.description,
            "nodes": nodes,
            "edges": edges,
        }

    def run(
        self,
        *,
        run_id: Optional[str] = None,
        store: Optional[RunStore] = None,
        config_override: Optional[Dict[str, Any]] = None,
    ) -> FlowRunResult:
        order = self.topological_order()
        started_dt = datetime.now(timezone.utc)
        t0 = time.perf_counter()

        active_run_id = validate_identifier(
            run_id or f"run-{started_dt.strftime('%Y%m%d%H%M%S')}-{int(t0 * 1000) % 10000:04d}",
            "run_id",
        )
        run_token = generate_token("pf")
        merged_cfg = self.config.to_dict()
        if config_override:
            merged_cfg.update(config_override)
        cfg_val = ConfigValue(merged_cfg)

        shared_artifacts: Dict[str, Any] = {}
        step_results: List[StepResult] = []
        overall_status = "succeeded"
        summary_metrics: Dict[str, Any] = {}
        edges = [
            {"from": name, "to": nxt}
            for name in order
            for nxt in self._steps[name].next_steps
        ]

        for name in order:
            spec = self._steps[name]
            step_t0 = time.perf_counter()
            attempts = 0
            last_error: Optional[str] = None
            ctx = StepContext(
                flow_id=self.flow_id,
                run_id=active_run_id,
                step_name=name,
                config=cfg_val,
                artifacts=shared_artifacts,
            )
            before_keys = set(shared_artifacts.keys())
            status = "succeeded"

            max_attempts = spec.retry.times + 1
            for attempt in range(max_attempts):
                attempts = attempt + 1
                ctx.attempt = attempt
                try:
                    out = spec.fn(ctx)
                    if isinstance(out, dict):
                        shared_artifacts.update(out)
                    last_error = None
                    status = "succeeded"
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = f"{type(exc).__name__}: {exc}"
                    status = "failed"
                    if attempt + 1 < max_attempts and spec.retry.backoff_seconds > 0:
                        time.sleep(min(spec.retry.backoff_seconds * (2 ** attempt), 1.0))

            duration_ms = (time.perf_counter() - step_t0) * 1000.0
            new_keys = sorted(set(shared_artifacts.keys()) - before_keys)
            metrics = ctx.metrics
            for mk, mv in metrics.items():
                if isinstance(mv, (int, float, str, bool)):
                    summary_metrics[f"{name}.{mk}"] = mv

            sec_snapshot = {
                "allow_pickle": spec.sandbox.allow_pickle,
                "read_only_root": spec.sandbox.read_only_root,
                "network_egress": spec.sandbox.network_egress,
                "secrets_allow_override": (
                    spec.secrets.allow_override if spec.secrets else False
                ),
                "spec_codec": "strict-json-v1",
                "config_engine": "structured-no-eval",
            }

            step_results.append(
                StepResult(
                    name=name,
                    stage=spec.stage,
                    status=status,
                    duration_ms=duration_ms,
                    attempts=attempts,
                    metrics=metrics,
                    artifact_keys=new_keys,
                    security=sec_snapshot,
                    error=last_error,
                )
            )

            if store is not None and spec.card is not None:
                md_summary = (
                    f"## {spec.name}\n\n"
                    f"- **Stage:** `{spec.stage}`\n"
                    f"- **Status:** `{status}`\n"
                    f"- **Sandbox:** read-only root `{spec.sandbox.read_only_root}`, "
                    f"pickle `{spec.sandbox.allow_pickle}`\n"
                )
                card_html = render_card_html(spec.card.title, md_summary, metrics)
                store.save_card(self.flow_id, active_run_id, spec.name, card_html)

            if status == "failed":
                overall_status = "failed"
                break

        finished_dt = datetime.now(timezone.utc)
        total_ms = (time.perf_counter() - t0) * 1000.0
        result = FlowRunResult(
            flow_id=self.flow_id,
            run_id=active_run_id,
            category=self.category,
            title=self.title,
            description=self.description,
            status=overall_status,
            started_at=started_dt.isoformat(),
            finished_at=finished_dt.isoformat(),
            total_duration_ms=total_ms,
            run_token_preview=run_token[:12] + "...",
            steps=step_results,
            edges=edges,
            summary_metrics=summary_metrics,
        )
        if store is not None:
            store.save_run(self.flow_id, active_run_id, result.to_dict())
        return result
