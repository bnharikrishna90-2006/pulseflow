"""Security regression tests verifying all 7 hardened PulseFlow invariants."""

from __future__ import annotations

import io
import json
import os
import tarfile
import tempfile
import unittest

from pulseflow import (
    ConfigLookupError,
    ConfigValue,
    PackagingSecurityError,
    SecretsSpec,
    ShellValidationError,
    StorageSecurityError,
    format_export_line,
    generate_token,
    render_card_html,
    render_safe_markdown,
    resolve_path,
    safe_extract_tar,
    safe_filename_from_url_key,
    safe_join,
    sanitize_url,
    verify_token,
)
from pulseflow.audit import run_security_audit
from pulseflow.decorators import DecoratorSpecError, deserialize_spec
from pulseflow.server import make_handler
from pulseflow.storage import RunStore, validate_identifier


class TestSecurityInvariants(unittest.TestCase):
    def test_tar_rejects_traversal_and_sibling_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            dest = os.path.join(root, "foo")
            os.makedirs(dest, exist_ok=True)
            for member_name in ("../foobar/escape.txt", "../outside.txt", "/etc/shadow", "a\\b"):
                buf = io.BytesIO()
                with tarfile.open(fileobj=buf, mode="w") as tf:
                    info = tarfile.TarInfo(member_name)
                    payload = b"data"
                    info.size = len(payload)
                    tf.addfile(info, io.BytesIO(payload))
                buf.seek(0)
                with tarfile.open(fileobj=buf, mode="r") as tf:
                    with self.assertRaises(PackagingSecurityError):
                        safe_extract_tar(tf, dest)
            self.assertFalse(os.path.exists(os.path.join(root, "foobar")))

    def test_tar_rejects_symlinks_and_hardlinks(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as tf:
                sym = tarfile.TarInfo("link")
                sym.type = tarfile.SYMTYPE
                sym.linkname = "/tmp"
                tf.addfile(sym)
            buf.seek(0)
            with tarfile.open(fileobj=buf, mode="r") as tf:
                with self.assertRaises(PackagingSecurityError):
                    safe_extract_tar(tf, root)

            buf2 = io.BytesIO()
            with tarfile.open(fileobj=buf2, mode="w") as tf:
                lnk = tarfile.TarInfo("hard")
                lnk.type = tarfile.LNKTYPE
                lnk.linkname = "other"
                tf.addfile(lnk)
            buf2.seek(0)
            with tarfile.open(fileobj=buf2, mode="r") as tf:
                with self.assertRaises(PackagingSecurityError):
                    safe_extract_tar(tf, root)

    def test_tar_allows_safe_regular_files(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as tf:
                info = tarfile.TarInfo("pkg/config.json")
                data = b'{"ok":true}'
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
            buf.seek(0)
            with tarfile.open(fileobj=buf, mode="r") as tf:
                extracted = safe_extract_tar(tf, root)
            self.assertEqual(extracted, ["pkg/config.json"])
            self.assertTrue(os.path.isfile(os.path.join(root, "pkg", "config.json")))

    def test_url_encoded_filename_validation(self) -> None:
        self.assertEqual(
            safe_filename_from_url_key(
                "files.example.org/pkgs/torch-2.10%2Bcu130-cp312-linux_x86_64.whl",
                allowed_suffixes=(".whl",),
            ),
            "torch-2.10+cu130-cp312-linux_x86_64.whl",
        )
        for bad_key in (
            "files.example.org/pkgs/..%2F..%2Ffile.whl",
            "files.example.org/pkgs/%252Ftmp%252Ffile.whl",
            "files.example.org/pkgs/a%5Cb.whl",
            "files.example.org/pkgs/bad\x00.whl",
            "files.example.org/pkgs/..",
        ):
            with self.assertRaises(PackagingSecurityError):
                safe_filename_from_url_key(bad_key)

    def test_safe_join_blocks_escape(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            self.assertTrue(safe_join(root, "flow", "run.json").startswith(os.path.realpath(root)))
            for bad in ("..", "/etc/passwd", "a\\b", "x\x00y"):
                with self.assertRaises(PackagingSecurityError):
                    safe_join(root, bad)

    def test_strict_boolean_decorator_roundtrip(self) -> None:
        spec = SecretsSpec(sources=("vault/app",), allow_override=False)
        raw = spec.to_spec()
        self.assertIn('"allow_override":false', raw)
        parsed = SecretsSpec.from_spec(raw)
        self.assertIs(parsed.allow_override, False)

        # Reject non-bool string coercion (fail closed)
        bad_spec = json.dumps({"name": "secrets", "attrs": {"sources": ["a"], "allow_override": "False"}})
        with self.assertRaises(DecoratorSpecError):
            SecretsSpec.from_spec(bad_spec)

        with self.assertRaises(DecoratorSpecError):
            deserialize_spec("not-json")

    def test_config_lookup_never_evals_and_blocks_dunders(self) -> None:
        cfg = ConfigValue({"db": {"prod": {"host": "db.internal"}}, "selector": "prod"})
        sel = cfg.get("selector")
        self.assertEqual(resolve_path(cfg, ["db", sel, "host"]), "db.internal")

        # Expression-like string is treated as a literal missing key, never evaluated
        with self.assertRaises(ConfigLookupError):
            resolve_path(cfg, ["db", "x if 1 else y", "host"])
        with self.assertRaises(ConfigLookupError):
            cfg["__class__"]
        with self.assertRaises(ConfigLookupError):
            cfg.get("db.__init__")

    def test_csprng_tokens_and_constant_time_verify(self) -> None:
        t1 = generate_token("prod")
        t2 = generate_token("prod")
        self.assertNotEqual(t1, t2)
        self.assertGreaterEqual(len(t1), 40)
        self.assertTrue(verify_token(t1, t1))
        self.assertFalse(verify_token(t1, t2))
        self.assertFalse(verify_token("", ""))

    def test_shell_export_quoting_and_blocklist(self) -> None:
        line = format_export_line("MODEL_NAME", "demo $(not-executed) 'q'")
        self.assertTrue(line.startswith("export MODEL_NAME='"))
        for bad_var in ("LD_PRELOAD", "PYTHONPATH", "PATH", "METAFLOW_HOME", "BAD-NAME"):
            with self.assertRaises(ShellValidationError):
                format_export_line(bad_var, "value")

    def test_markdown_xss_and_url_sanitization(self) -> None:
        md = render_safe_markdown('<script>x</script> <img src=x onerror=y> [link](javascript:void(0))')
        self.assertNotIn("<script>", md)
        self.assertNotIn("<img", md)
        self.assertNotIn("javascript:", md)
        self.assertEqual(sanitize_url("javascript:alert(1)"), "#")
        self.assertEqual(sanitize_url("data:text/html,hi"), "#")
        self.assertEqual(sanitize_url("https://example.org/docs"), "https://example.org/docs")

        html_doc = render_card_html("<b>Title</b>", "ok", {"a": 1})
        self.assertIn("Content-Security-Policy", html_doc)
        self.assertNotIn("<b>Title</b>", html_doc)

    def test_storage_identifier_and_server_scoping(self) -> None:
        with self.assertRaises(StorageSecurityError):
            validate_identifier("../other")

        def _invoke(handler_cls, method: str, target_path: str, body: bytes = b""):
            captured = {"status": None, "headers": {}, "body": b""}

            class _FakeSocket:
                def makefile(self, mode, *args, **kwargs):
                    return io.BytesIO(raw_req) if "r" in mode else wbuf

            wbuf = io.BytesIO()
            raw_req = (
                f"{method} {target_path} HTTP/1.1\r\n"
                f"Host: 127.0.0.1\r\n"
                f"Content-Length: {len(body)}\r\n"
                f"\r\n"
            ).encode("utf-8") + body

            handler = object.__new__(handler_cls)
            handler.rfile = io.BytesIO(body)
            handler.wfile = wbuf
            handler.path = target_path
            handler.command = method
            handler.headers = {"Content-Length": str(len(body))}
            handler.send_response = lambda code, msg=None: captured.__setitem__("status", code)
            handler.send_header = lambda k, v: captured["headers"].__setitem__(k, v)
            handler.end_headers = lambda: None
            if method == "GET":
                handler.do_GET()
            else:
                handler.do_POST()
            captured["body"] = wbuf.getvalue()
            return captured

        with tempfile.TemporaryDirectory() as tmp:
            store = RunStore(tmp)
            store.save_run("flow_a", "run_1", {"flow_id": "flow_a", "run_id": "run_1"})
            store.save_run("flow_b", "run_2", {"flow_id": "flow_b", "run_id": "run_2"})
            web_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web"
            )
            handler_cls = make_handler(
                web_dir=web_dir,
                store=store,
                allowed_flow_id="flow_a",
            )

            ok = _invoke(handler_cls, "GET", "/api/runs/flow_a/run_1")
            self.assertEqual(ok["status"], 200)
            self.assertIn("Content-Security-Policy", ok["headers"])
            self.assertEqual(ok["headers"].get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(ok["headers"].get("X-Frame-Options"), "DENY")
            self.assertEqual(json.loads(ok["body"].decode("utf-8"))["flow_id"], "flow_a")

            denied = _invoke(handler_cls, "GET", "/api/runs/flow_b/run_2")
            self.assertEqual(denied["status"], 403)

            trav = _invoke(handler_cls, "GET", "/../../etc/passwd")
            self.assertEqual(trav["status"], 400)

            bad_post = _invoke(
                handler_cls,
                "POST",
                "/api/run",
                body=json.dumps({"template_id": "flow_b"}).encode("utf-8"),
            )
            self.assertEqual(bad_post["status"], 403)

            manifest = _invoke(handler_cls, "GET", "/manifest.webmanifest")
            self.assertEqual(manifest["status"], 200)
            self.assertIn("application/manifest+json", manifest["headers"].get("Content-Type", ""))
            self.assertIn("worker-src 'self'", manifest["headers"].get("Content-Security-Policy", ""))
            manifest_json = json.loads(manifest["body"].decode("utf-8"))
            self.assertEqual(manifest_json["display"], "standalone")
            self.assertGreaterEqual(len(manifest_json["icons"]), 3)

            sw = _invoke(handler_cls, "GET", "/sw.js")
            self.assertEqual(sw["status"], 200)
            self.assertIn("manifest-src 'self'", sw["headers"].get("Content-Security-Policy", ""))

            for icon_path in (
                "/icons/icon.svg",
                "/icons/icon-192.png",
                "/icons/icon-512.png",
                "/icons/icon-maskable-512.png",
                "/icons/apple-touch-icon.png",
            ):
                icon_resp = _invoke(handler_cls, "GET", icon_path)
                self.assertEqual(icon_resp["status"], 200)
                self.assertGreater(len(icon_resp["body"]), 100)

    def test_builtin_security_audit_passes(self) -> None:
        report = run_security_audit()
        self.assertEqual(report["overall"], "passed")
        self.assertEqual(report["passed_count"], 7)


if __name__ == "__main__":
    unittest.main()
