# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `1.x` | Yes |

## Reporting a Vulnerability

Please **do not** open public issues containing functional exploit code.
Report suspected vulnerabilities privately via GitHub Private Vulnerability Reporting on this repository (Security → Advisories → Report a vulnerability).

Include:
1. Affected file/line and version/commit hash.
2. Root-cause description and security impact.
3. Suggested remediation (if available).

## Built-In Self-Audit

Run the non-destructive security invariant check locally at any time:

```bash
python3 -m pulseflow audit
```
