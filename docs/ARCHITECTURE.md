# PulseFlow Architecture & Threat Model

```mermaid
flowchart TB
    subgraph Threats["Threats Mitigated by Default"]
        T1["CWE-22: Tar Slip / Sibling Prefix"]
        T2["CWE-22: %2F Double-Encoded Filenames"]
        T3["CWE-94: eval() Config Injection"]
        T4["CWE-843: Bool -> 'False' Truthy Bug"]
        T5["CWE-330: Predictable Deploy Tokens"]
        T6["CWE-78: Unquoted Shell Export Injection"]
        T7["CWE-79 / 284: Card XSS & Unscoped Viewer"]
    end

    subgraph Modules["PulseFlow Core Modules"]
        M1["pulseflow/packaging.py"]
        M2["pulseflow/config.py"]
        M3["pulseflow/decorators.py"]
        M4["pulseflow/tokens.py"]
        M5["pulseflow/shell.py"]
        M6["pulseflow/cards.py"]
        M7["pulseflow/server.py"]
        M8["pulseflow/storage.py"]
    end

    T1 --> M1
    T2 --> M1
    T3 --> M2
    T4 --> M3
    T5 --> M4
    T6 --> M5
    T7 --> M6
    T7 --> M7
    M8 -->|"JSON only, zero pickle"| M7
```

## Design Principles

1. **Zero Implicit Execution:** No `eval()`, no `exec()`, no `shell=True`, and no `pickle.loads()` anywhere in the core framework.
2. **Fail-Closed Typing:** Decorator attributes serialize through strict JSON, ensuring booleans stay booleans (`false` ≠ `"False"`).
3. **Canonical Path Containment:** Every filesystem path derived from an archive member, URL key, or API route passes through `os.path.realpath()` + `os.path.commonpath()`.
4. **Loopback-First Observability:** `pulseflow.server` binds to `127.0.0.1` by default, enforces optional `--scope-flow` isolation, and serves strict `Content-Security-Policy` headers.
5. **Zero-Build Frontend Supply Chain:** The Studio UI (`web/`) ships pure ES6+, CSS, and DOM-safe SVG rendering (`textContent`/`createElementNS`), eliminating transitive npm supply-chain exposure.
