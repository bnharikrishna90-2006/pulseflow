# Contributing to PulseFlow

Thanks for helping grow an open, secure AI/ML/RL workflow template!

## Adding a New Pipeline Template

1. Create `templates/<your_template>.py` exposing `build_<name>_flow(config=None) -> Flow`.
2. Decorate steps with `@step(...)` and explicit `@sandbox(...)` defaults (`allow_pickle=False`, `read_only_root=True`, `network_egress=False`).
3. Register the factory in `templates/__init__.py` (`TEMPLATE_REGISTRY`).
4. Add a matching blueprint entry in `web/data.js` so it appears in the Studio UI carousel and interactive DAG viewer.
5. Add an end-to-end test in `tests/test_templates.py`.

## Security Checklist for PRs

- No `eval()`, `exec()`, `pickle`, or `subprocess(..., shell=True)`.
- All file writes go through `safe_join()` / `RunStore`.
- All frontend DOM rendering uses `textContent` / `createElement` (no untrusted `innerHTML`).
- Run `python3 -m unittest discover -s tests -v` and `python3 -m pulseflow audit` before opening a PR.
