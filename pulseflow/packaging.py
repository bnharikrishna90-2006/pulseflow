"""Safe archive extraction and URL-key filename validation (CWE-22).

Prevents:
- Tar Slip via `..` traversal and absolute paths
- Shared-prefix sibling escapes (`/tmp/foo` vs `/tmp/foobar`) by using
  `os.path.realpath` + `os.path.commonpath`
- Symlink / hardlink / device / FIFO archive escapes
- Double-encoded or URL-encoded `%2F` path traversal in package filenames
"""

from __future__ import annotations

import os
import re
import tarfile
from typing import Iterable, List, Optional
from urllib.parse import unquote

_MAX_UNQUOTE_ROUNDS = 5
_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,200}$")


class PackagingSecurityError(ValueError):
    """Raised when an archive member or package filename attempts path escape."""


def safe_join(base_dir: str, *parts: str) -> str:
    """Join path segments and verify the canonical result stays inside `base_dir`."""
    abs_base = os.path.realpath(base_dir)
    for part in parts:
        if not isinstance(part, str) or not part:
            raise PackagingSecurityError(f"Invalid path component: {part!r}")
        if "\x00" in part or "\\" in part:
            raise PackagingSecurityError(f"Unsafe character in path: {part!r}")
        if os.path.isabs(part):
            raise PackagingSecurityError(f"Absolute path component rejected: {part!r}")
        if part in (".", ".."):
            raise PackagingSecurityError(f"Traversal segment rejected: {part!r}")
    candidate = os.path.realpath(os.path.join(abs_base, *parts))
    try:
        common = os.path.commonpath([abs_base, candidate])
    except ValueError as exc:
        raise PackagingSecurityError("Path escapes base directory") from exc
    if common != abs_base:
        raise PackagingSecurityError(
            f"Resolved path escapes target directory: {parts!r}"
        )
    return candidate


def safe_filename_from_url_key(
    key: str, *, allowed_suffixes: Optional[tuple] = None
) -> str:
    """Extract and strictly validate a filename from a possibly URL-encoded key.

    URL-decodes iteratively *before* validating so `%2F`, `%252F`, `%5C`, `%2E%2E`,
    and null bytes cannot slip past `os.path.basename`.
    """
    if not isinstance(key, str) or not key:
        raise PackagingSecurityError("Package key must be a non-empty string")
    if "\x00" in key:
        raise PackagingSecurityError("Null byte rejected in package key")

    # Inspect the raw final segment before decoding so encoded path separators
    # (%2F, %5C, %252F) or encoded parent segments (..%2F) can never bypass basename.
    raw_tail = key.rsplit("/", 1)[-1]
    if not raw_tail:
        raise PackagingSecurityError(f"Empty package filename in key: {key!r}")

    decoded_tail = raw_tail
    for _ in range(_MAX_UNQUOTE_ROUNDS):
        nxt = unquote(decoded_tail)
        if nxt == decoded_tail:
            break
        decoded_tail = nxt
    else:
        raise PackagingSecurityError("Excessive URL encoding depth in package key")

    if "\x00" in decoded_tail or "/" in decoded_tail or "\\" in decoded_tail:
        raise PackagingSecurityError(
            f"Path separator or null byte found in decoded filename: {key!r}"
        )
    raw_segment = decoded_tail
    if raw_segment in ("", ".", ".."):
        raise PackagingSecurityError(f"Invalid package filename: {raw_segment!r}")
    if not _SAFE_FILENAME_RE.fullmatch(raw_segment):
        raise PackagingSecurityError(
            f"Package filename contains disallowed characters: {raw_segment!r}"
        )
    if allowed_suffixes and not raw_segment.endswith(allowed_suffixes):
        raise PackagingSecurityError(
            f"Package filename {raw_segment!r} does not end with {allowed_suffixes!r}"
        )
    return raw_segment


def safe_extract_tar(
    archive: tarfile.TarFile,
    dest_dir: str,
    members: Optional[Iterable[tarfile.TarInfo]] = None,
    *,
    allow_symlinks: bool = False,
    max_files: int = 10_000,
    max_total_bytes: int = 512 * 1024 * 1024,
) -> List[str]:
    """Extract only validated regular files and directories into `dest_dir`.

    Uses `tarfile.data_filter` when available, layered with explicit canonical
    path containment checks, link rejection, and zip-bomb/tar-bomb bounds.
    """
    abs_dest = os.path.realpath(dest_dir)
    os.makedirs(abs_dest, exist_ok=True)

    selected = list(members) if members is not None else archive.getmembers()
    if len(selected) > max_files:
        raise PackagingSecurityError(
            f"Archive exceeds max_files limit ({len(selected)} > {max_files})"
        )

    total_bytes = 0
    extracted_paths: List[str] = []

    for member in selected:
        name = member.name
        if not name or "\x00" in name or "\\" in name:
            raise PackagingSecurityError(f"Unsafe tar member name: {name!r}")
        if os.path.isabs(name) or name.startswith("/"):
            raise PackagingSecurityError(f"Absolute tar member rejected: {name!r}")

        parts = [p for p in name.split("/") if p]
        if any(p == ".." for p in parts):
            raise PackagingSecurityError(f"Traversal tar member rejected: {name!r}")

        # Reject special files and links by default
        if member.isdev() or member.ischr() or member.isblk() or member.isfifo():
            raise PackagingSecurityError(
                f"Device/FIFO tar member rejected: {name!r}"
            )
        if member.islnk():
            raise PackagingSecurityError(f"Hardlink tar member rejected: {name!r}")
        if member.issym() and not allow_symlinks:
            raise PackagingSecurityError(f"Symlink tar member rejected: {name!r}")

        if not parts:
            continue

        target = os.path.realpath(os.path.join(abs_dest, *parts))
        if os.path.commonpath([abs_dest, target]) != abs_dest:
            raise PackagingSecurityError(
                f"Tar member resolves outside destination: {name!r}"
            )

        if member.issym():
            if os.path.isabs(member.linkname):
                raise PackagingSecurityError(
                    f"Absolute symlink target rejected: {member.linkname!r}"
                )
            link_target = os.path.realpath(
                os.path.join(os.path.dirname(target), member.linkname)
            )
            if os.path.commonpath([abs_dest, link_target]) != abs_dest:
                raise PackagingSecurityError(
                    f"Symlink escapes destination: {name!r} -> {member.linkname!r}"
                )

        if member.isfile():
            total_bytes += max(member.size, 0)
            if total_bytes > max_total_bytes:
                raise PackagingSecurityError(
                    f"Archive exceeds max_total_bytes limit ({total_bytes} > {max_total_bytes})"
                )

    use_filter = hasattr(tarfile, "data_filter")
    for member in selected:
        if member.name in ("", ".", "./"):
            continue
        if use_filter:
            archive.extract(
                member,
                path=abs_dest,
                set_attrs=False,
                filter="data",
            )
        else:
            archive.extract(
                member,
                path=abs_dest,
                set_attrs=False,
            )
        extracted_paths.append(member.name)

    return extracted_paths
