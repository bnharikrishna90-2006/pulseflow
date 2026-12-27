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

  function simulateRlSeries(epsilonStart, lr, episodes) {
    const pts = 24;
    const reward = [];
    const epsCurve = [];
    let q = 0.22;
    const target = 0.87;
    let eps = epsilonStart;
    const epsMin = 0.04;
    const decay = Math.pow(epsMin / Math.max(eps, 0.05), 1 / pts);
    const scale = Math.min(1.4, episodes / 180);

    for (let i = 0; i < pts; i++) {
      const rate = Math.min(0.42, lr * 0.85 * scale);
      q = q + rate * (target - q);
      const explorePenalty = eps * 0.22;
      const noise = Math.sin(i * 1.15) * 0.018;
      reward.push(Math.max(0.05, Math.min(0.95, +(q - explorePenalty + noise).toFixed(3))));
      epsCurve.push(+eps.toFixed(3));
      eps = Math.max(epsMin, eps * decay);
    }
    const liftPct = Math.round(((reward[reward.length - 1] - 0.50) / 0.50) * 100);
    return { reward, epsCurve, liftPct };
  }

  function simulateMlLoss(lr, episodes) {
    const pts = 24;
    const loss = [];
    let val = 0.72;
    const eff = Math.min(0.28, lr * 0.65 * (episodes / 240));
    for (let i = 0; i < pts; i++) {
      val = 0.16 + (val - 0.16) * (1 - eff);
      loss.push(+val.toFixed(3));
    }
    const f1 = Math.min(0.96, Math.max(0.68, +(0.98 - loss[loss.length - 1] * 0.48).toFixed(2)));
    return { loss, f1 };
  }

  function simulateAiScores(topK) {
    const faithfulness = Math.min(0.99, +(0.78 + topK * 0.045).toFixed(2));
    const coverage = Math.min(0.98, +(0.58 + topK * 0.08).toFixed(2));
    const safety = 0.99;
    const latencyNorm = Math.max(0.35, +(1.0 - topK * 0.11).toFixed(2));
    return {
      faithfulness,
      bars: [
        { label: "Faithfulness", value: faithfulness, color: "#00c2ff" },
        { label: "Term Coverage", value: coverage, color: "#a855f7" },
        { label: "Injection Guard", value: safety, color: "#10b981" },
        { label: "Latency Budget", value: latencyNorm, color: "#f59e0b" },
      ],
    };
  }

  function drawLineChart(host, seriesList, maxVal) {
    host.textContent = "";
    const w = 440;
    const h = 186;
    const pad = { top: 14, right: 16, bottom: 26, left: 36 };
    const iw = w - pad.left - pad.right;
    const ih = h - pad.top - pad.bottom;

    const svg = el("svg", {
      viewBox: `0 0 ${w} ${h}`,
      width: "100%",
      height: h,
      role: "img",
    });

    // Gridlines
    for (let g = 0; g <= 4; g++) {
      const y = pad.top + (ih * g) / 4;
      el("line", { x1: pad.left, y1: y, x2: w - pad.right, y2: y, stroke: "rgba(148,163,184,0.18)" }, svg);
      const t = el("text", { x: pad.left - 8, y: y + 4, fill: "#9ca3b8", "font-size": "10", "text-anchor": "end" }, svg);
      t.textContent = (maxVal * (1 - g / 4)).toFixed(2);
    }

    seriesList.forEach((s) => {
      const step = iw / Math.max(1, s.values.length - 1);
      const pts = s.values.map((v, i) => [
        pad.left + i * step,
        pad.top + ih * (1 - Math.min(maxVal, Math.max(0, v)) / maxVal),
      ]);
      const d = pts.map((p, i) => `${i === 0 ? "M" : "L"} ${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ");

      if (s.fill) {
        const areaD = `${d} L ${pts[pts.length - 1][0].toFixed(1)} ${pad.top + ih} L ${pts[0][0].toFixed(1)} ${pad.top + ih} Z`;
        el("path", { d: areaD, fill: s.fill }, svg);
      }
      el("path", { d, fill: "none", stroke: s.color, "stroke-width": s.dashed ? "2" : "2.6", "stroke-dasharray": s.dashed ? "6 5" : "" }, svg);
    });

    host.appendChild(svg);
  }

  function drawBarChart(host, bars) {
    host.textContent = "";
    const w = 900;
    const h = 158;
    const labelW = 140;
    const rightPad = 56;
    const rowH = 32;
    const startY = 16;

    const svg = el("svg", {
      viewBox: `0 0 ${w} ${h}`,
      width: "100%",
      height: h,
      role: "img",
    });

    const maxBarW = w - labelW - rightPad;
    bars.forEach((b, idx) => {
      const y = startY + idx * rowH;
      const lbl = el("text", { x: labelW - 14, y: y + 15, fill: "#cbd5e1", "font-size": "12", "font-weight": "600", "text-anchor": "end" }, svg);
      lbl.textContent = b.label;

      el("rect", { x: labelW, y: y + 3, width: maxBarW, height: 18, rx: 9, fill: "rgba(148,163,184,0.16)" }, svg);
      el("rect", { x: labelW, y: y + 3, width: Math.max(8, maxBarW * b.value), height: 18, rx: 9, fill: b.color }, svg);

      const val = el("text", { x: labelW + maxBarW + 10, y: y + 16, fill: "#f3f4f8", "font-size": "12", "font-weight": "700" }, svg);
      val.textContent = `${Math.round(b.value * 100)}%`;
    });

    host.appendChild(svg);
  }

  window.PULSEFLOW_TELEMETRY = {
    simulateRlSeries,
    simulateMlLoss,
    simulateAiScores,
    drawLineChart,
    drawBarChart,
  };
})();
