(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function el(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        node.setAttribute(k, String(v));
      }
    }
    if (parent) parent.appendChild(node);
    return node;
  }

  function makeSharedDefs(svg) {
    const defs = el("defs", null, svg);

    const pulseGrad = el(
      "linearGradient",
      { id: "edgePulseGrad", x1: "0%", y1: "0%", x2: "100%", y2: "0%" },
      defs
    );
    el("stop", { offset: "0%", "stop-color": "#ff385c" }, pulseGrad);
    el("stop", { offset: "50%", "stop-color": "#a855f7" }, pulseGrad);
    el("stop", { offset: "100%", "stop-color": "#00c2ff" }, pulseGrad);

    const arrow = el(
      "marker",
      {
        id: "dagArrow",
        viewBox: "0 0 10 10",
        refX: "8",
        refY: "5",
        markerWidth: "6",
        markerHeight: "6",
        orient: "auto-start-reverse",
      },
      defs
    );
    el("path", { d: "M 0 1 L 10 5 L 0 9 z", fill: "#64748b" }, arrow);

    return defs;
  }

  function renderDagDiagram(container, blueprint, options) {
    const { STAGE_COLORS } = window.PULSEFLOW_DATA;
    const activeNodeId = (options && options.activeNodeId) || null;
    const completedIds = (options && options.completedIds) || new Set();
    const zoom = (options && options.zoom) || 1;
    const onSelect = (options && options.onSelect) || function () {};

    container.textContent = "";

    const nodeW = 166;
    const nodeH = 88;
    const gapX = 54;
    const padX = 36;
    const cols = blueprint.nodes.length;
    const svgW = Math.max(820, padX * 2 + cols * nodeW + Math.max(0, cols - 1) * gapX);
    const svgH = 310;
    const baseY = 104;

    const svg = el("svg", {
      class: "diagram-svg",
      viewBox: `0 0 ${svgW} ${svgH}`,
      width: svgW,
      height: svgH,
      role: "img",
      "aria-label": `${blueprint.title} DAG Diagram`,
    });
    svg.style.transform = `scale(${zoom})`;
    makeSharedDefs(svg);

    // Subtle horizontal guide rail
    el(
      "line",
      {
        x1: padX,
        y1: baseY + nodeH / 2,
        x2: svgW - padX,
        y2: baseY + nodeH / 2,
        stroke: "rgba(148,163,184,0.14)",
        "stroke-dasharray": "4 8",
      },
      svg
    );

    const coords = {};
    blueprint.nodes.forEach((n, idx) => {
      const waveOffset = idx % 2 === 0 ? -12 : 12;
      coords[n.id] = {
        x: padX + idx * (nodeW + gapX),
        y: baseY + waveOffset,
      };
    });

    // Draw edges + animated data pulses
    blueprint.edges.forEach((edge) => {
      const a = coords[edge.from];
      const b = coords[edge.to];
      if (!a || !b) return;
      const x1 = a.x + nodeW;
      const y1 = a.y + nodeH / 2;
      const x2 = b.x;
      const y2 = b.y + nodeH / 2;
      const mx = (x1 + x2) / 2;
      const d = `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`;
      el("path", { d, class: "dag-edge", "marker-end": "url(#dagArrow)" }, svg);
      el("path", { d, class: "dag-edge-pulse" }, svg);
    });

    // Top telemetry ribbon label
    const headerLabel = el(
      "text",
      {
        x: padX,
        y: 34,
        fill: "#9ca3b8",
        "font-size": "12",
        "font-weight": "700",
        "letter-spacing": "1.2",
      },
      svg
    );
    headerLabel.textContent = `EXECUTION TOPOLOGY  •  ${blueprint.category.toUpperCase()}  •  ZERO-TRUST SANDBOXED`;

    // Bottom security strip
    el(
      "rect",
      {
        x: padX,
        y: 238,
        width: svgW - padX * 2,
        height: 44,
        rx: 12,
        fill: "rgba(16, 185, 129, 0.08)",
        stroke: "rgba(16, 185, 129, 0.35)",
      },
      svg
    );
    const guardText = el(
      "text",
      {
        x: svgW / 2,
        y: 265,
        fill: "#10b981",
        "font-size": "12",
        "font-weight": "700",
        "text-anchor": "middle",
      },
      svg
    );
    guardText.textContent =
      "ENFORCED BOUNDARY:  No pickle  •  No eval()  •  Tar + %2F Guard  •  Strict JSON Bool  •  CSPRNG Tokens  •  CSP Locked";

    // Draw nodes
    blueprint.nodes.forEach((n, idx) => {
      const pos = coords[n.id];
      const color = STAGE_COLORS[n.stage] || "#64748b";
      const isActive = n.id === activeNodeId;
      const isDone = completedIds.has(n.id);

      const grp = el(
        "g",
        {
          class:
            "dag-node-group" +
            (isActive ? " dag-node-active" : "") +
            (isDone ? " dag-node-done" : ""),
          transform: `translate(${pos.x}, ${pos.y})`,
          role: "button",
          tabindex: "0",
          "aria-label": `Inspect step ${n.id}`,
        },
        svg
      );

      grp.addEventListener("click", () => onSelect(n, "step"));
      grp.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          onSelect(n, "step");
        }
      });

      el(
        "rect",
        {
          class: "dag-node-rect",
          width: nodeW,
          height: nodeH,
          rx: 14,
          fill: isActive ? "#192038" : "#121524",
          stroke: isDone ? "#10b981" : isActive ? "#00c2ff" : color,
          "stroke-width": isActive ? "2.6" : "1.5",
        },
        grp
      );

      // Top color accent bar
      el(
        "rect",
        { x: 14, y: 12, width: 34, height: 5, rx: 3, fill: color },
        grp
      );

      // Step number badge
      const idxText = el(
        "text",
        {
          x: nodeW - 14,
          y: 19,
          fill: "#9ca3b8",
          "font-size": "10",
          "font-weight": "700",
          "text-anchor": "end",
        },
        grp
      );
      idxText.textContent = isDone ? "OK" : `0${idx + 1}`;

      // Stage label
      const stageTxt = el(
        "text",
        {
          x: 14,
          y: 38,
          fill: color,
          "font-size": "10",
          "font-weight": "800",
          "letter-spacing": "0.9",
        },
        grp
      );
      stageTxt.textContent = n.stage.toUpperCase();

      // Node name (wrapped cleanly if long)
      const label = n.id.length > 20 ? n.id.slice(0, 19) + "…" : n.id;
      const nameTxt = el(
        "text",
        {
          x: 14,
          y: 59,
          fill: "#f3f4f8",
          "font-size": "12",
          "font-weight": "700",
        },
        grp
      );
      nameTxt.textContent = label;

      // Decorator footer
      const decoTxt = el(
        "text",
        {
          x: 14,
          y: 76,
          fill: "#9ca3b8",
          "font-size": "10",
        },
        grp
      );
      decoTxt.textContent = n.decorators.map((d) => `@${d}`).join(" ");
    });

    container.appendChild(svg);
  }

  function renderArchitectureDiagram(container, layers, options) {
    const { STAGE_COLORS } = window.PULSEFLOW_DATA;
    const zoom = (options && options.zoom) || 1;
    const onSelect = (options && options.onSelect) || function () {};

    container.textContent = "";

    const svgW = 1040;
    const svgH = 380;
    const layerH = 54;
    const gapY = 14;
    const startY = 30;
    const leftX = 36;
    const layerW = svgW - leftX * 2;

    const svg = el("svg", {
      class: "diagram-svg",
      viewBox: `0 0 ${svgW} ${svgH}`,
      width: svgW,
      height: svgH,
      role: "img",
      "aria-label": "PulseFlow Zero-Trust Layered Architecture Diagram",
    });
    svg.style.transform = `scale(${zoom})`;
    makeSharedDefs(svg);

    layers.forEach((layer, idx) => {
      const y = startY + idx * (layerH + gapY);
      const color = STAGE_COLORS[layer.stage] || "#00c2ff";

      if (idx > 0) {
        el(
          "line",
          {
            x1: svgW / 2,
            y1: y - gapY,
            x2: svgW / 2,
            y2: y,
            stroke: "#64748b",
            "stroke-width": "2",
            "marker-end": "url(#dagArrow)",
          },
          svg
        );
      }

      const grp = el(
        "g",
        {
          class: "dag-node-group",
          transform: `translate(${leftX}, ${y})`,
          role: "button",
          tabindex: "0",
          "aria-label": `Inspect ${layer.title}`,
        },
        svg
      );
      grp.addEventListener("click", () => onSelect(layer, "layer"));
      grp.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          onSelect(layer, "layer");
        }
      });

      el(
        "rect",
        {
          class: "dag-node-rect",
          width: layerW,
          height: layerH,
          rx: 14,
          fill: "#121524",
          stroke: color,
          "stroke-width": "1.6",
        },
        grp
      );

      el("rect", { x: 0, y: 0, width: 10, height: layerH, rx: 5, fill: color }, grp);

      const titleTxt = el(
        "text",
        { x: 24, y: 23, fill: "#f3f4f8", "font-size": "13.5", "font-weight": "800" },
        grp
      );
      titleTxt.textContent = layer.title;

      const subTxt = el(
        "text",
        { x: 24, y: 41, fill: "#9ca3b8", "font-size": "11" },
        grp
      );
      subTxt.textContent = layer.summary;

      // Pills on right side
      let px = layerW - 18;
      layer.controls.slice(0, 3).reverse().forEach((ctrl) => {
        const w = Math.min(200, Math.max(90, ctrl.length * 6.4 + 20));
        px -= w;
        el(
          "rect",
          {
            x: px,
            y: 14,
            width: w,
            height: 26,
            rx: 8,
            fill: "rgba(255,255,255,0.06)",
            stroke: "rgba(255,255,255,0.14)",
          },
          grp
        );
        const ct = el(
          "text",
          {
            x: px + w / 2,
            y: 31,
            fill: "#e2e8f0",
            "font-size": "10",
            "font-weight": "600",
            "text-anchor": "middle",
          },
          grp
        );
        ct.textContent = ctrl.length > 26 ? ctrl.slice(0, 25) + "…" : ctrl;
        px -= 8;
      });
    });

    container.appendChild(svg);
  }

  window.PULSEFLOW_DIAGRAMS = {
    renderDagDiagram,
    renderArchitectureDiagram,
  };
})();
