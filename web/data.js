(function () {
  "use strict";

  const STAGE_COLORS = {
    data: "#64748b",
    ml: "#f59e0b",
    ai: "#00c2ff",
    rl: "#a855f7",
    security: "#10b981",
    deploy: "#ff385c",
  };

  const BLUEPRINTS = [
    {
      flow_id: "streaming_recsys_hybrid",
      title: "Streaming Hybrid RecSys",
      category: "Hybrid",
      accent: "#ff385c",
      primaryMetric: "+54.2%",
      primaryLabel: "Expected Slate Lift",
      description:
        "Flagship streaming architecture uniting ML candidate generation, AI semantic re-ranking, RL slate optimization, and zero-trust security gates.",
      nodes: [
        { id: "ingest_feature_store", stage: "data", col: 0, row: 0, description: "Ingest streaming events and catalog feature store with strict JSON schema.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "ml_candidate_gen", stage: "ml", col: 1, row: 0, description: "Two-stage ML candidate scorer blending quality and freshness priors.", decorators: ["retry", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "ai_semantic_rerank", stage: "ai", col: 2, row: 0, description: "Semantic vector affinity re-ranker modeling viewer intent embeddings.", decorators: ["secrets", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "rl_slate_policy", stage: "rl", col: 3, row: 0, description: "Epsilon-exploration RL slate optimizer balancing retention & discovery.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "security_policy_gate", stage: "security", col: 4, row: 0, description: "Diversity, zero-pickle, strict-bool, and CSP-locked card verification gate.", decorators: ["card", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "canary_deploy", stage: "deploy", col: 5, row: 0, description: "Promote validated JSON policy bundle to 10% canary streaming ring.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
      ],
      edges: [
        { from: "ingest_feature_store", to: "ml_candidate_gen" },
        { from: "ml_candidate_gen", to: "ai_semantic_rerank" },
        { from: "ai_semantic_rerank", to: "rl_slate_policy" },
        { from: "rl_slate_policy", to: "security_policy_gate" },
        { from: "security_policy_gate", to: "canary_deploy" },
      ],
      pythonSnippet: `from pulseflow import Flow, step, secrets, retry, sandbox, card

flow = Flow("streaming_recsys_hybrid", category="Hybrid")

@step(stage="ai", next_steps=["rl_slate_policy"])
@secrets(["ai/embedding_service_key"], allow_override=False)
@sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
def ai_semantic_rerank(ctx):
    # Semantic cosine affinity re-ranking (zero pickle, strict bool secrets)
    profile = ctx.config.get("viewer_profile", [0.85, 0.45, 0.20])
    ...`,
    },
    {
      flow_id: "ml_pipeline",
      title: "Supervised ML Pipeline",
      category: "ML",
      accent: "#f59e0b",
      primaryMetric: "0.89",
      primaryLabel: "Validation F1",
      description:
        "Deterministic tabular classifier with leak-free scaling, L2 logistic regression, cross-validation metrics, and JSON model export.",
      nodes: [
        { id: "ingest_dataset", stage: "data", col: 0, row: 0, description: "Deterministic train/validation split generation.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "scale_features", stage: "ml", col: 1, row: 0, description: "Compute z-score scaler strictly on training split.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "train_classifier", stage: "ml", col: 2, row: 0, description: "L2-regularized gradient descent logistic regression.", decorators: ["retry", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "evaluate_model", stage: "security", col: 3, row: 0, description: "Precision, recall, F1, and accuracy gating card.", decorators: ["card", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "export_json_model", stage: "deploy", col: 4, row: 0, description: "Emit signed JSON weights bundle (no pickle).", decorators: ["secrets", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
      ],
      edges: [
        { from: "ingest_dataset", to: "scale_features" },
        { from: "scale_features", to: "train_classifier" },
        { from: "train_classifier", to: "evaluate_model" },
        { from: "evaluate_model", to: "export_json_model" },
      ],
      pythonSnippet: `from templates.ml_pipeline import build_ml_flow
from pulseflow import RunStore

result = build_ml_flow({"learning_rate": 0.45, "epochs": 40}).run(store=RunStore())
print(result.summary_metrics["evaluate_model.f1"])`,
    },
    {
      flow_id: "ai_rag_pipeline",
      title: "GenAI RAG & Guardrails",
      category: "AI",
      accent: "#00c2ff",
      primaryMetric: "0.94",
      primaryLabel: "Grounding Faithfulness",
      description:
        "Hybrid lexical-vector retrieval, prompt-injection firewall, grounded citation synthesis, and safety evaluation metrics.",
      nodes: [
        { id: "ingest_corpus", stage: "data", col: 0, row: 0, description: "Load curated knowledge corpus with safe chunk metadata.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "prompt_firewall", stage: "security", col: 1, row: 0, description: "Screen queries for prompt-injection and XSS patterns.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "hybrid_retrieve", stage: "ai", col: 2, row: 0, description: "Hybrid cosine-TF + term overlap top-K chunk retriever.", decorators: ["secrets", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "synthesize_grounded", stage: "ai", col: 3, row: 0, description: "Citation-backed answer synthesis under policy guard.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "evaluate_grounding", stage: "deploy", col: 4, row: 0, description: "Measure faithfulness, coverage, and p95 latency.", decorators: ["card", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
      ],
      edges: [
        { from: "ingest_corpus", to: "prompt_firewall" },
        { from: "prompt_firewall", to: "hybrid_retrieve" },
        { from: "hybrid_retrieve", to: "synthesize_grounded" },
        { from: "synthesize_grounded", to: "evaluate_grounding" },
      ],
      pythonSnippet: `from templates.ai_rag_pipeline import build_ai_rag_flow

res = build_ai_rag_flow({"top_k": 3}).run()
print(res.summary_metrics["evaluate_grounding.faithfulness"])`,
    },
    {
      flow_id: "rl_agent_pipeline",
      title: "RL Slate Policy Agent",
      category: "RL",
      accent: "#a855f7",
      primaryMetric: "0.86",
      primaryLabel: "Learned Policy CTR",
      description:
        "Streaming recommendation MDP trained with clipped rewards, epsilon-decay Q-learning, offline policy checks, and safe JSON checkpoints.",
      nodes: [
        { id: "init_environment", stage: "data", col: 0, row: 0, description: "Initialize viewer segment states, row arms, and clip bounds.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "train_q_agent", stage: "rl", col: 1, row: 0, description: "Epsilon-decay tabular Q-learning across streaming sessions.", decorators: ["retry", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "safety_reward_gate", stage: "security", col: 2, row: 0, description: "Ensure bounded Q-values and non-degenerate policy coverage.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "evaluate_policy", stage: "deploy", col: 3, row: 0, description: "Benchmark greedy policy vs random and oracle CTR.", decorators: ["card", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
      ],
      edges: [
        { from: "init_environment", to: "train_q_agent" },
        { from: "train_q_agent", to: "safety_reward_gate" },
        { from: "safety_reward_gate", to: "evaluate_policy" },
      ],
      pythonSnippet: `from templates.rl_agent_pipeline import build_rl_agent_flow

res = build_rl_agent_flow({"episodes": 240, "epsilon_start": 0.65}).run()
print(res.summary_metrics["evaluate_policy.lift_over_random_pct"])`,
    },
    {
      flow_id: "cv_multimodal_pipeline",
      title: "Multimodal Artwork Ranker",
      category: "Multimodal",
      accent: "#00c2ff",
      primaryMetric: "0.78",
      primaryLabel: "Top Variant Score",
      description:
        "Personalized thumbnail/artwork ranking pipeline blending visual contrast, face saliency, clutter penalties, and accessibility checks.",
      nodes: [
        { id: "load_artwork_variants", stage: "data", col: 0, row: 0, description: "Load artwork variant embeddings & safe metadata.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "extract_visual_embeddings", stage: "ai", col: 1, row: 0, description: "Compute weighted visual quality & saliency scores.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "score_accessibility_guard", stage: "security", col: 2, row: 0, description: "Filter variants meeting luminance/contrast threshold.", decorators: ["sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
        { id: "publish_artwork_slate", stage: "deploy", col: 3, row: 0, description: "Publish winning thumbnail allocation via softmax priors.", decorators: ["card", "sandbox"], security: { allow_pickle: false, read_only_root: true, network_egress: false, secrets_allow_override: false } },
      ],
      edges: [
        { from: "load_artwork_variants", to: "extract_visual_embeddings" },
        { from: "extract_visual_embeddings", to: "score_accessibility_guard" },
        { from: "score_accessibility_guard", to: "publish_artwork_slate" },
      ],
      pythonSnippet: `from templates.cv_multimodal_pipeline import build_cv_multimodal_flow

res = build_cv_multimodal_flow().run()
print(res.summary_metrics["extract_visual_embeddings.top_variant"])`,
    },
  ];

  const ARCHITECTURE_LAYERS = [
    {
      id: "layer_inputs",
      title: "1. Untrusted Edge & Inputs",
      stage: "data",
      summary: "CLI params, JSON config files, package indices, webhooks & tarballs enter with zero implicit trust.",
      controls: ["Strict JSON schema parsing", "Iterative URL decoding before basename", "ID allowlist regex"],
      code: "safe_filename_from_url_key(key, allowed_suffixes=('.whl',))",
    },
    {
      id: "layer_firewall",
      title: "2. Security Hardening Plane",
      stage: "security",
      summary: "Intercepts path traversal, eval() injection, bool coercion, unquoted shell exports, and weak tokens.",
      controls: ["tarfile.data_filter + commonpath()", "Structured ConfigValue (no eval)", "JSON bool-preserving decorators", "shlex.quote + env blocklist", "secrets.token_urlsafe(32)"],
      code: "cfg.get('env.prod.region')  # pure dict lookup, zero eval()",
    },
    {
      id: "layer_compute",
      title: "3. Sandboxed AI / ML / RL Plane",
      stage: "rl",
      summary: "Isolated execution across Classic ML, GenAI RAG, RL Policy MDPs, and Multimodal Artwork Ranking.",
      controls: ["read_only_root=True", "network_egress=False", "allow_pickle=False", "Bounded retry & reward clipping"],
      code: "@sandbox(network_egress=False, read_only_root=True, allow_pickle=False)",
    },
    {
      id: "layer_store",
      title: "4. Atomic JSON Artifact Store",
      stage: "ml",
      summary: "Content-safe, immutable run history & CSP-locked telemetry cards stored atomically without pickle.",
      controls: ["mkstemp + fsync + os.replace", "allow_nan=False strict JSON", "Flow/Run scoped path guards"],
      code: "store.save_run(flow_id, run_id, payload)  # zero pickle.loads",
    },
    {
      id: "layer_ui",
      title: "5. Loopback CSP Studio & API",
      stage: "ai",
      summary: "Zero-build dark-cinema dashboard served on 127.0.0.1 with strict CSP and DOM-safe rendering.",
      controls: ["Default bind 127.0.0.1", "CSP default-src 'self'", "html.escape Markdown cards", "X-Frame-Options: DENY"],
      code: "python3 -m pulseflow server --scope-flow streaming_recsys_hybrid",
    },
  ];

  const SECURITY_MATRIX = [
    {
      id: "tar_containment",
      name: "Tar Slip & Sibling Prefix Escape",
      cwe: "CWE-22",
      legacy: "Unfiltered extractall() or commonprefix() string check allows escaping destination directory or writing via symlinks.",
      control: "safe_extract_tar() enforces tarfile.data_filter + realpath/commonpath + rejects symlinks, hardlinks & devices.",
    },
    {
      id: "url_encoded_filename",
      name: "URL-Encoded %2F Wheel Traversal",
      cwe: "CWE-22",
      legacy: "Calling unquote() after os.path.basename() decodes %2F into / and bypasses basename isolation.",
      control: "safe_filename_from_url_key() iteratively unquotes first, rejects separators/nulls, and enforces an allowlist regex.",
    },
    {
      id: "strict_bool_decorator",
      name: "Boolean False -> Truthy String Bypass",
      cwe: "CWE-843",
      legacy: "Python bool subclasses int, so str(False) serializes as 'False' and evaluates truthy (bypassing allow_override=False).",
      control: "Strict JSON DecoratorSpec encodes true/false losslessly and fails closed on non-bool flags.",
    },
    {
      id: "no_eval_config",
      name: "eval() Injection in Dynamic Config Lookup",
      cwe: "CWE-94",
      legacy: "Joining dynamic config values into a dotted expression passed to eval() executes untrusted JSON strings as Python.",
      control: "ConfigValue.select() uses pure structured dictionary/list traversal and blocks private/dunder keys.",
    },
    {
      id: "csprng_tokens",
      name: "Deterministic Production Tokens",
      cwe: "CWE-330",
      legacy: "Seeding random with zlib.adler32(prefix) makes deployment authorization tokens trivially computable.",
      control: "secrets.token_urlsafe(32) (256-bit OS CSPRNG) compared via hmac.compare_digest().",
    },
    {
      id: "safe_shell_exports",
      name: "Unquoted Shell Exports & Env Injection",
      cwe: "CWE-78",
      legacy: "Unquoted `export VAR=$val` word-splits on whitespace and allows injecting LD_PRELOAD / PYTHONPATH.",
      control: "format_export_line() applies shlex.quote(), strict POSIX name regex, and sensitive-variable blocklists.",
    },
    {
      id: "xss_and_scoping",
      name: "Card Markdown XSS & Unscoped Viewer",
      cwe: "CWE-79 / 284",
      legacy: "Unsanitized Markdown renders raw HTML via innerHTML; viewer binds 0.0.0.0 without flow/run scope checks.",
      control: "html.escape() Markdown + safe URL schemes + strict CSP headers + 127.0.0.1 default + flow/run scoping.",
    },
  ];

  const CLI_SNIPPET = `# 1. Clone PulseFlow (zero third-party runtime dependencies!)
git clone https://github.com/bnharikrishna90-2006/pulseflow.git
cd pulseflow

# 2. List all ML, AI, RL, Multimodal & Hybrid templates
python3 -m pulseflow list

# 3. Run the flagship Streaming Hybrid RecSys (ML + AI + RL)
python3 -m pulseflow run streaming_recsys_hybrid

# 4. Run the built-in 7-point security self-audit
python3 -m pulseflow audit

# 5. Generate a 256-bit CSPRNG deployment token
python3 -m pulseflow token --prefix prod

# 6. Launch the loopback-bound interactive Studio UI
python3 -m pulseflow server --host 127.0.0.1 --port 8420`;

  const DOCKER_SNIPPET = `FROM python:3.12-slim

RUN useradd --create-home --uid 10001 pulseflow
WORKDIR /app
COPY --chown=pulseflow:pulseflow . /app

USER pulseflow
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8420

HEALTHCHECK --interval=30s --timeout=3s CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8420/api/health')"
CMD ["python3", "-m", "pulseflow", "server", "--host", "127.0.0.1", "--port", "8420"]`;

  window.PULSEFLOW_DATA = {
    STAGE_COLORS,
    BLUEPRINTS,
    ARCHITECTURE_LAYERS,
    SECURITY_MATRIX,
    CLI_SNIPPET,
    DOCKER_SNIPPET,
  };
})();
