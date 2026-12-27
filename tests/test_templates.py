"""End-to-end execution tests for all 5 PulseFlow ML/AI/RL/Multimodal/Hybrid templates."""

from __future__ import annotations

import tempfile
import unittest

from pulseflow.storage import RunStore
from templates import TEMPLATE_REGISTRY


class TestTemplates(unittest.TestCase):
    def test_all_templates_run_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = RunStore(tmp)
            self.assertEqual(len(TEMPLATE_REGISTRY), 5)
            for name, factory in TEMPLATE_REGISTRY.items():
                with self.subTest(template=name):
                    flow = factory()
                    dag = flow.describe_dag()
                    self.assertGreaterEqual(len(dag["nodes"]), 4)
                    result = flow.run(store=store)
                    self.assertEqual(result.status, "succeeded")
                    self.assertEqual(len(result.steps), len(dag["nodes"]))
                    for st in result.steps:
                        self.assertEqual(st.status, "succeeded")
                        self.assertIs(st.security["allow_pickle"], False)
                        self.assertIs(st.security["read_only_root"], True)
                        self.assertIs(st.security["secrets_allow_override"], False)


if __name__ == "__main__":
    unittest.main()
