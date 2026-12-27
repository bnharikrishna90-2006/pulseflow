"""Atomic, JSON-only run and artifact storage (zero pickle deserialization / CWE-502).

All identifiers are validated with a strict allowlist regex and every resolved
filesystem path is checked to stay within the configured datastore root.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from typing import Any, Dict, List, Optional

from .packaging import PackagingSecurityError, safe_join

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")


class StorageSecurityError(ValueError):
    """Raised on invalid storage identifiers, unsafe paths, or non-JSON payloads."""


def validate_identifier(value: str, label: str = "identifier") -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise StorageSecurityError(f"Invalid {label}: {value!r}")
    if ".." in value:
        raise StorageSecurityError(f"Traversal sequence rejected in {label}: {value!r}")
    return value


def _atomic_write_text(path: str, text: str) -> None:
    parent = os.path.dirname(path)
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=parent, prefix=".tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


class RunStore:
    """Scoped, pure-JSON artifact & telemetry store."""

    def __init__(self, root_dir: str = ".pulseflow_runs") -> None:
        self.root_dir = os.path.realpath(root_dir)
        os.makedirs(self.root_dir, exist_ok=True)

    def _run_dir(self, flow_id: str, run_id: str) -> str:
        f_id = validate_identifier(flow_id, "flow_id")
        r_id = validate_identifier(run_id, "run_id")
        try:
            return safe_join(self.root_dir, f_id, r_id)
        except PackagingSecurityError as exc:
            raise StorageSecurityError(str(exc)) from exc

    def save_run(self, flow_id: str, run_id: str, payload: Dict[str, Any]) -> str:
        run_dir = self._run_dir(flow_id, run_id)
        target = safe_join(run_dir, "run.json")
        try:
            encoded = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise StorageSecurityError(f"Artifact payload must be strict JSON: {exc}") from exc
        _atomic_write_text(target, encoded + "\n")
        return target

    def save_card(self, flow_id: str, run_id: str, card_name: str, html_text: str) -> str:
        run_dir = self._run_dir(flow_id, run_id)
        c_name = validate_identifier(card_name, "card_name")
        target = safe_join(run_dir, "cards", f"{c_name}.html")
        _atomic_write_text(target, html_text)
        return target

    def load_run(self, flow_id: str, run_id: str) -> Optional[Dict[str, Any]]:
        run_dir = self._run_dir(flow_id, run_id)
        target = safe_join(run_dir, "run.json")
        if not os.path.isfile(target):
            return None
        with open(target, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise StorageSecurityError("Corrupt run record: expected JSON object")
        return data

    def load_card(self, flow_id: str, run_id: str, card_name: str) -> Optional[str]:
        run_dir = self._run_dir(flow_id, run_id)
        c_name = validate_identifier(card_name, "card_name")
        target = safe_join(run_dir, "cards", f"{c_name}.html")
        if not os.path.isfile(target):
            return None
        with open(target, "r", encoding="utf-8") as fh:
            return fh.read()

    def list_runs(self, flow_id: Optional[str] = None) -> List[Dict[str, Any]]:
        flows: List[str] = []
        if flow_id is not None:
            flows = [validate_identifier(flow_id, "flow_id")]
        else:
            if not os.path.isdir(self.root_dir):
                return []
            flows = sorted(
                d
                for d in os.listdir(self.root_dir)
                if _ID_RE.fullmatch(d)
                and os.path.isdir(os.path.join(self.root_dir, d))
            )

        results: List[Dict[str, Any]] = []
        for f_id in flows:
            f_dir = safe_join(self.root_dir, f_id)
            if not os.path.isdir(f_dir):
                continue
            for r_id in sorted(os.listdir(f_dir), reverse=True):
                if not _ID_RE.fullmatch(r_id):
                    continue
                record = self.load_run(f_id, r_id)
                if record is not None:
                    results.append(record)
        return results
