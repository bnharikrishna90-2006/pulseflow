# PulseFlow

> **Open-Source, Security-Hardened AI, ML & RL Workflow Platform** — inspired by streaming-scale recommendation & orchestration engines, built from the ground up with zero-trust defaults, zero third-party runtime dependencies, and a cinema-grade interactive Studio UI.

[![CI](https://github.com/bnharikrishna90-2006/pulseflow/actions/workflows/ci.yml/badge.svg)](https://github.com/bnharikrishna90-2006/pulseflow/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-00c2ff.svg)](https://www.python.org/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-10b981.svg)](./LICENSE)
[![Zero Runtime Deps](https://img.shields.io/badge/runtime%20deps-0-a855f7.svg)](./pyproject.toml)

---

## Why PulseFlow?

Traditional ML workflow templates accumulate subtle security regressions over time — path traversal in archive extraction, `%2F` URL-encoded filename bypasses, `eval()` on dynamic config keys, Python `bool`-as-truthy-string decorator bugs, predictable PRNG deployment tokens, unquoted shell exports, and unsanitized Markdown card XSS.

**PulseFlow** is a clean, reusable, open-source starter platform that combines:

1. **Streaming-Scale Hybrid Blueprints** — runnable pure-Python templates covering **Classic ML**, **Generative AI (RAG + Guardrails)**, **Reinforcement Learning (MDP + Q-Learning)**, **Multimodal Artwork Ranking**, and a flagship **Hybrid RecSys (ML → AI → RL → Security → Canary)** pipeline.
2. **Hardened Orchestration Core** — 7 verified security invariants enforced by default and tested continuously in CI.
3. **Interactive Cinema-Dark Studio UI** — zero-build, CSP-locked web frontend (`web/`) featuring an animated SVG DAG visualizer, layered Zero-Trust architecture diagram, live hyperparameter telemetry studio, step inspector drawer, security shield matrix, and one-click DAG export.

---

## Innovative System Architecture Diagram

```mermaid
flowchart LR
    subgraph EDGE["1. Untrusted Edge & Inputs"]
        CLI["CLI / Params"]
        CFG["JSON Configs"]
        PKG["Tarballs & Wheels"]
    end

    subgraph GUARD["2. Zero-Trust Hardening Plane"]
        TAR["safe_extract_tar\n(data_filter + commonpath)"]
        URL["safe_filename_from_url_key\n(unquote before validate)"]
        NOEVAL["ConfigValue.select\n(Zero eval / no dunder)"]
        BOOL["Strict JSON Decorators\n(bool stays bool)"]
        TOK["CSPRNG Tokens\n(secrets + compare_digest)"]
        SH["Safe Shell Exports\n(shlex.quote + allowlist)"]
    end

    subgraph COMPUTE["3. Sandboxed AI / ML / RL Plane"]
        DATA["Feature Store\n& Ingestion"]
        ML["ML Candidate\nGeneration"]
        AI["GenAI RAG &\nSemantic Re-Rank"]
        RL["RL Slate Policy\n& Reward Clip"]
        CV["Multimodal\nArtwork Ranker"]
    end

    subgraph STORE["4. Atomic JSON Store"]
        JSON["run.json\n(No pickle)"]
        CARD["CSP-Locked\nHTML Cards"]
    end

    subgraph UI["5. PulseFlow Studio UI"]
        DAG["Animated SVG\nDAG Explorer"]
        TEL["Live ML/AI/RL\nTelemetry"]
        AUD["7-Point Self-Audit\nDashboard"]
    end

    EDGE --> GUARD
    GUARD --> DATA
    DATA --> ML --> AI --> RL --> STORE
    DATA --> CV --> STORE
    STORE --> UI
```

---

## Hybrid Streaming ML + AI + RL Lifecycle

```mermaid
sequenceDiagram
    participant U as Viewer Event / Config
    participant G as Security Firewall
    participant ML as ML Two-Stage Scorer
    participant AI as AI Embedding Re-Ranker
    participant RL as RL Slate Optimizer
    participant D as Canary Ring & Card Store

    U->>G: Trigger flow with typed JSON params
    G->>G: Validate IDs, strict bools, no-eval lookup
    G->>ML: Sanitized feature batch
    ML->>AI: Top-K candidate titles + ML priors
    AI->>RL: Semantic cosine affinity ranking
    RL->>RL: Clipped-reward epsilon-decay slate policy
    RL->>D: Safety gate (diversity + bounds check)
    D-->>U: Atomic JSON artifact + CSP-locked card + live UI telemetry
```

---

## Security Comparison: Legacy Pitfalls vs PulseFlow

| Vulnerability Class | CWE | Legacy Orchestrator Risk | PulseFlow Hardened Control |
| --- | --- | --- | --- |
| Tar Slip & Prefix Escape | CWE-22 | Unfiltered `extractall()` or `commonprefix()` bypass | `tarfile.data_filter` + `realpath`/`commonpath` + link/device block |
| URL-Encoded `%2F` Traversal | CWE-22 | `unquote()` called *after* `os.path.basename()` | Iterative `unquote()` *before* validation + strict filename regex |
| Bool Decorator Coercion | CWE-843 | `str(False)` -> `"False"` (truthy, bypasses `allow_override=False`) | Lossless JSON codec preserving `true`/`false` + fail-closed checks |
| Dynamic Config `eval()` | CWE-94 | Untrusted JSON key joined into `eval()` expression | Pure structured lookup via `ConfigValue.select()` (zero `eval()`) |
| Predictable Deploy Tokens | CWE-330 | `adler32`-seeded PRNG with 4-letter suffix | `secrets.token_urlsafe(32)` (256-bit) + `hmac.compare_digest()` |
| Unquoted Shell Exports | CWE-78 | Unquoted `export VAR=$val` allows env injection | `shlex.quote()` + strict POSIX name regex + sensitive prefix blocklist |
| Card XSS & Unscoped Viewer | CWE-79 / 284 | Raw HTML Markdown rendering; `0.0.0.0` unscoped server | `html.escape()` Markdown + URL allowlist + CSP + `127.0.0.1` scoped API |

---

## Install as App (PWA — Offline on All Devices)

**Live App URL:** https://bnharikrishna90-2006.github.io/pulseflow/

PulseFlow Studio ships as a full **Progressive Web App (PWA)** with manifest, app icons, mobile bottom navigation bar, offline-first service worker, local run history, and zero third-party runtime dependencies:

- **Android (Chrome / Edge):** Open the live link and tap **Install App** (or menu → *Install app*).
- **iPhone / iPad (Safari):** Open the live link → tap **Share** → **Add to Home Screen**.
- **macOS / Windows / Linux:** Open the live link in Chrome, Edge, or Safari → click **Install App** (or Safari: *File → Add to Dock*).

---

## Quickstart (Zero Dependencies!)

Requires **Python 3.9+**. No `pip install` or `npm install` needed to run!

```bash
# 1. Clone the repository
git clone https://github.com/bnharikrishna90-2006/pulseflow.git
cd pulseflow

# 2. List all built-in templates
python3 -m pulseflow list

# 3. Run the flagship Streaming Hybrid RecSys (ML + AI + RL)
python3 -m pulseflow run streaming_recsys_hybrid

# 4. Run the built-in 7-point security self-audit
python3 -m pulseflow audit

# 5. Generate a cryptographically secure deployment token
python3 -m pulseflow token --prefix prod

# 6. Launch the interactive Studio UI (loopback-only by default)
python3 -m pulseflow server --host 127.0.0.1 --port 8420
```

Open `http://127.0.0.1:8420` in your browser to explore:
- **Featured Blueprints Carousel** — switch between Hybrid, ML, AI/RAG, RL, and Multimodal templates.
- **Interactive Animated DAG & Zero-Trust Architecture Diagrams** — zoom, animate step-by-step runs, and click any node to inspect code and security flags.
- **Live Telemetry Studio** — tweak RL epsilon, learning rate, episodes, and RAG Top-K sliders with real-time SVG charts.
- **Security Shield Matrix** — run the live Python self-audit from the browser.
- **Template Code Explorer** — copy Python snippets, CLI commands, hardened Dockerfile, or export DAG JSON.

---

## Included Templates

| Template ID | Category | Highlights |
| --- | --- | --- |
| `streaming_recsys_hybrid` | Hybrid | Feature store → ML candidate scorer → AI semantic re-ranker → RL slate policy → Safety gate → Canary deploy |
| `ml_pipeline` | ML | Deterministic split, leak-free z-score scaling, L2 logistic regression, precision/recall/F1 card, JSON model bundle |
| `ai_rag_pipeline` | AI / GenAI | Prompt-injection firewall, hybrid cosine-TF retriever, citation-backed synthesis, faithfulness & latency metrics |
| `rl_agent_pipeline` | RL | Streaming recommendation MDP, clipped rewards, epsilon-decay Q-learning, bounded Q-value gate, CTR lift eval |
| `cv_multimodal_pipeline` | Multimodal | Thumbnail/artwork ranking by contrast, saliency & clutter penalty, accessibility threshold guard, softmax allocation |

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Project Structure

```text
pulseflow/
├── pulseflow/      # Hardened Python core (engine, packaging, config, decorators, tokens, shell, cards, server)
├── templates/      # 5 runnable ML, AI/RAG, RL, Multimodal & Hybrid pipeline templates
├── web/            # Zero-build cinema-dark interactive Studio UI & SVG diagram engine
├── tests/          # Security regression, DAG engine & end-to-end template tests
├── docs/           # Architecture & threat-model documentation
├── Dockerfile      # Non-root hardened container image
└── .github/        # CI matrix + GitHub Pages auto-deploy + templates
```

---

## Contributing

Contributions of new domain templates (robotics, time-series forecasting, multi-agent LLM evaluation, PPO/DQN adapters, etc.) are welcome! See [CONTRIBUTING.md](./CONTRIBUTING.md) and [SECURITY.md](./SECURITY.md).

## License

Licensed under the [Apache License 2.0](./LICENSE).
