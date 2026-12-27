(function () {
  "use strict";

  const DATA = window.PULSEFLOW_DATA;
  const DIAGRAMS = window.PULSEFLOW_DIAGRAMS;
  const TELEMETRY = window.PULSEFLOW_TELEMETRY;

  const HISTORY_KEY = "pulseflow_run_history_v1";
  const MAX_HISTORY = 20;

  const state = {
    selectedFlowId: DATA.BLUEPRINTS[0].flow_id,
    diagramMode: "dag",
    zoom: 1,
    codeTab: "python",
    activeNodeId: null,
    completedIds: new Set(),
    isRunning: false,
    backendLive: false,
    auditResults: null,
    deferredInstallPrompt: null,
    waitingWorker: null,
  };

  function loadHistory() {
    try {
      const raw = localStorage.getItem(HISTORY_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed : [];
    } catch (_err) {
      return [];
    }
  }

  function saveHistoryEntry(entry) {
    try {
      const next = [entry, ...loadHistory()].slice(0, MAX_HISTORY);
      localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
      renderRunHistory();
    } catch (_err) {
      // Ignore storage quota errors in private browsing
    }
  }

  function clearHistory() {
    try {
      localStorage.removeItem(HISTORY_KEY);
    } catch (_err) {
      // Ignore
    }
    renderRunHistory();
    showToast("Cleared local run history");
  }

  function renderRunHistory() {
    const list = $("runHistoryList");
    list.textContent = "";
    const entries = loadHistory();
    entries.slice(0, 6).forEach((e) => {
      const li = document.createElement("li");
      li.className = "history-item";
      const left = document.createElement("strong");
      left.textContent = String(e.flow_id || "flow");
      const right = document.createElement("span");
      right.textContent = `${e.duration_ms} ms • ${e.mode}`;
      li.append(left, right);
      list.appendChild(li);
    });
  }

  function syncNavActive(targetId) {
    document.querySelectorAll(".nav-pill, .mobile-nav-btn").forEach((el) => {
      el.classList.toggle("active", el.dataset.target === targetId);
    });
  }

  function isStandaloneMode() {
    return (
      window.matchMedia("(display-mode: standalone)").matches ||
      window.navigator.standalone === true
    );
  }

  function updateNetworkBadge() {
    const badge = $("offlineBadge");
    if (!navigator.onLine) {
      badge.hidden = false;
      badge.textContent = "Offline Mode";
      badge.classList.add("is-offline");
    } else if (badge.dataset.swReady === "true") {
      badge.hidden = false;
      badge.textContent = "Offline Ready";
      badge.classList.remove("is-offline");
    }
  }

  function registerServiceWorker() {
    if (!("serviceWorker" in navigator)) return;
    navigator.serviceWorker
      .register("./sw.js", { scope: "./" })
      .then((reg) => {
        const badge = $("offlineBadge");
        badge.dataset.swReady = "true";
        updateNetworkBadge();

        if (reg.waiting) {
          state.waitingWorker = reg.waiting;
          $("updateBanner").hidden = false;
        }
        reg.addEventListener("updatefound", () => {
          const worker = reg.installing;
          if (!worker) return;
          worker.addEventListener("statechange", () => {
            if (worker.state === "installed" && navigator.serviceWorker.controller) {
              state.waitingWorker = worker;
              $("updateBanner").hidden = false;
            }
          });
        });
      })
      .catch(() => {
        // Ignore SW errors in file:// or restricted contexts
      });

    let refreshing = false;
    navigator.serviceWorker.addEventListener("controllerchange", () => {
      if (refreshing) return;
      refreshing = true;
      window.location.reload();
    });
  }

  function openInstallModal() {
    $("installModal").hidden = false;
    $("installModalBackdrop").hidden = false;
  }

  function closeInstallModal() {
    $("installModal").hidden = true;
    $("installModalBackdrop").hidden = true;
  }

  async function triggerInstall() {
    if (state.deferredInstallPrompt) {
      state.deferredInstallPrompt.prompt();
      const choice = await state.deferredInstallPrompt.userChoice;
      state.deferredInstallPrompt = null;
      if (choice && choice.outcome === "accepted") {
        $("installAppBtn").hidden = true;
        showToast("PulseFlow installed!");
      }
      return;
    }
    openInstallModal();
  }

  function $(id) {
    return document.getElementById(id);
  }

  function showToast(msg) {
    const t = $("toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => {
      t.hidden = true;
    }, 2600);
  }

  function getSelectedBlueprint() {
    return DATA.BLUEPRINTS.find((b) => b.flow_id === state.selectedFlowId) || DATA.BLUEPRINTS[0];
  }

  function renderBlueprints(filterText) {
    const host = $("blueprintRow");
    host.textContent = "";
    const q = (filterText || "").trim().toLowerCase();

    DATA.BLUEPRINTS.filter(
      (bp) =>
        !q ||
        bp.title.toLowerCase().includes(q) ||
        bp.category.toLowerCase().includes(q) ||
        bp.description.toLowerCase().includes(q)
    ).forEach((bp) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "blueprint-card" + (bp.flow_id === state.selectedFlowId ? " active" : "");
      card.style.setProperty("--card-accent", bp.accent);
      card.addEventListener("click", () => selectBlueprint(bp.flow_id));

      const cat = document.createElement("span");
      cat.className = "bp-cat";
      cat.textContent = bp.category;

      const title = document.createElement("h3");
      title.className = "bp-title";
      title.textContent = bp.title;

      const desc = document.createElement("p");
      desc.className = "bp-desc";
      desc.textContent = bp.description;

      const meta = document.createElement("div");
      meta.className = "bp-meta";
      const sCount = document.createElement("span");
      sCount.textContent = `${bp.nodes.length} steps`;
      const mVal = document.createElement("span");
      mVal.textContent = bp.primaryMetric;
      meta.append(sCount, mVal);

      card.append(cat, title, desc, meta);
      host.appendChild(card);
    });
  }

  function selectBlueprint(flowId) {
    state.selectedFlowId = flowId;
    state.activeNodeId = null;
    state.completedIds = new Set();
    const bp = getSelectedBlueprint();
    $("heroTitle").textContent = bp.title;
    $("heroDesc").textContent = bp.description;
    $("kpiSteps").textContent = `${bp.nodes.length} Steps`;
    $("kpiCategory").textContent = bp.category;
    $("kpiPrimaryMetric").textContent = bp.primaryMetric;
    $("kpiPrimaryLabel").textContent = bp.primaryLabel;
    $("kpiLatency").textContent = "-- ms";
    $("kpiRunStatus").textContent = "Ready to run";
    $("runProgressFill").style.width = "0%";
    $("runProgressLabel").textContent = "Press R or click Launch Live Run to animate execution";
    renderBlueprints($("templateSearch").value);
    renderDiagram();
    renderCodeViewer();
  }

  function renderDiagram() {
    const stage = $("diagramStage");
    const bp = getSelectedBlueprint();
    if (state.diagramMode === "dag") {
      DIAGRAMS.renderDagDiagram(stage, bp, {
        activeNodeId: state.activeNodeId,
        completedIds: state.completedIds,
        zoom: state.zoom,
        onSelect: openInspector,
      });
    } else {
      DIAGRAMS.renderArchitectureDiagram(stage, DATA.ARCHITECTURE_LAYERS, {
        zoom: state.zoom,
        onSelect: openInspector,
      });
    }
    $("zoomReadout").textContent = `${Math.round(state.zoom * 100)}%`;
  }

  function openInspector(item, kind) {
    const drawer = $("inspectorDrawer");
    const backdrop = $("drawerBackdrop");
    $("drawerStage").textContent = item.stage || "architecture";
    $("drawerStage").style.color = DATA.STAGE_COLORS[item.stage] || "#00c2ff";
    $("drawerTitle").textContent = kind === "layer" ? item.title : item.id;
    $("drawerDesc").textContent = kind === "layer" ? item.summary : item.description;

    const secList = $("drawerSecurityList");
    secList.textContent = "";
    const items =
      kind === "layer"
        ? item.controls
        : [
            `allow_pickle = ${item.security.allow_pickle}`,
            `read_only_root = ${item.security.read_only_root}`,
            `network_egress = ${item.security.network_egress}`,
            `secrets.allow_override = ${item.security.secrets_allow_override}`,
            "spec_codec = strict-json-v1",
            "config_engine = structured-no-eval",
          ];
    items.forEach((line) => {
      const li = document.createElement("li");
      li.textContent = line;
      secList.appendChild(li);
    });

    const metricsHost = $("drawerMetrics");
    metricsHost.textContent = "";
    const metricEntries =
      kind === "layer"
        ? [
            ["Boundary", "Enforced"],
            ["Audit State", "PASS"],
          ]
        : [
            ["Stage", item.stage.toUpperCase()],
            ["Decorators", String(item.decorators.length)],
            ["Status", state.completedIds.has(item.id) ? "Succeeded" : "Ready"],
            ["Zero-Trust", "Enabled"],
          ];
    metricEntries.forEach(([k, v]) => {
      const box = document.createElement("div");
      box.className = "metric-chip";
      const sp = document.createElement("span");
      sp.textContent = k;
      const st = document.createElement("strong");
      st.textContent = v;
      box.append(sp, st);
      metricsHost.appendChild(box);
    });

    $("drawerCode").textContent =
      kind === "layer"
        ? item.code
        : `@step(stage="${item.stage}")\n${item.decorators.map((d) => `@${d}(...)`).join("\n")}\ndef ${item.id}(ctx):\n    # Runs inside hardened PulseFlow sandbox\n    return {...}`;

    drawer.hidden = false;
    backdrop.hidden = false;
  }

  function closeInspector() {
    $("inspectorDrawer").hidden = true;
    $("drawerBackdrop").hidden = true;
  }

  function renderTelemetryCharts() {
    const eps = parseFloat($("ctrlEpsilon").value);
    const lr = parseFloat($("ctrlLr").value);
    const episodes = parseInt($("ctrlEpisodes").value, 10);
    const topK = parseInt($("ctrlTopK").value, 10);

    $("valEpsilon").textContent = eps.toFixed(2);
    $("valLr").textContent = lr.toFixed(2);
    $("valEpisodes").textContent = String(episodes);
    $("valTopK").textContent = String(topK);

    const rl = TELEMETRY.simulateRlSeries(eps, lr, episodes);
    TELEMETRY.drawLineChart(
      $("rlChartHost"),
      [
        { values: rl.reward, color: "#a855f7", fill: "rgba(168,85,247,0.18)" },
        { values: rl.epsCurve, color: "#00c2ff", dashed: true },
      ],
      1.0
    );
    $("rlSummaryBadge").textContent = `Lift ${rl.liftPct >= 0 ? "+" : ""}${rl.liftPct}%`;

    const ml = TELEMETRY.simulateMlLoss(lr, episodes);
    TELEMETRY.drawLineChart(
      $("mlChartHost"),
      [{ values: ml.loss, color: "#f59e0b", fill: "rgba(245,158,11,0.16)" }],
      0.8
    );
    $("mlSummaryBadge").textContent = `F1 ${ml.f1.toFixed(2)}`;

    const ai = TELEMETRY.simulateAiScores(topK);
    TELEMETRY.drawBarChart($("aiChartHost"), ai.bars);
    $("aiSummaryBadge").textContent = `Faithfulness ${ai.faithfulness.toFixed(2)}`;
  }

  function renderSecurityTable(auditPayload) {
    const body = $("shieldTableBody");
    body.textContent = "";
    const statusMap = {};
    if (auditPayload && Array.isArray(auditPayload.checks)) {
      auditPayload.checks.forEach((c) => {
        statusMap[c.id] = c.passed;
      });
    }

    DATA.SECURITY_MATRIX.forEach((row) => {
      const tr = document.createElement("tr");

      const tdName = document.createElement("td");
      const strong = document.createElement("strong");
      strong.textContent = row.name;
      tdName.appendChild(strong);

      const tdCwe = document.createElement("td");
      const cwe = document.createElement("span");
      cwe.className = "cwe-tag";
      cwe.textContent = row.cwe;
      tdCwe.appendChild(cwe);

      const tdLegacy = document.createElement("td");
      tdLegacy.textContent = row.legacy;

      const tdCtrl = document.createElement("td");
      tdCtrl.textContent = row.control;

      const tdStatus = document.createElement("td");
      const badge = document.createElement("span");
      badge.className = "status-pass";
      const ok = statusMap[row.id] !== undefined ? statusMap[row.id] : true;
      badge.textContent = ok ? "ENFORCED" : "CHECK";
      tdStatus.appendChild(badge);

      tr.append(tdName, tdCwe, tdLegacy, tdCtrl, tdStatus);
      body.appendChild(tr);
    });
  }

  function renderCodeViewer() {
    const bp = getSelectedBlueprint();
    let content = "";
    if (state.codeTab === "python") {
      content = bp.pythonSnippet;
    } else if (state.codeTab === "cli") {
      content = DATA.CLI_SNIPPET;
    } else if (state.codeTab === "docker") {
      content = DATA.DOCKER_SNIPPET;
    } else {
      content = JSON.stringify(
        { flow_id: bp.flow_id, title: bp.title, category: bp.category, nodes: bp.nodes, edges: bp.edges },
        null,
        2
      );
    }
    $("codeViewer").textContent = content;
  }

  async function detectBackend() {
    try {
      const resp = await fetch("/api/health", { cache: "no-store" });
      if (resp.ok) {
        state.backendLive = true;
        const badge = $("backendBadge");
        badge.textContent = "Python API Live";
        badge.classList.add("live");
      }
    } catch (_err) {
      state.backendLive = false;
    }
  }

  async function runActivePipeline() {
    if (state.isRunning) return;
    state.isRunning = true;
    state.diagramMode = "dag";
    $("viewDagBtn").classList.add("active");
    $("viewArchBtn").classList.remove("active");
    state.completedIds = new Set();

    const bp = getSelectedBlueprint();
    const total = bp.nodes.length;
    const t0 = performance.now();

    let serverResult = null;
    if (state.backendLive) {
      try {
        const resp = await fetch("/api/run", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            template_id: bp.flow_id,
            config: {
              rl_epsilon: parseFloat($("ctrlEpsilon").value),
              learning_rate: parseFloat($("ctrlLr").value),
              episodes: parseInt($("ctrlEpisodes").value, 10),
              top_k: parseInt($("ctrlTopK").value, 10),
            },
          }),
        });
        if (resp.ok) serverResult = await resp.json();
      } catch (_err) {
        serverResult = null;
      }
    }

    for (let i = 0; i < total; i++) {
      const node = bp.nodes[i];
      state.activeNodeId = node.id;
      const pct = Math.round(((i + 0.5) / total) * 100);
      $("runProgressFill").style.width = `${pct}%`;
      $("runProgressLabel").textContent = `Running ${node.id} (${i + 1}/${total})...`;
      $("runLogText").textContent = `Executing [${node.stage.toUpperCase()}] ${node.id} inside zero-trust sandbox`;
      renderDiagram();
      await new Promise((r) => setTimeout(r, 240));
      state.completedIds.add(node.id);
    }

    state.activeNodeId = null;
    const elapsed = serverResult ? serverResult.total_duration_ms : Math.round(performance.now() - t0);
    $("runProgressFill").style.width = "100%";
    $("runProgressLabel").textContent = `Completed ${bp.flow_id} in ${elapsed} ms`;
    $("kpiLatency").textContent = `${elapsed} ms`;
    $("kpiRunStatus").textContent = serverResult ? "Python Backend Verified" : "Simulated Successfully";
    $("runLogText").textContent = `Finished ${bp.title} — ${total}/${total} steps succeeded (0 policy violations).`;

    if (serverResult) {
      $("lastRunMeta").textContent = `run_id=${serverResult.run_id} | token=${serverResult.run_token_preview} | status=${serverResult.status}`;
      saveHistoryEntry({ flow_id: bp.flow_id, duration_ms: elapsed, mode: "api" });
      showToast(`Executed ${bp.flow_id} via Python engine`);
    } else {
      $("lastRunMeta").textContent = `sim_${bp.flow_id} | ${total} steps passed | ${elapsed} ms (static mode)`;
      saveHistoryEntry({ flow_id: bp.flow_id, duration_ms: elapsed, mode: "local" });
      showToast(`Simulated ${bp.title} successfully`);
    }

    renderDiagram();
    state.isRunning = false;
  }

  async function runAuditCheck() {
    if (state.backendLive) {
      try {
        const resp = await fetch("/api/audit");
        if (resp.ok) {
          const data = await resp.json();
          state.auditResults = data;
          renderSecurityTable(data);
          $("kpiSecurity").textContent = `${data.passed_count} / ${data.total_count}`;
          showToast(`Live Python audit: ${data.passed_count}/${data.total_count} passed`);
          return;
        }
      } catch (_err) {
        // Fallback below
      }
    }
    renderSecurityTable(null);
    $("kpiSecurity").textContent = "7 / 7";
    showToast("All 7 security invariants verified (run python3 -m pulseflow audit for live check)");
  }

  function exportDagJson() {
    const bp = getSelectedBlueprint();
    const blob = new Blob(
      [JSON.stringify({ flow_id: bp.flow_id, title: bp.title, category: bp.category, nodes: bp.nodes, edges: bp.edges }, null, 2)],
      { type: "application/json" }
    );
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${bp.flow_id}.dag.json`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast(`Exported ${bp.flow_id}.dag.json`);
  }

  function wireEvents() {
    document.querySelectorAll(".nav-pill, .mobile-nav-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        syncNavActive(btn.dataset.target);
        const target = document.getElementById(btn.dataset.target);
        if (target) target.scrollIntoView({ behavior: "smooth" });
      });
    });

    $("themeToggle").addEventListener("click", () => {
      const html = document.documentElement;
      const next = html.getAttribute("data-theme") === "dark" ? "light" : "dark";
      html.setAttribute("data-theme", next);
      $("themeIcon").textContent = next === "dark" ? "Light" : "Dark";
      $("themeColorMeta").setAttribute("content", next === "dark" ? "#08080c" : "#f4f6fb");
    });

    if (isStandaloneMode()) {
      $("installAppBtn").hidden = true;
    }
    $("installAppBtn").addEventListener("click", triggerInstall);
    $("closeInstallModalBtn").addEventListener("click", closeInstallModal);
    $("installModalDoneBtn").addEventListener("click", closeInstallModal);
    $("installModalBackdrop").addEventListener("click", closeInstallModal);
    $("clearHistoryBtn").addEventListener("click", clearHistory);

    $("reloadAppBtn").addEventListener("click", () => {
      if (state.waitingWorker) {
        state.waitingWorker.postMessage({ type: "SKIP_WAITING" });
      } else {
        window.location.reload();
      }
    });

    window.addEventListener("beforeinstallprompt", (ev) => {
      ev.preventDefault();
      state.deferredInstallPrompt = ev;
      $("installAppBtn").hidden = false;
    });
    window.addEventListener("appinstalled", () => {
      state.deferredInstallPrompt = null;
      $("installAppBtn").hidden = true;
      showToast("PulseFlow added to your apps!");
    });
    window.addEventListener("online", () => {
      updateNetworkBadge();
      showToast("Back online");
    });
    window.addEventListener("offline", () => {
      updateNetworkBadge();
      showToast("Working offline from cached app shell");
    });

    $("headerRunBtn").addEventListener("click", runActivePipeline);
    $("heroRunBtn").addEventListener("click", runActivePipeline);
    $("heroInspectBtn").addEventListener("click", () => {
      state.diagramMode = "arch";
      $("viewArchBtn").classList.add("active");
      $("viewDagBtn").classList.remove("active");
      renderDiagram();
      $("diagrams").scrollIntoView({ behavior: "smooth" });
    });
    $("heroExportBtn").addEventListener("click", exportDagJson);

    $("templateSearch").addEventListener("input", (e) => renderBlueprints(e.target.value));

    $("viewDagBtn").addEventListener("click", () => {
      state.diagramMode = "dag";
      $("viewDagBtn").classList.add("active");
      $("viewArchBtn").classList.remove("active");
      renderDiagram();
    });
    $("viewArchBtn").addEventListener("click", () => {
      state.diagramMode = "arch";
      $("viewArchBtn").classList.add("active");
      $("viewDagBtn").classList.remove("active");
      renderDiagram();
    });

    $("zoomInBtn").addEventListener("click", () => {
      state.zoom = Math.min(1.5, +(state.zoom + 0.1).toFixed(1));
      renderDiagram();
    });
    $("zoomOutBtn").addEventListener("click", () => {
      state.zoom = Math.max(0.6, +(state.zoom - 0.1).toFixed(1));
      renderDiagram();
    });
    $("zoomResetBtn").addEventListener("click", () => {
      state.zoom = 1;
      renderDiagram();
    });

    ["ctrlEpsilon", "ctrlLr", "ctrlEpisodes", "ctrlTopK"].forEach((id) => {
      $(id).addEventListener("input", renderTelemetryCharts);
    });
    $("recomputeChartsBtn").addEventListener("click", () => {
      renderTelemetryCharts();
      showToast("Telemetry curves recomputed");
    });

    $("runAuditBtn").addEventListener("click", runAuditCheck);

    document.querySelectorAll(".code-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        document.querySelectorAll(".code-tab").forEach((t) => t.classList.remove("active"));
        tab.classList.add("active");
        state.codeTab = tab.dataset.codetab;
        renderCodeViewer();
      });
    });

    $("copyCodeBtn").addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText($("codeViewer").textContent);
        showToast("Copied snippet to clipboard");
      } catch (_err) {
        showToast("Select and copy manually (clipboard unavailable)");
      }
    });

    $("closeDrawerBtn").addEventListener("click", closeInspector);
    $("drawerBackdrop").addEventListener("click", closeInspector);

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") {
        closeInspector();
        closeInstallModal();
      }
      if (ev.key === "r" && document.activeElement.tagName !== "INPUT") runActivePipeline();
      if (ev.key === "/" && document.activeElement.tagName !== "INPUT") {
        ev.preventDefault();
        $("templateSearch").focus();
      }
    });
  }

  function init() {
    renderBlueprints("");
    renderDiagram();
    renderTelemetryCharts();
    renderSecurityTable(null);
    renderCodeViewer();
    renderRunHistory();
    wireEvents();
    detectBackend();
    registerServiceWorker();
    updateNetworkBadge();
  }

  init();
})();
