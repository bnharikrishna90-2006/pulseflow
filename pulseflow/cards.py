"""XSS-safe Markdown & standalone HTML card renderer (CWE-79).

All raw HTML is escaped by default, link schemes are restricted to safe protocols,
and every rendered card carries a strict Content-Security-Policy meta tag.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any, Dict, List
from urllib.parse import urlparse

_ALLOWED_SCHEMES = frozenset({"https", "http", "mailto"})
_LINK_RE = re.compile(r"\[([^\[\]]+)\]\(([^()\s]*(?:\([^()]*\)[^()\s]*)*)\)")
_CODE_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*")


def sanitize_url(raw_url: str) -> str:
    """Allow only safe HTTP/HTTPS/mailto URLs or relative paths; neutralize all others."""
    if not isinstance(raw_url, str):
        return "#"
    stripped = raw_url.strip()
    if not stripped:
        return "#"
    if stripped.startswith(("/", "./", "../", "#")):
        return html.escape(stripped, quote=True)
    parsed = urlparse(stripped)
    if parsed.scheme.lower() in _ALLOWED_SCHEMES:
        return html.escape(stripped, quote=True)
    return "#"


def render_safe_markdown(text: str) -> str:
    """Convert a minimal safe subset of Markdown to HTML with full XSS escaping.

    Any raw HTML tags such as `<script>`, `<svg>`, `<iframe>`, or event attributes
    are unconditionally HTML-escaped before inline formatting is applied.
    """
    if text is None:
        return ""
    lines = str(text).splitlines()
    rendered_lines: List[str] = []

    for raw_line in lines:
        escaped = html.escape(raw_line, quote=True)
        if escaped.startswith("### "):
            rendered_lines.append(f"<h3>{_format_inline(escaped[4:])}</h3>")
        elif escaped.startswith("## "):
            rendered_lines.append(f"<h2>{_format_inline(escaped[3:])}</h2>")
        elif escaped.startswith("# "):
            rendered_lines.append(f"<h1>{_format_inline(escaped[2:])}</h1>")
        elif escaped.startswith("- "):
            rendered_lines.append(f"<li>{_format_inline(escaped[2:])}</li>")
        elif not escaped.strip():
            rendered_lines.append("")
        else:
            rendered_lines.append(f"<p>{_format_inline(escaped)}</p>")

    return "\n".join(rendered_lines)


def _format_inline(escaped_text: str) -> str:
    def _replace_link(match: re.Match) -> str:
        label = match.group(1)
        # Unescape only to parse URL scheme cleanly, then re-escape via sanitize_url
        href = sanitize_url(html.unescape(match.group(2)))
        return f'<a href="{href}" rel="noopener noreferrer">{label}</a>'

    out = _CODE_RE.sub(lambda m: f"<code>{m.group(1)}</code>", escaped_text)
    out = _BOLD_RE.sub(lambda m: f"<strong>{m.group(1)}</strong>", out)
    out = _LINK_RE.sub(_replace_link, out)
    return out


def render_card_html(
    title: str,
    summary_markdown: str,
    metrics: Dict[str, Any],
) -> str:
    """Render a self-contained, CSP-locked HTML telemetry card."""
    safe_title = html.escape(str(title), quote=True)
    body_html = render_safe_markdown(summary_markdown)
    safe_metrics = html.escape(json.dumps(metrics, indent=2, sort_keys=True), quote=True)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n'
        '<meta charset="utf-8" />\n'
        '<meta http-equiv="Content-Security-Policy" '
        "content=\"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'\" />\n"
        f"<title>{safe_title}</title>\n"
        "<style>"
        "body{font-family:system-ui,sans-serif;background:#09090d;color:#f3f4f6;margin:0;padding:24px;line-height:1.5}"
        ".card{max-width:760px;margin:auto;background:#11121a;border:1px solid #26283a;border-radius:16px;padding:24px}"
        "h1,h2,h3{margin:0 0 10px;color:#fff}a{color:#ff5b6b}code,pre{background:#0b0c12;border:1px solid #26283a;border-radius:8px}"
        "code{padding:2px 6px}pre{padding:14px;overflow:auto;color:#7dd3fc}"
        "</style>\n</head>\n<body>\n"
        '<main class="card">\n'
        f"<h1>{safe_title}</h1>\n"
        f"{body_html}\n"
        "<h2>Metrics</h2>\n"
        f"<pre>{safe_metrics}</pre>\n"
        "</main>\n</body>\n</html>\n"
    )
