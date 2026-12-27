"""Cryptographically secure deployment token generation and verification.

Replaces deterministic checksum-seeded PRNG tokens (CWE-330) with OS CSPRNG
entropy and constant-time comparison.
"""

from __future__ import annotations

import hmac
import re
import secrets

_TOKEN_PREFIX_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")


def generate_token(prefix: str = "prod", nbytes: int = 32) -> str:
    """Generate a high-entropy deployment token safe for URLs and headers.

    Args:
        prefix: Namespace prefix (alphanumeric, dot, underscore, hyphen).
        nbytes: Random entropy bytes (minimum 16, default 32 -> 256 bits).
    """
    if not _TOKEN_PREFIX_RE.match(prefix):
        raise ValueError(
            "Token prefix must match ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$"
        )
    if nbytes < 16:
        raise ValueError("Token entropy must be at least 16 bytes (128 bits)")
    return f"{prefix}-{secrets.token_urlsafe(nbytes)}"


def verify_token(provided: str, expected: str) -> bool:
    """Compare two tokens in constant time to prevent timing side-channels."""
    if not isinstance(provided, str) or not isinstance(expected, str):
        return False
    if not provided or not expected:
        return False
    return hmac.compare_digest(
        provided.encode("utf-8"),
        expected.encode("utf-8"),
    )
