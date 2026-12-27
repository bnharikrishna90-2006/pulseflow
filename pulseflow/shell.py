"""Safe shell quoting and environment variable validation.

Prevents unquoted `export $VAR` word-splitting/env-injection and shell
command injection (CWE-78 / CWE-20).
"""

from __future__ import annotations

import json
import re
import shlex
from typing import Any, Dict, List

_ENV_VAR_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_DISALLOWED_PREFIXES = (
    "METAFLOW_",
    "PULSEFLOW_",
    "LD_",
    "DYLD_",
    "PYTHON",
    "BASH_",
)
_DISALLOWED_EXACT = frozenset(
    {
        "PATH",
        "IFS",
        "ENV",
        "SHELL",
        "HOME",
        "USER",
        "TMPDIR",
        "CLASSPATH",
        "NODE_OPTIONS",
    }
)


class ShellValidationError(ValueError):
    """Raised when an environment variable name or command value is unsafe."""


def validate_env_var_name(name: str, *, allow_internal: bool = False) -> str:
    """Validate that `name` is a strict POSIX identifier and not security-sensitive."""
    if not isinstance(name, str) or not _ENV_VAR_NAME_RE.fullmatch(name):
        raise ShellValidationError(f"Invalid environment variable name: {name!r}")
    if not allow_internal:
        if name in _DISALLOWED_EXACT or name.startswith(_DISALLOWED_PREFIXES):
            raise ShellValidationError(
                f"Disallowed security-sensitive environment variable: {name!r}"
            )
    return name


def quote_export_value(value: Any) -> str:
    """Render any JSON-serializable value as a single safely quoted shell word."""
    if isinstance(value, str):
        raw = value
    elif isinstance(value, bool):
        raw = "true" if value else "false"
    elif value is None:
        raw = ""
    else:
        raw = json.dumps(value, separators=(",", ":"), ensure_ascii=True)
    if "\x00" in raw:
        raise ShellValidationError("Environment variable value contains a null byte")
    return shlex.quote(raw)


def format_export_line(
    name: str, value: Any, *, allow_internal: bool = False
) -> str:
    """Format a safe POSIX `export NAME='value'` line."""
    valid_name = validate_env_var_name(name, allow_internal=allow_internal)
    quoted_val = quote_export_value(value)
    return f"export {valid_name}={quoted_val}"


def build_export_script(
    env_map: Dict[str, Any], *, allow_internal: bool = False
) -> str:
    """Render a deterministic, safely quoted shell script exporting `env_map`."""
    lines: List[str] = ["#!/usr/bin/env sh", "set -eu"]
    for key in sorted(env_map.keys()):
        lines.append(
            format_export_line(key, env_map[key], allow_internal=allow_internal)
        )
    return "\n".join(lines) + "\n"


def validate_no_shell_exec_args(args: List[str]) -> List[str]:
    """Validate an argv list intended for subprocess.run(..., shell=False)."""
    if not isinstance(args, list) or not args:
        raise ShellValidationError("Command argv must be a non-empty list of strings")
    for idx, item in enumerate(args):
        if not isinstance(item, str) or "\x00" in item:
            raise ShellValidationError(f"Invalid argv element at index {idx}")
    return args
