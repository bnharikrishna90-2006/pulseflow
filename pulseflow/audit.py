"""Built-in defensive self-audit verifying PulseFlow's 7 security invariants."""

from __future__ import annotations

import io
import tarfile
import tempfile
from typing import Any, Dict, List

from .cards import render_safe_markdown, sanitize_url
from .config import ConfigLookupError, ConfigValue
from .decorators import SecretsSpec
from .packaging import PackagingSecurityError, safe_extract_tar, safe_filename_from_url_key
from .shell import ShellValidationError, format_export_line
from .storage import StorageSecurityError, validate_identifier
from .tokens import generate_token, verify_token


def run_security_audit() -> Dict[str, Any]:
    """Run non-destructive self-checks verifying every hardened control is active."""
    checks: List[Dict[str, Any]] = []

    # 1. Tar Slip & sibling-prefix containment
    tar_ok = False
    with tempfile.TemporaryDirectory() as root:
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tf:
            info = tarfile.TarInfo("../sibling/check.txt")
            data = b"ok"
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        buf.seek(0)
        with tarfile.open(fileobj=buf, mode="r") as tf:
            try:
                safe_extract_tar(tf, root)
            except PackagingSecurityError:
                tar_ok = True
    checks.append(
        {
            "id": "tar_containment",
            "cwe": "CWE-22",
            "control": "safe_extract_tar + tarfile.data_filter + realpath/commonpath",
            "passed": tar_ok,
        }
    )

    # 2. Encoded path-separator rejection before basename
    url_ok = False
    try:
        safe_filename_from_url_key("index.example/pkgs/..%2F..%2Ffile.whl")
    except PackagingSecurityError:
        url_ok = True
    checks.append(
        {
            "id": "url_encoded_filename",
            "cwe": "CWE-22",
            "control": "Iterative unquote() before validation + allowlist regex",
            "passed": url_ok,
        }
    )

    # 3. Strict boolean decorator serialization
    spec = SecretsSpec(sources=("vault/demo",), allow_override=False)
    rt = SecretsSpec.from_spec(spec.to_spec())
    bool_ok = rt.allow_override is False
    checks.append(
        {
            "id": "strict_bool_decorator",
            "cwe": "CWE-843",
            "control": "JSON-typed DecoratorSpec preserves bool False (never 'False')",
            "passed": bool_ok,
        }
    )

    # 4. Zero-eval config lookup
    cfg = ConfigValue({"env": {"prod": {"region": "us-east-1"}}})
    no_eval_ok = cfg.get("env.prod.region") == "us-east-1"
    dunder_blocked = False
    try:
        cfg.get("__class__.mro")
    except ConfigLookupError:
        dunder_blocked = True
    no_eval_ok = no_eval_ok and dunder_blocked
    try:
        cfg["__class__"]
        no_eval_ok = False
    except ConfigLookupError:
        pass
    checks.append(
        {
            "id": "no_eval_config",
            "cwe": "CWE-94",
            "control": "Structured ConfigValue lookup with dunder-key blocklist (no eval)",
            "passed": no_eval_ok,
        }
    )

    # 5. CSPRNG deployment tokens
    t1 = generate_token("audit")
    t2 = generate_token("audit")
    tok_ok = t1 != t2 and verify_token(t1, t1) and not verify_token(t1, t2)
    checks.append(
        {
            "id": "csprng_tokens",
            "cwe": "CWE-330",
            "control": "secrets.token_urlsafe(32) + hmac.compare_digest",
            "passed": tok_ok,
        }
    )

    # 6. Shell export quoting & env allowlist
    line = format_export_line("MODEL_TAG", "v1 $(literal)")
    shell_ok = "'" in line
    try:
        format_export_line("LD_PRELOAD", "libx.so")
        shell_ok = False
    except ShellValidationError:
        pass
    checks.append(
        {
            "id": "safe_shell_exports",
            "cwe": "CWE-78",
            "control": "shlex.quote + POSIX identifier & sensitive-prefix blocklist",
            "passed": shell_ok,
        }
    )

    # 7. XSS-safe card markdown + URL sanitizer + scoped identifiers
    md = render_safe_markdown("<img src=x onerror=alert(1)> [bad](javascript:alert(1))")
    xss_ok = "<img" not in md and "javascript:" not in md and sanitize_url("javascript:x") == "#"
    try:
        validate_identifier("../escape")
        xss_ok = False
    except StorageSecurityError:
        pass
    checks.append(
        {
            "id": "xss_and_scoping",
            "cwe": "CWE-79 / CWE-284",
            "control": "html.escape Markdown + scheme allowlist + CSP + strict ID regex",
            "passed": xss_ok,
        }
    )

    all_passed = all(c["passed"] for c in checks)
    return {
        "overall": "passed" if all_passed else "failed",
        "passed_count": sum(1 for c in checks if c["passed"]),
        "total_count": len(checks),
        "checks": checks,
    }
