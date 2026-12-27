"""Loopback-bound, flow/run-scoped HTTP API & static Studio UI server.

Security defaults:
- Binds strictly to `127.0.0.1` unless explicitly overridden.
- Enforces flow/run scoping via strict ID validation (never cross-flow path access).
- Uses canonical `realpath` + `commonpath` checks for static files.
- Sets CSP, X-Content-Type-Options, X-Frame-Options, and Referrer-Policy headers.
- Limits JSON POST body sizes and runs only registered template IDs.
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from typing import Any, Callable, Dict, Optional
from urllib.parse import urlparse

from .audit import run_security_audit
from .packaging import PackagingSecurityError, safe_join
from .storage import RunStore, StorageSecurityError, validate_identifier

_MAX_BODY_BYTES = 64 * 1024
_CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "worker-src 'self'; "
    "manifest-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "frame-ancestors 'none'"
)


def _get_registry() -> Dict[str, Callable[[], Any]]:
    from templates import TEMPLATE_REGISTRY

    return TEMPLATE_REGISTRY


def make_handler(
    *,
    web_dir: str,
    store: RunStore,
    allowed_flow_id: Optional[str] = None,
):
    abs_web = os.path.realpath(web_dir)

    class PulseFlowHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_security_headers(self) -> None:
            self.send_header("Content-Security-Policy", _CSP_HEADER)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")

        def _send_json(self, payload: Any, status: int = 200) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self._send_security_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, data: bytes, content_type: str, status: int = 200) -> None:
            self.send_response(status)
            self._send_security_headers()
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _check_scope(self, flow_id: str) -> bool:
            if allowed_flow_id is not None and flow_id != allowed_flow_id:
                self._send_json(
                    {"error": f"Forbidden: server scoped to flow '{allowed_flow_id}'"},
                    status=403,
                )
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path

            if path == "/api/health":
                self._send_json({"status": "ok", "service": "pulseflow"})
                return

            if path == "/api/audit":
                self._send_json(run_security_audit())
                return

            if path == "/api/templates":
                registry = _get_registry()
                items = []
                for key, factory in sorted(registry.items()):
                    if allowed_flow_id is not None and key != allowed_flow_id:
                        continue
                    items.append(factory().describe_dag())
                self._send_json({"templates": items})
                return

            if path == "/api/runs":
                self._send_json({"runs": store.list_runs(flow_id=allowed_flow_id)})
                return

            if path.startswith("/api/runs/"):
                parts = [p for p in path.split("/") if p]
                if len(parts) != 4:
                    self._send_json({"error": "Invalid run path"}, status=400)
                    return
                _, _, raw_flow, raw_run = parts
                try:
                    flow_id = validate_identifier(raw_flow, "flow_id")
                    run_id = validate_identifier(raw_run, "run_id")
                except StorageSecurityError as exc:
                    self._send_json({"error": str(exc)}, status=400)
                    return
                if not self._check_scope(flow_id):
                    return
                try:
                    record = store.load_run(flow_id, run_id)
                except StorageSecurityError as exc:
                    self._send_json({"error": str(exc)}, status=400)
                    return
                if record is None:
                    self._send_json({"error": "Run not found"}, status=404)
                    return
                self._send_json(record)
                return

            if path.startswith("/api/cards/"):
                parts = [p for p in path.split("/") if p]
                if len(parts) != 5:
                    self._send_json({"error": "Invalid card path"}, status=400)
                    return
                _, _, raw_flow, raw_run, raw_card = parts
                try:
                    flow_id = validate_identifier(raw_flow, "flow_id")
                    run_id = validate_identifier(raw_run, "run_id")
                    card_name = validate_identifier(raw_card, "card_name")
                except StorageSecurityError as exc:
                    self._send_json({"error": str(exc)}, status=400)
                    return
                if not self._check_scope(flow_id):
                    return
                html_doc = store.load_card(flow_id, run_id, card_name)
                if html_doc is None:
                    self._send_json({"error": "Card not found"}, status=404)
                    return
                self._send_bytes(
                    html_doc.encode("utf-8"),
                    "text/html; charset=utf-8",
                )
                return

            # Serve static Studio UI safely
            rel = "index.html" if path == "/" else path.lstrip("/")
            if not rel:
                rel = "index.html"
            parts = [p for p in rel.split("/") if p]
            try:
                target = safe_join(abs_web, *parts)
            except PackagingSecurityError:
                self._send_json({"error": "Invalid path"}, status=400)
                return
            if not os.path.isfile(target):
                self._send_json({"error": "Not found"}, status=404)
                return
            if target.endswith(".webmanifest"):
                content_type = "application/manifest+json; charset=utf-8"
            else:
                mime, _ = mimetypes.guess_type(target)
                content_type = mime or "application/octet-stream"
                if content_type.startswith("text/") or content_type == "application/javascript":
                    content_type += "; charset=utf-8"
            with open(target, "rb") as fh:
                self._send_bytes(fh.read(), content_type)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path != "/api/run":
                self._send_json({"error": "Not found"}, status=404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json({"error": "Invalid Content-Length"}, status=400)
                return
            if length < 0 or length > _MAX_BODY_BYTES:
                self._send_json({"error": "Payload too large"}, status=413)
                return
            raw_body = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            if not isinstance(body, dict):
                self._send_json({"error": "Expected JSON object"}, status=400)
                return
            template_id = body.get("template_id")
            if not isinstance(template_id, str):
                self._send_json({"error": "Missing string 'template_id'"}, status=400)
                return
            try:
                validate_identifier(template_id, "template_id")
            except StorageSecurityError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            if not self._check_scope(template_id):
                return
            registry = _get_registry()
            factory = registry.get(template_id)
            if factory is None:
                self._send_json({"error": f"Unknown template '{template_id}'"}, status=404)
                return
            override = body.get("config")
            if override is not None and not isinstance(override, dict):
                self._send_json({"error": "'config' must be a JSON object"}, status=400)
                return
            result = factory().run(store=store, config_override=override)
            self._send_json(result.to_dict(), status=201)

    return PulseFlowHandler


def create_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8420,
    web_dir: Optional[str] = None,
    store_dir: str = ".pulseflow_runs",
    allowed_flow_id: Optional[str] = None,
) -> ThreadingHTTPServer:
    if web_dir is None:
        web_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web"
        )
    store = RunStore(store_dir)
    if allowed_flow_id is not None:
        validate_identifier(allowed_flow_id, "allowed_flow_id")
    handler = make_handler(
        web_dir=web_dir,
        store=store,
        allowed_flow_id=allowed_flow_id,
    )
    return ThreadingHTTPServer((host, port), handler)
