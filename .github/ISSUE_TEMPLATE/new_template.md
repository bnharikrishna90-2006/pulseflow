---
name: New Pipeline Template
about: Propose a reusable ML, AI, RL, or multimodal workflow template
labels: enhancement, template
---

## Template Summary
Describe the domain and workflow stages.

## Security Defaults Confirmed
- [ ] Zero `eval()`, `exec()`, `pickle`, or `shell=True`
- [ ] Uses `@sandbox(network_egress=False, read_only_root=True, allow_pickle=False)`
- [ ] Includes an end-to-end test in `tests/test_templates.py`
