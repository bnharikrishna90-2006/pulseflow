"""Unit tests for the PulseFlow DAG validation and execution engine."""

from __future__ import annotations

import tempfile
import unittest

from pulseflow import Flow, StepContext, retry, step
from pulseflow.engine import DagValidationError
from pulseflow.storage import RunStore


class TestEngine(unittest.TestCase):
    def test_cycle_detection(self) -> None:
        flow = Flow("cyclic_flow")

        @step(stage="data", next_steps=["b"])
        def a(ctx: StepContext):
            return {}

        @step(stage="ml", next_steps=["a"])
        def b(ctx: StepContext):
            return {}

        flow.add_step(a).add_step(b)
        with self.assertRaises(DagValidationError):
            flow.topological_order()

    def test_missing_next_step(self) -> None:
        flow = Flow("missing_ref")

        @step(stage="data", next_steps=["nonexistent"])
        def start(ctx: StepContext):
            return {}

        flow.add_step(start)
        with self.assertRaises(DagValidationError):
            flow.topological_order()

    def test_retry_and_artifact_persistence(self) -> None:
        attempts = {"count": 0}
        flow = Flow("retry_flow", config={"k": 3})

        @step(stage="ml", next_steps=["finish"])
        @retry(times=2, backoff_seconds=0.0)
        def flaky(ctx: StepContext):
            attempts["count"] += 1
            if attempts["count"] < 2:
                raise RuntimeError("transient")
            ctx.emit_metric("recovered", True)
            return {"value": ctx.config.get("k") * 10}

        @step(stage="deploy")
        def finish(ctx: StepContext):
            ctx.emit_metric("final_value", ctx.artifacts["value"])
            return {}

        flow.add_step(flaky).add_step(finish)
        with tempfile.TemporaryDirectory() as tmp:
            store = RunStore(tmp)
            res = flow.run(run_id="r-1", store=store)
            self.assertEqual(res.status, "succeeded")
            self.assertEqual(res.steps[0].attempts, 2)
            self.assertEqual(res.summary_metrics["finish.final_value"], 30)
            loaded = store.load_run("retry_flow", "r-1")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["status"], "succeeded")


if __name__ == "__main__":
    unittest.main()
